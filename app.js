const STORAGE_KEY = "odak-atolyesi-v1";

const defaults = {
  intent: "",
  reflection: "",
  mode: "focus",
  mood: "calm",
  focusMinutes: 25,
  shortMinutes: 5,
  longMinutes: 15,
  intensity: 6,
  tasks: [
    { text: "", done: false, weight: 1 },
    { text: "", done: false, weight: 2 },
    { text: "", done: false, weight: 3 },
  ],
};

let state = loadState();
let timer = {
  running: false,
  remaining: getModeSeconds(state.mode),
  total: getModeSeconds(state.mode),
  lastTick: 0,
};
let audio = {
  enabled: false,
  context: null,
  gain: null,
  oscillators: [],
};

const els = {
  todayLabel: document.querySelector("#todayLabel"),
  saveState: document.querySelector("#saveState"),
  saveNow: document.querySelector("#saveNow"),
  clearAll: document.querySelector("#clearAll"),
  intent: document.querySelector("#intent"),
  reflection: document.querySelector("#reflection"),
  completionText: document.querySelector("#completionText"),
  flowScore: document.querySelector("#flowScore"),
  meterFill: document.querySelector("#meterFill"),
  priorityItems: [...document.querySelectorAll(".priority-item")],
  taskChecks: [...document.querySelectorAll("[data-task-check]")],
  taskTexts: [...document.querySelectorAll("[data-task-text]")],
  taskWeights: [...document.querySelectorAll("[data-task-weight]")],
  moodButtons: [...document.querySelectorAll("[data-mood]")],
  modeButtons: [...document.querySelectorAll("[data-mode]")],
  timerRing: document.querySelector(".timer-ring"),
  timerTitle: document.querySelector("#timerTitle"),
  timeDisplay: document.querySelector("#timeDisplay"),
  phaseText: document.querySelector("#phaseText"),
  toggleTimer: document.querySelector("#toggleTimer"),
  resetTimer: document.querySelector("#resetTimer"),
  soundToggle: document.querySelector("#soundToggle"),
  focusMinutes: document.querySelector("#focusMinutes"),
  shortMinutes: document.querySelector("#shortMinutes"),
  intensity: document.querySelector("#intensity"),
  canvas: document.querySelector("#field"),
};

const ctx = els.canvas.getContext("2d");
const particles = [];
const pointer = { x: 0.5, y: 0.5, active: false };
const moods = {
  calm: { color: [8, 127, 120], pulse: 0.55 },
  steady: { color: [49, 95, 159], pulse: 0.8 },
  bright: { color: [223, 73, 63], pulse: 1.08 },
};

init();

