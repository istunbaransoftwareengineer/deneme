"""
House Price Prediction - Advanced ML Pipeline
==============================================
Evaluation Metrics: RMSE, RMSLE, R²
Key Principles:
  - Zero data leakage (all preprocessing fit only on train)
  - Robust cross-validation
  - Ensemble of XGBoost + LightGBM + CatBoost + Ridge
  - Careful feature engineering + ordinal encoding
"""

import warnings
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler, LabelEncoder
from sklearn.impute import SimpleImputer
from sklearn.model_selection import KFold, cross_val_score
from sklearn.linear_model import Ridge, Lasso, ElasticNet, HuberRegressor
from sklearn.ensemble import GradientBoostingRegressor, StackingRegressor, RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.base import BaseEstimator, TransformerMixin, RegressorMixin, clone

import xgboost as xgb
import lightgbm as lgb
import catboost as cb

SEED = 42
N_FOLDS = 10
np.random.seed(SEED)

# ─────────────────────────────────────────────
# 1. LOAD DATA
# ─────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
train = pd.read_csv(BASE_DIR / "train.csv")
test  = pd.read_csv(BASE_DIR / "test.csv")

print(f"Train: {train.shape}  |  Test: {test.shape}")

train_ids = train["Id"]
test_ids  = test["Id"]

y_train_raw = train["SalePrice"].copy()
y_train = np.log1p(y_train_raw)          # log1p transform → minimize RMSLE & skewness

train.drop(["Id", "SalePrice"], axis=1, inplace=True)
test.drop(["Id"], axis=1, inplace=True)

ntrain = len(train)

# ─────────────────────────────────────────────
# 2. ORDINAL MAPPINGS (domain knowledge)
# ─────────────────────────────────────────────
QUALITY_MAP      = {"Po": 1, "Fa": 2, "TA": 3, "Gd": 4, "Ex": 5}
BSMT_FINISH_MAP  = {"NA": 0, "Unf": 1, "LwQ": 2, "Rec": 3, "BLQ": 4, "ALQ": 5, "GLQ": 6}
BSMT_EXPOSE_MAP  = {"NA": 0, "No": 1, "Mn": 2, "Av": 3, "Gd": 4}
GARAGE_FINISH    = {"NA": 0, "Unf": 1, "RFn": 2, "Fin": 3}
FENCE_MAP        = {"NA": 0, "MnWw": 1, "GdWo": 2, "MnPrv": 3, "GdPrv": 4}
LOT_SHAPE_MAP    = {"IR3": 0, "IR2": 1, "IR1": 2, "Reg": 3}
LAND_SLOPE_MAP   = {"Sev": 0, "Mod": 1, "Gtl": 2}
FUNCTIONAL_MAP   = {"Sal": 0, "Sev": 1, "Maj2": 2, "Maj1": 3,
                     "Mod": 4, "Min2": 5, "Min1": 6, "Typ": 7}
POOL_QC_MAP      = {"NA": 0, "Fa": 1, "TA": 2, "Gd": 3, "Ex": 4}
PAVED_MAP        = {"N": 0, "P": 1, "Y": 2}
ELECTRICAL_MAP   = {"Mix": 0, "FuseP": 1, "FuseF": 2, "FuseA": 3, "SBrkr": 4}


