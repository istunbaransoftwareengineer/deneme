/**
 * Anımsa — tek sayfa arayüz (SPA).
 *
 * Bağımlılıksız (vanilla) JavaScript ile yazılmıştır; backend ile yalnızca
 * REST API üzerinden konuşur. Belirteç (token) localStorage'da tutulur.
 */

const TOKEN_KEY = "animsa_token";

// Kalite -> insan dostu etiket eşlemesi (SM-2 ölçeğiyle uyumlu).
const QUALITY = { AGAIN: 1, HARD: 3, GOOD: 4, EASY: 5 };

const state = {
  token: localStorage.getItem(TOKEN_KEY) || null,
  authMode: "login",
  decks: [],
  manageDeckId: null,
  study: { deckId: null, queue: [], index: 0 },
};

// ─────────────────────────── API istemcisi ───────────────────────────
async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  if (state.token) headers.Authorization = `Bearer ${state.token}`;

  let payload;
  if (form) {
    payload = new URLSearchParams(form).toString();
    headers["Content-Type"] = "application/x-www-form-urlencoded";
  } else if (body !== undefined) {
    payload = JSON.stringify(body);
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`/api${path}`, { method, headers, body: payload });

  if (res.status === 401 && state.token) {
    // Belirteç geçersiz/süresi dolmuş -> oturumu kapat.
    logout();
    throw new Error("Oturumun sona erdi, lütfen tekrar giriş yap.");
  }
  if (res.status === 204) return null;

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractError(data) || `Hata (${res.status})`);
  }
  return data;
}

function extractError(data) {
  if (!data) return null;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) return data.detail.map((d) => d.msg).join(", ");
  return null;
}

const $ = (sel) => document.querySelector(sel);
const el = (id) => document.getElementById(id);

// ─────────────────────────── Toast / bildirim ───────────────────────────
let toastTimer;
function toast(message, isError = false) {
  const t = el("toast");
  t.textContent = message;
  t.classList.toggle("error", isError);
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), 3200);
}

// ─────────────────────────── Kimlik doğrulama ───────────────────────────
function setupAuth() {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      state.authMode = tab.dataset.tab;
      el("auth-submit").textContent = state.authMode === "login" ? "Giriş Yap" : "Kayıt Ol";
      el("auth-error").hidden = true;
    });
  });

  el("auth-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = el("auth-email").value.trim();
    const password = el("auth-password").value;
    const errEl = el("auth-error");
    errEl.hidden = true;
    try {
      if (state.authMode === "register") {
        await api("/auth/register", { method: "POST", body: { email, password } });
      }
      const token = await api("/auth/token", {
        method: "POST",
        form: { username: email, password },
      });
      state.token = token.access_token;
      localStorage.setItem(TOKEN_KEY, state.token);
      await enterApp();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });
}

function logout() {
  state.token = null;
  localStorage.removeItem(TOKEN_KEY);
  el("app-view").hidden = true;
  el("auth-view").hidden = false;
}

// ─────────────────────────── Uygulama girişi ───────────────────────────
async function enterApp() {
  el("auth-view").hidden = true;
  el("app-view").hidden = false;
  try {
    const me = await api("/auth/me");
    el("user-email").textContent = me.email;
    await Promise.all([refreshDecks(), refreshStats()]);
  } catch (err) {
    toast(err.message, true);
  }
}

// ─────────────────────────── İstatistikler ───────────────────────────
async function refreshStats() {
  const s = await api("/stats");
  el("stat-decks").textContent = s.deck_count;
  el("stat-cards").textContent = s.card_count;
  el("stat-due").textContent = s.due_count;
  el("stat-accuracy").textContent = `%${Math.round(s.accuracy * 100)}`;
  renderChart(s.reviews_last_7_days);
}

function renderChart(days) {
  const chart = el("chart");
  chart.innerHTML = "";
  const max = Math.max(1, ...days.map((d) => d.count));
  for (const day of days) {
    const wrap = document.createElement("div");
    wrap.className = "chart-bar";
    const height = Math.round((day.count / max) * 86) + 4;
    const label = new Date(day.date).toLocaleDateString("tr-TR", { weekday: "short" });
    wrap.innerHTML = `
      <div class="bar ${day.count === 0 ? "zero" : ""}" style="height:${height}px" title="${day.count} tekrar"></div>
      <span>${label}</span>`;
    chart.appendChild(wrap);
  }
}

// ─────────────────────────── Desteler ───────────────────────────
function setupDecks() {
  el("deck-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = el("deck-name").value.trim();
    const description = el("deck-desc").value.trim();
    if (!name) return;
    try {
      await api("/decks", { method: "POST", body: { name, description } });
      el("deck-form").reset();
      await Promise.all([refreshDecks(), refreshStats()]);
    } catch (err) {
      toast(err.message, true);
    }
  });
}

async function refreshDecks() {
  state.decks = await api("/decks");
  renderDecks();
}

function renderDecks() {
  const list = el("deck-list");
  list.innerHTML = "";
  el("deck-empty").hidden = state.decks.length > 0;

  for (const deck of state.decks) {
    const card = document.createElement("article");
    card.className = "deck";
    const dueEmpty = deck.due_count === 0 ? "empty" : "";
    card.innerHTML = `
      <h3></h3>
      <p class="desc"></p>
      <div class="deck-meta">
        <span class="badge">${deck.card_count} kart</span>
        <span class="badge due ${dueEmpty}">${deck.due_count} tekrar</span>
      </div>
      <div class="deck-actions">
        <button class="btn-study" ${deck.due_count === 0 ? "disabled style='opacity:.5'" : ""}>Çalış</button>
        <button class="btn-manage">Kartlar</button>
        <button class="btn-delete" title="Desteyi sil">🗑</button>
      </div>`;
    // Kullanıcı içeriğini güvenli biçimde (textContent) yerleştir.
    card.querySelector("h3").textContent = deck.name;
    card.querySelector(".desc").textContent = deck.description || "—";

    card.querySelector(".btn-study").addEventListener("click", () => startStudy(deck));
    card.querySelector(".btn-manage").addEventListener("click", () => openManage(deck));
    card.querySelector(".btn-delete").addEventListener("click", () => deleteDeck(deck));
    list.appendChild(card);
  }
}