function init() {
  els.todayLabel.textContent = new Intl.DateTimeFormat("tr-TR", {
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date());

  hydrateForm();
  bindEvents();
  resizeCanvas();
  seedParticles();
  syncTimerToMode(false);
  render();
  requestAnimationFrame(drawField);
  window.setInterval(tickTimer, 250);
}

function bindEvents() {
  els.intent.addEventListener("input", () => {
    state.intent = els.intent.value;
    commitState();
    renderScore();
  });

  els.reflection.addEventListener("input", () => {
    state.reflection = els.reflection.value;
    commitState();
    renderScore();
  });

  els.taskChecks.forEach((input) => {
    input.addEventListener("change", () => {
      const index = Number(input.dataset.taskCheck);
      state.tasks[index].done = input.checked;
      commitState();
      render();
    });
  });

  els.taskTexts.forEach((input) => {
    input.addEventListener("input", () => {
      const index = Number(input.dataset.taskText);
      state.tasks[index].text = input.value;
      commitState();
      renderScore();
    });
  });

  els.taskWeights.forEach((input) => {
    input.addEventListener("change", () => {
      const index = Number(input.dataset.taskWeight);
      state.tasks[index].weight = Number(input.value);
      commitState();
      renderScore();
    });
  });

  els.moodButtons.forEach((button) => {
    button.addEventListener("click", () => {
      state.mood = button.dataset.mood;
      commitState();
      renderMood();
    });
  });

  els.modeButtons.forEach((button) => {
    button.addEventListener("click", () => {
      state.mode = button.dataset.mode;
      commitState();
      syncTimerToMode(true);
      renderMode();
      renderTimer();
    });
  });

  els.focusMinutes.addEventListener("input", () => {
    state.focusMinutes = clamp(Number(els.focusMinutes.value), 5, 90);
    commitState();
    if (state.mode === "focus") syncTimerToMode(false);
  });

  els.shortMinutes.addEventListener("input", () => {
    state.shortMinutes = clamp(Number(els.shortMinutes.value), 1, 30);
    commitState();
    if (state.mode === "short") syncTimerToMode(false);
  });

  els.intensity.addEventListener("input", () => {
    state.intensity = Number(els.intensity.value);
    commitState();
    setAudioTone();
  });

  els.toggleTimer.addEventListener("click", () => {
    timer.running = !timer.running;
    timer.lastTick = performance.now();
    renderTimer();
  });

  els.resetTimer.addEventListener("click", () => {
    syncTimerToMode(true);
    renderTimer();
  });

  els.soundToggle.addEventListener("click", toggleSound);
  els.saveNow.addEventListener("click", () => commitState("Kaydedildi"));

  els.clearAll.addEventListener("click", () => {
    const confirmed = window.confirm("Tum alanlar sifirlansin mi?");
    if (!confirmed) return;
    state = structuredClone(defaults);
    timer.running = false;
    hydrateForm();
    syncTimerToMode(true);
    commitState("Temizlendi");
    render();
  });

  window.addEventListener("resize", () => {
    resizeCanvas();
    seedParticles();
  });

  window.addEventListener("pointermove", (event) => {
    pointer.x = event.clientX / Math.max(1, window.innerWidth);
    pointer.y = event.clientY / Math.max(1, window.innerHeight);
    pointer.active = true;
  });

  window.addEventListener("pointerleave", () => {
    pointer.active = false;
  });
}

function hydrateForm() {
  els.intent.value = state.intent;
  els.reflection.value = state.reflection;
  els.focusMinutes.value = state.focusMinutes;
  els.shortMinutes.value = state.shortMinutes;
  els.intensity.value = state.intensity;

  state.tasks.forEach((task, index) => {
    els.taskChecks[index].checked = task.done;
    els.taskTexts[index].value = task.text;
    els.taskWeights[index].value = String(task.weight);
  });
}

function render() {
  renderMood();
  renderMode();
  renderScore();
  renderTimer();
}

function renderMood() {
  els.moodButtons.forEach((button) => {
    button.classList.toggle("active", button.dataset.mood === state.mood);
  });
}

function renderMode() {
  els.modeButtons.forEach((button) => {
    button.classList.toggle("active", button.dataset.mode === state.mode);
  });
  els.timerTitle.textContent = modeTitle(state.mode);
}

function renderScore() {
  const doneCount = state.tasks.filter((task) => task.done).length;
  const filledTasks = state.tasks.filter((task) => task.text.trim()).length;
  const weightedDone = state.tasks.reduce((sum, task) => {
    return sum + (task.done ? task.weight : 0);
  }, 0);
  const totalWeight = state.tasks.reduce((sum, task) => sum + task.weight, 0) || 1;
  const intentScore = state.intent.trim() ? 18 : 0;
  const reflectionScore = state.reflection.trim() ? 14 : 0;
  const fillScore = Math.round((filledTasks / 3) * 18);
  const doneScore = Math.round((weightedDone / totalWeight) * 50);
  const score = clamp(intentScore + reflectionScore + fillScore + doneScore, 0, 100);

  els.completionText.textContent = `${doneCount}/3`;
  els.flowScore.textContent = `${score}%`;
  els.meterFill.style.width = `${score}%`;
  els.priorityItems.forEach((item, index) => {
    item.classList.toggle("done", state.tasks[index].done);
  });
}

function renderTimer() {
  const progress = 1 - timer.remaining / Math.max(1, timer.total);
  els.timerRing.style.setProperty("--timer-progress", progress.toFixed(4));
  els.timeDisplay.textContent = formatSeconds(timer.remaining);
  els.phaseText.textContent = timer.running ? "Akis suruyor" : "Baslamaya hazir";
  els.toggleTimer.setAttribute("aria-label", timer.running ? "Duraklat" : "Baslat");
  els.toggleTimer.setAttribute("title", timer.running ? "Duraklat" : "Baslat");
  els.toggleTimer.innerHTML = timer.running
    ? '<svg><use href="#icon-pause"></use></svg>'
    : '<svg><use href="#icon-play"></use></svg>';
}

function tickTimer() {
  if (!timer.running) return;

  const now = performance.now();
  const elapsed = Math.max(0, (now - timer.lastTick) / 1000);
  timer.lastTick = now;
  timer.remaining = Math.max(0, timer.remaining - elapsed);

  if (timer.remaining === 0) {
    timer.running = false;
    pulseSaveState("Bitti");
    nextMode();
  }

  renderTimer();
  setAudioTone();
}

function syncTimerToMode(forceStop) {
  if (forceStop) timer.running = false;
  timer.total = getModeSeconds(state.mode);
  timer.remaining = timer.total;
  timer.lastTick = performance.now();
}

function nextMode() {
  if (state.mode === "focus") {
    state.mode = "short";
  } else {
    state.mode = "focus";
  }
  commitState();
  syncTimerToMode(false);
  renderMode();
}

function getModeSeconds(mode) {
  if (mode === "short") return state.shortMinutes * 60;
  if (mode === "long") return state.longMinutes * 60;
  return state.focusMinutes * 60;
}

function modeTitle(mode) {
  if (mode === "short") return "Ara";
  if (mode === "long") return "Derin ara";
  return "Odak";
}

function formatSeconds(value) {
  const total = Math.ceil(value);
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function commitState(message = "Kaydedildi") {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  pulseSaveState(message);
}

function pulseSaveState(message) {
  els.saveState.textContent = message;
  window.clearTimeout(pulseSaveState.timeout);
  pulseSaveState.timeout = window.setTimeout(() => {
    els.saveState.textContent = "Hazir";
  }, 1400);
}

function loadState() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return {
      ...structuredClone(defaults),
      ...saved,
      tasks: defaults.tasks.map((task, index) => ({
        ...task,
        ...(saved?.tasks?.[index] ?? {}),
      })),
    };
  } catch {
    return structuredClone(defaults);
  }
}