# ─────────────────────────────────────────────
# 3. FEATURE ENGINEERING CLASS (no-leakage)
# ─────────────────────────────────────────────
class HouseFeatureEngineer(BaseEstimator, TransformerMixin):
    """Fits imputation statistics on train only, applies to both splits."""

    def __init__(self):
        self.lot_frontage_medians_ = None   # per neighborhood median
        self.skewed_features_ = None
        self.skew_lambdas_ = {}
        self.high_cardinality_cols_ = None
        self.train_mode_ = {}

    def fit(self, X, y=None):
        df = X.copy()
        # LotFrontage: neighborhood median (computed on train)
        self.lot_frontage_medians_ = (
            df.groupby("Neighborhood")["LotFrontage"].median()
        )
        # Mode fills for train
        fill_mode_cols = [
            "MSZoning", "Exterior1st", "Exterior2nd", "KitchenQual",
            "Functional", "SaleType", "Electrical"
        ]
        for col in fill_mode_cols:
            self.train_mode_[col] = df[col].mode()[0]

        # After preliminary engineering, find skewed numeric features
        df_temp = self._basic_impute(df)
        df_temp = self._ordinal_encode(df_temp)
        df_temp = self._add_features(df_temp)
        num_cols = df_temp.select_dtypes(include=[np.number]).columns.tolist()
        skewness = df_temp[num_cols].apply(lambda x: stats.skew(x.dropna())).sort_values(ascending=False)
        # Only apply log1p to high-skew, non-binary, non-negative columns
        candidate_skewed = skewness[abs(skewness) > 0.75].index.tolist()
        self.skewed_features_ = []
        for col in candidate_skewed:
            vals = df_temp[col].dropna().values
            n_unique = len(np.unique(vals))
            if n_unique > 10 and (vals >= 0).all():
                self.skewed_features_.append(col)
        return self

    def transform(self, X, y=None):
        df = X.copy()
        df = self._basic_impute(df)
        df = self._ordinal_encode(df)
        df = self._add_features(df)
        df = self._fix_skewness(df)
        df = self._final_dummies(df)
        return df

    # ── helpers ──────────────────────────────
    def _basic_impute(self, df):
        # LotFrontage per neighborhood median (from train)
        df["LotFrontage"] = df.groupby("Neighborhood")["LotFrontage"].transform(
            lambda x: x.fillna(self.lot_frontage_medians_.get(x.name, x.median()))
        )
        # Remaining NA → actual meaning
        none_cols = [
            "Alley", "MasVnrType", "BsmtQual", "BsmtCond", "BsmtExposure",
            "BsmtFinType1", "BsmtFinType2", "FireplaceQu", "GarageType",
            "GarageFinish", "GarageQual", "GarageCond", "PoolQC",
            "Fence", "MiscFeature"
        ]
        for col in none_cols:
            if col in df.columns:
                df[col] = df[col].fillna("NA")

        zero_cols = [
            "MasVnrArea", "BsmtFinSF1", "BsmtFinSF2", "BsmtUnfSF",
            "TotalBsmtSF", "BsmtFullBath", "BsmtHalfBath",
            "GarageYrBlt", "GarageCars", "GarageArea"
        ]
        for col in zero_cols:
            if col in df.columns:
                df[col] = df[col].fillna(0)

        # Mode-fill from train stats
        for col, mode_val in self.train_mode_.items():
            if col in df.columns:
                df[col] = df[col].fillna(mode_val)

        # Remaining numeric → median=0 safe fill
        num_cols = df.select_dtypes(include=[np.number]).columns
        df[num_cols] = df[num_cols].fillna(df[num_cols].median())

        return df

    def _ordinal_encode(self, df):
        for col, mapping in [
            ("ExterQual",    QUALITY_MAP),
            ("ExterCond",    QUALITY_MAP),
            ("BsmtQual",     {**QUALITY_MAP, "NA": 0}),
            ("BsmtCond",     {**QUALITY_MAP, "NA": 0}),
            ("HeatingQC",    QUALITY_MAP),
            ("KitchenQual",  QUALITY_MAP),
            ("FireplaceQu",  {**QUALITY_MAP, "NA": 0}),
            ("GarageQual",   {**QUALITY_MAP, "NA": 0}),
            ("GarageCond",   {**QUALITY_MAP, "NA": 0}),
            ("PoolQC",       POOL_QC_MAP),
            ("BsmtFinType1", BSMT_FINISH_MAP),
            ("BsmtFinType2", BSMT_FINISH_MAP),
            ("BsmtExposure", BSMT_EXPOSE_MAP),
            ("GarageFinish", GARAGE_FINISH),
            ("Fence",        FENCE_MAP),
            ("LotShape",     LOT_SHAPE_MAP),
            ("LandSlope",    LAND_SLOPE_MAP),
            ("Functional",   FUNCTIONAL_MAP),
            ("PavedDrive",   PAVED_MAP),
            ("Electrical",   ELECTRICAL_MAP),
        ]:
            if col in df.columns:
                df[col] = df[col].map(mapping).fillna(0).astype(int)
        return df

    def _add_features(self, df):
        # Total square footage
        df["TotalSF"]        = df["TotalBsmtSF"] + df["1stFlrSF"] + df["2ndFlrSF"]
        df["TotalBathrooms"] = (df["FullBath"] + 0.5 * df["HalfBath"] +
                                df["BsmtFullBath"] + 0.5 * df["BsmtHalfBath"])
        df["TotalPorchSF"]   = (df["OpenPorchSF"] + df["3SsnPorch"] +
                                 df["EnclosedPorch"] + df["ScreenPorch"] +
                                 df["WoodDeckSF"])

        # Age features (clip to 0 to handle data entry errors in test set)
        df["HouseAge"]       = (df["YrSold"] - df["YearBuilt"]).clip(lower=0)
        df["RemodAge"]       = (df["YrSold"] - df["YearRemodAdd"]).clip(lower=0)
        df["GarageAge"]      = (df["YrSold"] - df["GarageYrBlt"]).clip(lower=0)

        # Boolean flags
        df["HasPool"]        = (df["PoolArea"] > 0).astype(int)
        df["Has2ndFloor"]    = (df["2ndFlrSF"] > 0).astype(int)
        df["HasGarage"]      = (df["GarageArea"] > 0).astype(int)
        df["HasBsmt"]        = (df["TotalBsmtSF"] > 0).astype(int)
        df["HasFireplace"]   = (df["Fireplaces"] > 0).astype(int)
        df["HasMasVnr"]      = (df["MasVnrArea"] > 0).astype(int)

        # Quality × size interactions
        df["OverallQual_TotalSF"]  = df["OverallQual"] * df["TotalSF"]
        df["OverallQual_GrLivArea"]= df["OverallQual"] * df["GrLivArea"]
        df["OverallQual_sqr"]      = df["OverallQual"] ** 2
        df["GrLivArea_sqr"]        = df["GrLivArea"] ** 2
        df["TotalSF_sqr"]          = df["TotalSF"] ** 2

        # Neighborhood quality score
        df["QualBaths"] = df["OverallQual"] * df["TotalBathrooms"]

        # Drop near-zero-variance cols that usually hurt
        df.drop(columns=["Utilities", "Street", "PoolQC",
                          "MiscFeature", "Alley"], inplace=True, errors="ignore")

        return df

    def _fix_skewness(self, df):
        for col in self.skewed_features_:
            if col in df.columns:
                df[col] = np.log1p(df[col].clip(lower=0))
        return df

    def _final_dummies(self, df):
        cat_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
        df = pd.get_dummies(df, columns=cat_cols, drop_first=False)
        # Replace any inf/-inf from bad transforms with column median
        df.replace([np.inf, -np.inf], np.nan, inplace=True)
        df.fillna(df.median(), inplace=True)
        return df


