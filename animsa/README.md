# 🧠 Anımsa — Aralıklı Tekrar Öğrenme Platformu

> _"Unutmadan öğren."_ — Bilimsel olarak kanıtlanmış **aralıklı tekrar (spaced
> repetition)** yöntemini kullanan, kart tabanlı bir öğrenme platformu.

[![CI](https://github.com/istunbaransoftwareengineer/deneme/actions/workflows/animsa-ci.yml/badge.svg)](../../actions/workflows/animsa-ci.yml)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)
![Tests](https://img.shields.io/badge/tests-47%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

Anımsa, her kartı tek tek **SM-2 algoritmasıyla** zamanlayarak hangi bilgiyi
ne zaman tekrar etmen gerektiğini hesaplar. Böylesi, düz tekrara göre çok daha
az zamanda çok daha kalıcı öğrenme sağlar. Anki gibi araçların ardındaki temel
fikrin temiz, eğitsel bir uygulamasıdır.

---

## ✨ Öne Çıkanlar

- 🔐 **JWT tabanlı kimlik doğrulama** — kayıt, giriş, kullanıcıya özel veriler.
- 🃏 **Deste & kart yönetimi** — tam CRUD, sahiplik izolasyonu (kimse başkasının kartına erişemez).
- 🧮 **SM-2 zamanlama motoru** — saf, yan etkisiz, baştan sona birim testli.
- 📊 **İstatistikler** — doğruluk oranı, vakti gelen kart sayısı, son 7 günün tekrar grafiği.
- 🖥️ **Cilalı tek-sayfa arayüz** — bağımlılıksız (vanilla JS), backend ile aynı sunucudan servis edilir.
- 🧪 **47 otomatik test** — birim + entegrasyon; CI üzerinde her commit'te çalışır.
- 🐳 **Docker & docker-compose** — tek komutla ayağa kalkar.
- 📚 **Otomatik API dokümanı** — `/docs` adresinde interaktif Swagger UI.
- 0️⃣ **Sıfır kırılgan bağımlılık** — kriptografi tamamen Python standart kütüphanesiyle (PBKDF2 + HMAC).

---

## 🏗️ Mimari

Katmanlı (layered) bir mimari kullanılır; iş mantığı web ve veri tabanı
katmanlarından ayrılmıştır. Bu sayede çekirdek algoritma izole biçimde test
edilebilir ve kod tabanı kolayca büyütülebilir.

```mermaid
flowchart TD
    UI["🖥️ SPA (web/)<br/>vanilla JS"] -->|REST + JWT| R["FastAPI Routers<br/>auth · decks · cards · review · stats"]
    R --> SCH["schemas.py<br/>(Pydantic doğrulama)"]
    R --> SEC["security.py<br/>(PBKDF2 · HMAC-JWT)"]
    R --> ALG["scheduler.py<br/>⭐ SM-2 algoritması (saf)"]
    R --> M["models.py<br/>(SQLAlchemy ORM)"]
    M --> DB[("SQLite / herhangi bir SQL")]
```

### Veri modeli

```
User 1───* Deck 1───* Card 1───* ReviewLog
```

| Varlık | Açıklama |
|--------|----------|
| **User** | Hesap (e-posta + PBKDF2 ile özetlenmiş parola). |
| **Deck** | Bir kullanıcıya ait kart destesi. |
| **Card** | Ön/arka yüz + SM-2 durumu (`repetitions`, `interval`, `ease_factor`, `due_at`). |
| **ReviewLog** | Her tekrarın geçmiş kaydı (istatistikler için). |

---

## 📂 Proje Yapısı

```
animsa/
├── app/                      # Backend (FastAPI)
│   ├── main.py               # Uygulama girişi, router'lar, statik arayüz
│   ├── config.py             # Ortam tabanlı ayarlar (pydantic-settings)
│   ├── database.py           # SQLAlchemy motoru & oturum
│   ├── models.py             # ORM modelleri
│   ├── schemas.py            # Pydantic istek/yanıt şemaları
│   ├── security.py           # PBKDF2 parola özetleme + HS256 JWT (stdlib)
│   ├── scheduler.py          # ⭐ SM-2 aralıklı tekrar algoritması (saf)
│   ├── deps.py               # Ortak FastAPI bağımlılıkları
│   └── routers/              # auth · decks · cards · review · stats
├── web/                      # Frontend (bağımlılıksız SPA)
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/                    # 47 test (birim + entegrasyon)
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── pyproject.toml            # pytest + ruff yapılandırması
└── requirements*.txt
```

---

## 🚀 Hızlı Başlangıç

### Seçenek 1 — Yerel (Python 3.11+)

```bash
cd animsa
python -m venv .venv && source .venv/bin/activate
make install           # bağımlılıkları kur
make run               # http://127.0.0.1:8000 adresinde başlar
```

- **Arayüz:** http://127.0.0.1:8000/app/
- **API dokümanı (Swagger):** http://127.0.0.1:8000/docs

### Seçenek 2 — Docker

```bash
cd animsa
docker compose up --build
```

---

## 🔌 API Özeti

Tüm yollar `/api` ön ekiyle başlar. `🔒` işaretli uç noktalar `Authorization:
Bearer <token>` başlığı gerektirir.

| Metot | Yol | Açıklama |
|-------|-----|----------|
| `POST` | `/auth/register` | Yeni kullanıcı oluştur |
| `POST` | `/auth/token` | Giriş yap, JWT al (OAuth2 parola akışı) |
| `GET` | `/auth/me` | 🔒 Profili getir |
| `POST` | `/decks` | 🔒 Deste oluştur |
| `GET` | `/decks` | 🔒 Desteleri (sayımlarıyla) listele |
| `PATCH`/`DELETE` | `/decks/{id}` | 🔒 Desteyi güncelle / sil |
| `POST` | `/decks/{id}/cards` | 🔒 Desteye kart ekle |
| `GET` | `/decks/{id}/cards` | 🔒 Destedeki kartları listele |
| `PATCH`/`DELETE` | `/cards/{id}` | 🔒 Kartı güncelle / sil |
| `GET` | `/review/queue` | 🔒 Tekrar zamanı gelmiş kartlar |
| `POST` | `/review/{card_id}` | 🔒 Tekrar sonucunu kaydet (SM-2 uygula) |
| `GET` | `/stats` | 🔒 Öğrenme istatistikleri |
| `GET` | `/health` | Sağlık kontrolü |

### Örnek akış

```bash
# 1) Kayıt ol
curl -X POST localhost:8000/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"ben@ornek.com","password":"parola123"}'

# 2) Giriş yap (token al)
TOKEN=$(curl -s -X POST localhost:8000/api/auth/token \
  -d 'username=ben@ornek.com&password=parola123' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

# 3) Deste oluştur
curl -X POST localhost:8000/api/decks -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"name":"İngilizce"}'
```

---

## 🧮 SM-2 Algoritması Nasıl Çalışır?

Her tekrarın ardından kullanıcı **0-5** arası bir kalite verir (arayüzde
Tekrar / Zor / İyi / Kolay olarak sunulur). Algoritma şunları günceller:

1. **Tekrar aralığı (`interval`)**
   - 1. başarılı tekrar → **1 gün**
   - 2. başarılı tekrar → **6 gün**
   - sonrası → `önceki_aralık × kolaylık_katsayısı`
   - **Başarısızlık (kalite < 3)** → ilerleme sıfırlanır, kart yarın tekrar görünür.
2. **Kolaylık katsayısı (`ease_factor`)**, performansa göre artar/azalır
   (asla **1.3**'ün altına inmez).

```python
from app.scheduler import CardState, review

# Yeni bir kart, kullanıcı "İyi" (4) dedi:
review(CardState(), quality=4)
# -> ReviewOutcome(repetitions=1, interval=1, ease_factor=2.5, due_at=...)
```

Algoritma `app/scheduler.py` içinde **saf bir fonksiyon** olarak yaşar — veri
tabanı veya HTTP'ye bağlı değildir, bu yüzden `tests/test_scheduler.py`
içinde doğrudan ve eksiksiz test edilir.

---

## 🧪 Test & Kalite

```bash
make test     # 47 test (birim + entegrasyon)
make lint     # ruff ile statik analiz
```

- **Birim testleri:** SM-2 algoritmasının her dalı (ilk/ikinci/sonraki tekrar,
  başarısızlıkta sıfırlama, katsayı sınırları, geçersiz girdi).
- **Entegrasyon testleri:** kimlik doğrulama, CRUD, **yetki izolasyonu**
  (bir kullanıcı diğerinin verisine erişemez) ve uçtan uca tekrar akışı.
- Her test, izole bir bellek-içi SQLite veri tabanıyla çalışır.

---

## 🔒 Güvenlik Notları

- Parolalar **PBKDF2-HMAC-SHA256** (kullanıcıya özel tuz, 240.000 iterasyon) ile özetlenir.
- Oturum belirteçleri **HS256 imzalı JWT**'dir; imza zaman-sabiti karşılaştırmayla doğrulanır.
- `ANIMSA_SECRET_KEY` üretimde mutlaka güçlü, gizli bir değerle değiştirilmelidir.
- Tüm uç noktalar girdi doğrulaması (Pydantic) ve sahiplik kontrolünden geçer.

---

## 🗺️ Yol Haritası

- [ ] Alembic ile veri tabanı göçleri (migration)
- [ ] CSV/Anki içe-aktarma
- [ ] Etiketler ve kart arama
- [ ] PostgreSQL desteği ve dağıtım kılavuzu
- [ ] Yenileme belirteci (refresh token)

---

## 📄 Lisans

MIT — bkz. depo kökü. Eğitim amaçlı bir portföy projesidir.