async function toggleSound() {
  audio.enabled = !audio.enabled;
  els.soundToggle.classList.toggle("on", audio.enabled);
  els.soundToggle.innerHTML = audio.enabled
    ? '<svg><use href="#icon-sound"></use></svg>'
    : '<svg><use href="#icon-mute"></use></svg>';

  if (!audio.enabled) {
    if (audio.gain) audio.gain.gain.setTargetAtTime(0, audio.context.currentTime, 0.08);
    return;
  }

  if (!audio.context) {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    audio.context = new AudioContext();
    audio.gain = audio.context.createGain();
    audio.gain.gain.value = 0;
    audio.gain.connect(audio.context.destination);
    audio.oscillators = [98, 147].map((frequency) => {
      const oscillator = audio.context.createOscillator();
      oscillator.type = "sine";
      oscillator.frequency.value = frequency;
      oscillator.connect(audio.gain);
      oscillator.start();
      return oscillator;
    });
  }

  await audio.context.resume();
  audio.gain.gain.setTargetAtTime(0.045, audio.context.currentTime, 0.08);
  setAudioTone();
}

function setAudioTone() {
  if (!audio.enabled || !audio.context) return;
  const base = state.mode === "focus" ? 92 : 72;
  const lift = state.intensity * 2.2;
  audio.oscillators.forEach((oscillator, index) => {
    oscillator.frequency.setTargetAtTime(base + lift + index * 49, audio.context.currentTime, 0.2);
  });
}

function resizeCanvas() {
  const ratio = window.devicePixelRatio || 1;
  els.canvas.width = Math.floor(window.innerWidth * ratio);
  els.canvas.height = Math.floor(window.innerHeight * ratio);
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
}

function seedParticles() {
  particles.length = 0;
  const count = Math.round(clamp(window.innerWidth / 16, 48, 118));
  for (let index = 0; index < count; index += 1) {
    particles.push({
      x: Math.random() * window.innerWidth,
      y: Math.random() * window.innerHeight,
      radius: 1.2 + Math.random() * 2.8,
      angle: Math.random() * Math.PI * 2,
      speed: 0.12 + Math.random() * 0.42,
      drift: Math.random() * 0.012 + 0.003,
    });
  }
}

function drawField(time) {
  const width = window.innerWidth;
  const height = window.innerHeight;
  const mood = moods[state.mood] ?? moods.calm;
  const progress = 1 - timer.remaining / Math.max(1, timer.total);
  const tempo = (state.intensity / 10) * mood.pulse + (timer.running ? 0.25 : 0);
  const [red, green, blue] = mood.color;

  ctx.clearRect(0, 0, width, height);

  const gradient = ctx.createLinearGradient(0, 0, width, height);
  gradient.addColorStop(0, `rgba(${red}, ${green}, ${blue}, 0.10)`);
  gradient.addColorStop(0.48, "rgba(255, 253, 250, 0.04)");
  gradient.addColorStop(1, "rgba(217, 154, 34, 0.10)");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, width, height);

  particles.forEach((particle, index) => {
    const pullX = (pointer.x * width - particle.x) * (pointer.active ? 0.0009 : 0.00025);
    const pullY = (pointer.y * height - particle.y) * (pointer.active ? 0.0009 : 0.00025);
    particle.angle += particle.drift * (1 + tempo);
    particle.x += Math.cos(particle.angle + progress * Math.PI * 2) * particle.speed + pullX;
    particle.y += Math.sin(particle.angle) * particle.speed + pullY;

    if (particle.x < -20) particle.x = width + 20;
    if (particle.x > width + 20) particle.x = -20;
    if (particle.y < -20) particle.y = height + 20;
    if (particle.y > height + 20) particle.y = -20;

    const pulse = Math.sin(time * 0.0015 + index) * 0.5 + 0.5;
    ctx.beginPath();
    ctx.arc(particle.x, particle.y, particle.radius + pulse * tempo, 0, Math.PI * 2);
    ctx.fillStyle = `rgba(${red}, ${green}, ${blue}, ${0.08 + pulse * 0.08})`;
    ctx.fill();
  });

  ctx.strokeStyle = `rgba(${red}, ${green}, ${blue}, 0.07)`;
  ctx.lineWidth = 1;
  for (let index = 0; index < particles.length; index += 1) {
    const a = particles[index];
    const b = particles[(index + 7) % particles.length];
    const dx = a.x - b.x;
    const dy = a.y - b.y;
    const distance = Math.hypot(dx, dy);
    if (distance < 150) {
      ctx.globalAlpha = 1 - distance / 150;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;

  requestAnimationFrame(drawField);
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, Number.isFinite(value) ? value : min));
}