# ─────────────────────────────────────────────
# 4. ALIGN TRAIN / TEST COLUMNS (post-encoding)
# ─────────────────────────────────────────────
engineer = HouseFeatureEngineer()
engineer.fit(train)                          # ← fit ONLY on train

X_train = engineer.transform(train)
X_test  = engineer.transform(test)

# Align columns: add missing dummy cols as 0
X_train, X_test = X_train.align(X_test, join="left", axis=1, fill_value=0)

print(f"X_train: {X_train.shape}  |  X_test: {X_test.shape}")

X_train_arr = X_train.values.astype(np.float64)
X_test_arr  = X_test.values.astype(np.float64)
y_arr       = y_train.values


# ─────────────────────────────────────────────
# 5. METRIC HELPERS
# ─────────────────────────────────────────────
def rmsle(y_true, y_pred):
    """Root Mean Squared Log Error (works on log-space predictions)."""
    return np.sqrt(mean_squared_error(y_true, y_pred))   # since y is already log1p

def rmse_original(y_true_log, y_pred_log):
    """RMSE in original price scale."""
    return np.sqrt(mean_squared_error(np.expm1(y_true_log), np.expm1(y_pred_log)))

def r2(y_true, y_pred):
    return r2_score(y_true, y_pred)

def evaluate_cv(model, X, y, n_folds=N_FOLDS, name="Model"):
    kf = KFold(n_splits=n_folds, shuffle=True, random_state=SEED)
    rmsle_scores, rmse_scores, r2_scores = [], [], []
    for fold, (tr_idx, val_idx) in enumerate(kf.split(X, y)):
        X_tr, X_val = X[tr_idx], X[val_idx]
        y_tr, y_val = y[tr_idx], y[val_idx]
        m = clone(model)
        m.fit(X_tr, y_tr)
        preds = m.predict(X_val)
        rmsle_scores.append(rmsle(y_val, preds))
        rmse_scores.append(rmse_original(y_val, preds))
        r2_scores.append(r2(y_val, preds))

    print(f"\n{'─'*55}")
    print(f"  {name}")
    print(f"  RMSLE  : {np.mean(rmsle_scores):.5f} ± {np.std(rmsle_scores):.5f}")
    print(f"  RMSE   : {np.mean(rmse_scores):,.0f} ± {np.std(rmse_scores):,.0f}")
    print(f"  R²     : {np.mean(r2_scores):.5f} ± {np.std(r2_scores):.5f}")
    return np.mean(rmsle_scores)