async function deleteDeck(deck) {
  if (!confirm(`"${deck.name}" destesi ve tüm kartları silinsin mi?`)) return;
  try {
    await api(`/decks/${deck.id}`, { method: "DELETE" });
    await Promise.all([refreshDecks(), refreshStats()]);
    toast("Deste silindi.");
  } catch (err) {
    toast(err.message, true);
  }
}

// ─────────────────────────── Kart yönetimi ───────────────────────────
function setupManage() {
  el("card-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const front = el("card-front").value.trim();
    const back = el("card-back").value.trim();
    if (!front || !back) return;
    try {
      await api(`/decks/${state.manageDeckId}/cards`, {
        method: "POST",
        body: { front, back },
      });
      el("card-form").reset();
      await loadCards();
      await Promise.all([refreshDecks(), refreshStats()]);
    } catch (err) {
      toast(err.message, true);
    }
  });
}

async function openManage(deck) {
  state.manageDeckId = deck.id;
  el("manage-title").textContent = `Kartlar — ${deck.name}`;
  el("manage-modal").hidden = false;
  await loadCards();
}

async function loadCards() {
  const cards = await api(`/decks/${state.manageDeckId}/cards`);
  const list = el("card-list");
  list.innerHTML = "";
  if (cards.length === 0) {
    list.innerHTML = `<p class="empty">Bu destede henüz kart yok.</p>`;
    return;
  }
  for (const c of cards) {
    const row = document.createElement("div");
    row.className = "card-row";
    row.innerHTML = `<div class="qa"><span class="q"></span><span class="a"></span></div>
                     <button class="del">Sil</button>`;
    row.querySelector(".q").textContent = c.front;
    row.querySelector(".a").textContent = c.back;
    row.querySelector(".del").addEventListener("click", async () => {
      await api(`/cards/${c.id}`, { method: "DELETE" });
      await loadCards();
      await Promise.all([refreshDecks(), refreshStats()]);
    });
    list.appendChild(row);
  }
}

// ─────────────────────────── Çalışma oturumu ───────────────────────────
async function startStudy(deck) {
  try {
    const queue = await api(`/review/queue?deck_id=${deck.id}&limit=100`);
    state.study = { deckId: deck.id, queue, index: 0 };
    el("study-title").textContent = `Çalışma — ${deck.name}`;
    el("study-modal").hidden = false;
    el("study-done").hidden = true;
    el("study-stage").hidden = false;
    showCurrentCard();
  } catch (err) {
    toast(err.message, true);
  }
}

function showCurrentCard() {
  const { queue, index } = state.study;
  if (index >= queue.length) {
    el("study-stage").hidden = true;
    el("study-done").hidden = false;
    el("study-progress-text").textContent = "0 kart kaldı";
    return;
  }
  const card = queue[index];
  el("study-progress-text").textContent = `${queue.length - index} kart kaldı`;
  el("card-front-text").textContent = card.front;
  el("card-back-text").textContent = card.back;

  // Önce yalnızca soruyu göster.
  el("card-back-text").hidden = true;
  el("answer-label").hidden = true;
  el("card-divider").hidden = true;
  el("rating-buttons").hidden = true;
  el("show-answer-btn").hidden = false;
}

function revealAnswer() {
  el("card-back-text").hidden = false;
  el("answer-label").hidden = false;
  el("card-divider").hidden = false;
  el("show-answer-btn").hidden = true;
  el("rating-buttons").hidden = false;

  // Buton ipuçlarını mevcut karta göre tahminle (yaklaşık).
  const card = state.study.queue[state.study.index];
  el("hint-hard").textContent = "~1 gün";
  el("hint-good").textContent = card.repetitions === 0 ? "1 gün" : card.repetitions === 1 ? "6 gün" : `${Math.round(card.interval * card.ease_factor)} gün`;
  el("hint-easy").textContent = "daha uzun";
}

function setupStudy() {
  el("show-answer-btn").addEventListener("click", revealAnswer);
  document.querySelectorAll(".rate").forEach((btn) => {
    btn.addEventListener("click", () => rateCurrent(Number(btn.dataset.quality)));
  });
}

async function rateCurrent(quality) {
  const card = state.study.queue[state.study.index];
  try {
    await api(`/review/${card.id}`, { method: "POST", body: { quality } });
    // Başarısız (Tekrar) olursa kartı oturumun sonuna geri ekle.
    if (quality < QUALITY.HARD) {
      state.study.queue.push(card);
    }
    state.study.index += 1;
    showCurrentCard();
    refreshStats();
    refreshDecks();
  } catch (err) {
    toast(err.message, true);
  }
}

// ─────────────────────────── Modal kapatma ───────────────────────────
function setupModals() {
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      el("manage-modal").hidden = true;
      el("study-modal").hidden = true;
    });
  });
  el("logout-btn").addEventListener("click", logout);
}

// ─────────────────────────── Başlatma ───────────────────────────
function init() {
  setupAuth();
  setupDecks();
  setupManage();
  setupStudy();
  setupModals();

  if (state.token) {
    enterApp();
  }
}

init();