# ─────────────────────────────────────────────
# 6. BASE MODELS
# ─────────────────────────────────────────────
ridge = Ridge(alpha=10.0, random_state=SEED)

lasso = Lasso(alpha=0.0005, max_iter=10000, random_state=SEED)

elastic = ElasticNet(alpha=0.0005, l1_ratio=0.9,
                     max_iter=10000, random_state=SEED)

xgb_model = xgb.XGBRegressor(
    n_estimators=2000,
    learning_rate=0.01,
    max_depth=4,
    min_child_weight=2,
    subsample=0.8,
    colsample_bytree=0.7,
    gamma=0.01,
    reg_alpha=0.01,
    reg_lambda=0.01,
    n_jobs=-1,
    random_state=SEED,
    verbosity=0,
)

lgb_model = lgb.LGBMRegressor(
    n_estimators=4000,
    learning_rate=0.005,
    num_leaves=63,
    max_depth=-1,
    min_child_samples=20,
    subsample=0.8,
    colsample_bytree=0.7,
    reg_alpha=0.03,
    reg_lambda=0.03,
    n_jobs=-1,
    random_state=SEED,
    verbosity=-1,
)

cb_model = cb.CatBoostRegressor(
    iterations=3000,
    learning_rate=0.01,
    depth=6,
    l2_leaf_reg=3,
    bagging_temperature=0.5,
    random_strength=0.5,
    loss_function="RMSE",
    eval_metric="RMSE",
    random_seed=SEED,
    verbose=0,
    early_stopping_rounds=50,
)

gbr_model = GradientBoostingRegressor(
    n_estimators=3000,
    learning_rate=0.005,
    max_depth=4,
    max_features="sqrt",
    min_samples_leaf=15,
    min_samples_split=10,
    subsample=0.8,
    loss="huber",
    random_state=SEED,
)


# ─────────────────────────────────────────────
# 7. OOF STACKING (no-leakage blending)
# ─────────────────────────────────────────────
class OOFBlender(BaseEstimator, RegressorMixin):
    """
    Out-of-fold stacking:
      - Generates OOF predictions for meta-features (no leakage)
      - Trains meta-learner (Ridge) on OOF predictions
      - Final test predictions = average of k-fold test preds × meta weights
    """
    def __init__(self, base_models, meta_model, n_folds=N_FOLDS):
        self.base_models  = base_models
        self.meta_model   = meta_model
        self.n_folds      = n_folds
        self.base_models_ = None
        self.meta_model_  = None

    def fit(self, X, y):
        kf = KFold(n_splits=self.n_folds, shuffle=True, random_state=SEED)
        n_models = len(self.base_models)
        oof_preds = np.zeros((X.shape[0], n_models))

        self.base_models_ = [[] for _ in range(n_models)]

        for i, (name, model) in enumerate(self.base_models):
            print(f"  [OOF] {name} ...", flush=True)
            for fold, (tr_idx, val_idx) in enumerate(kf.split(X, y)):
                X_tr, X_val = X[tr_idx], X[val_idx]
                y_tr, y_val = y[tr_idx], y[val_idx]

                m = clone(model)
                # XGB & CB support eval set / early stopping
                if isinstance(m, xgb.XGBRegressor):
                    m.fit(X_tr, y_tr,
                          eval_set=[(X_val, y_val)],
                          verbose=False)
                elif isinstance(m, cb.CatBoostRegressor):
                    m.fit(X_tr, y_tr,
                          eval_set=(X_val, y_val),
                          verbose=False)
                else:
                    m.fit(X_tr, y_tr)

                oof_preds[val_idx, i] = m.predict(X_val)
                self.base_models_[i].append(m)

        print("  [OOF] Fitting meta-learner ...")
        self.meta_model_ = clone(self.meta_model)
        self.meta_model_.fit(oof_preds, y)
        return self

    def predict(self, X):
        n_models = len(self.base_models)
        test_preds = np.zeros((X.shape[0], n_models))
        for i, fold_models in enumerate(self.base_models_):
            test_preds[:, i] = np.mean(
                [m.predict(X) for m in fold_models], axis=0
            )
        return self.meta_model_.predict(test_preds)

    def oof_metrics(self, X, y):
        """Return OOF RMSLE, RMSE, R² by reconstructing OOF predictions."""
        kf = KFold(n_splits=self.n_folds, shuffle=True, random_state=SEED)
        n_models = len(self.base_models)
        oof_preds = np.zeros((X.shape[0], n_models))

        for i, fold_models in enumerate(self.base_models_):
            for fold, (_, val_idx) in enumerate(kf.split(X, y)):
                X_val = X[val_idx]
                oof_preds[val_idx, i] = fold_models[fold].predict(X_val)

        final_oof = self.meta_model_.predict(oof_preds)
        rmsle_val = np.sqrt(mean_squared_error(y, final_oof))
        rmse_val  = np.sqrt(mean_squared_error(np.expm1(y), np.expm1(final_oof)))
        r2_val    = r2_score(y, final_oof)
        return rmsle_val, rmse_val, r2_val


# ─────────────────────────────────────────────
# 8. INDIVIDUAL MODEL CV EVALUATION
# ─────────────────────────────────────────────
print("\n" + "═"*55)
print("  CROSS-VALIDATION SCORES (log1p target)")
print("═"*55)

evaluate_cv(ridge,     X_train_arr, y_arr, name="Ridge")
evaluate_cv(lasso,     X_train_arr, y_arr, name="Lasso")
evaluate_cv(elastic,   X_train_arr, y_arr, name="ElasticNet")
evaluate_cv(lgb_model, X_train_arr, y_arr, name="LightGBM")
evaluate_cv(xgb_model, X_train_arr, y_arr, name="XGBoost (no early stop in CV)")
evaluate_cv(gbr_model, X_train_arr, y_arr, name="GradientBoostingRegressor")


# ─────────────────────────────────────────────
# 9. OOF STACKING ENSEMBLE
# ─────────────────────────────────────────────
print("\n" + "═"*55)
print("  TRAINING OOF STACKING ENSEMBLE")
print("═"*55)

BASE_MODELS = [
    ("XGBoost",  xgb.XGBRegressor(
        n_estimators=3000, learning_rate=0.01, max_depth=4,
        min_child_weight=2, subsample=0.8, colsample_bytree=0.7,
        gamma=0.01, reg_alpha=0.01, reg_lambda=0.01,
        n_jobs=-1, random_state=SEED, verbosity=0,
        early_stopping_rounds=50)),
    ("LightGBM", lgb.LGBMRegressor(
        n_estimators=4000, learning_rate=0.005, num_leaves=63,
        min_child_samples=20, subsample=0.8, colsample_bytree=0.7,
        reg_alpha=0.03, reg_lambda=0.03,
        n_jobs=-1, random_state=SEED, verbosity=-1)),
    ("CatBoost", cb.CatBoostRegressor(
        iterations=3000, learning_rate=0.01, depth=6,
        l2_leaf_reg=3, bagging_temperature=0.5, random_strength=0.5,
        loss_function="RMSE", random_seed=SEED, verbose=0,
        early_stopping_rounds=50)),
    ("GBR",      GradientBoostingRegressor(
        n_estimators=3000, learning_rate=0.005, max_depth=4,
        max_features="sqrt", min_samples_leaf=15, min_samples_split=10,
        subsample=0.8, loss="huber", random_state=SEED)),
    ("Ridge",    Ridge(alpha=10.0, random_state=SEED)),
    ("Lasso",    Lasso(alpha=0.0005, max_iter=10000, random_state=SEED)),
]

META_LEARNER = Ridge(alpha=1.0)

stacker = OOFBlender(
    base_models=BASE_MODELS,
    meta_model=META_LEARNER,
    n_folds=N_FOLDS,
)
stacker.fit(X_train_arr, y_arr)


# ─────────────────────────────────────────────
# 10. FINAL OOF METRICS
# ─────────────────────────────────────────────
rmsle_oof, rmse_oof, r2_oof = stacker.oof_metrics(X_train_arr, y_arr)

print("\n" + "═"*55)
print("  STACKING ENSEMBLE — OOF PERFORMANCE")
print("═"*55)
print(f"  RMSLE (log scale)  : {rmsle_oof:.5f}")
print(f"  RMSE  (orig. scale): {rmse_oof:,.2f} $")
print(f"  R²                 : {r2_oof:.5f}")
print("═"*55)


# ─────────────────────────────────────────────
# 11. GENERATE SUBMISSION
# ─────────────────────────────────────────────
log_preds = stacker.predict(X_test_arr)
final_preds = np.expm1(log_preds)                 # inverse log1p
final_preds = np.clip(final_preds, 0, None)       # no negative prices

submission = pd.DataFrame({"Id": test_ids, "SalePrice": final_preds})
submission.to_csv(BASE_DIR / "submission.csv", index=False)
print(f"\nSubmission saved → submission.csv")
print(submission["SalePrice"].describe())
