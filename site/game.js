"use strict";

// Must match KEY in worker/src/index.js. This only keeps the answer from
// being readable at a glance in today.json; it is not real security.
const KEY = "volos-vocabulary";
const MAX_GUESSES = 6;
const STATS_KEY = "vv-stats";
const GAME_KEY = "vv-game";
const STATS_API = (document.querySelector('meta[name="stats-api"]')?.content || "").replace(/\/$/, "");

const $ = (id) => document.getElementById(id);

let answer = "";
let hint = "";
let puzzle = 0;
let allowed = new Set();
let state = null; // { n, guesses: [], hintUsed, status: "playing"|"won"|"lost" }
let current = "";
let busy = false;

function decode(b64) {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const key = new TextEncoder().encode(KEY);
  const plain = bytes.map((b, i) => b ^ key[i % key.length]);
  return JSON.parse(new TextDecoder().decode(plain));
}

function load(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}
function save(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ }
}

// Accept anything in the public list, plus today's answer (which may be a
// word the public list doesn't contain).
function isAllowed(word) {
  return allowed.has(word) || word === answer;
}

// Wordle scoring with correct handling of repeated letters.
function score(guess) {
  const result = Array(answer.length).fill("absent");
  const left = {};
  for (let i = 0; i < answer.length; i++) {
    if (guess[i] === answer[i]) result[i] = "correct";
    else left[answer[i]] = (left[answer[i]] || 0) + 1;
  }
  for (let i = 0; i < answer.length; i++) {
    if (result[i] !== "correct" && left[guess[i]] > 0) {
      result[i] = "present";
      left[guess[i]]--;
    }
  }
  return result;
}

// ---------- rendering ----------

function buildBoard() {
  document.documentElement.style.setProperty("--len", answer.length);
  const board = $("board");
  board.innerHTML = "";
  for (let r = 0; r < MAX_GUESSES; r++) {
    const row = document.createElement("div");
    row.className = "row";
    for (let c = 0; c < answer.length; c++) {
      const tile = document.createElement("div");
      tile.className = "tile";
      row.appendChild(tile);
    }
    board.appendChild(row);
  }
}

function buildKeyboard() {
  const rows = ["QWERTYUIOP", "ASDFGHJKL", "+ZXCVBNM-"];
  const kb = $("keyboard");
  kb.innerHTML = "";
  for (const letters of rows) {
    const row = document.createElement("div");
    row.className = "krow";
    for (const ch of letters) {
      const b = document.createElement("button");
      if (ch === "+") { b.textContent = "Enter"; b.className = "wide"; b.dataset.key = "Enter"; }
      else if (ch === "-") { b.textContent = "⌫"; b.className = "wide"; b.dataset.key = "Backspace"; b.setAttribute("aria-label", "Backspace"); }
      else { b.textContent = ch; b.dataset.key = ch; }
      row.appendChild(b);
    }
    kb.appendChild(row);
  }
  kb.addEventListener("click", (e) => {
    const key = e.target.closest("button")?.dataset.key;
    if (key) press(key);
  });
}

function rowEl(i) { return $("board").children[i]; }

function paintRow(i, guess, colors, animate) {
  const tiles = rowEl(i).children;
  [...tiles].forEach((tile, c) => {
    tile.textContent = guess[c] || "";
    tile.className = "tile" + (guess[c] ? " filled" : "");
    if (!colors) return;
    const apply = () => { tile.classList.add(colors[c]); };
    if (animate) {
      setTimeout(() => {
        tile.classList.add("flip");
        setTimeout(apply, 250);
      }, c * 250);
    } else apply();
  });
}

function paintKeys() {
  const rank = { absent: 1, present: 2, correct: 3 };
  const best = {};
  for (const g of state.guesses) {
    score(g).forEach((col, i) => {
      if ((rank[col] || 0) > (rank[best[g[i]]] || 0)) best[g[i]] = col;
    });
  }
  document.querySelectorAll("#keyboard button[data-key]").forEach((b) => {
    b.classList.remove("correct", "present", "absent");
    if (best[b.dataset.key]) b.classList.add(best[b.dataset.key]);
  });
}

function showHint() {
  $("hint").textContent = hint;
  $("hint").hidden = false;
  $("hint-btn").disabled = true;
}

let toastTimer;
function toast(msg, ms = 1500) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("show"), ms);
}

function shake() {
  const r = rowEl(state.guesses.length);
  r.classList.remove("shake");
  void r.offsetWidth;
  r.classList.add("shake");
}

// ---------- input ----------

function press(key) {
  if (busy || !state || state.status !== "playing") return;
  if (key === "Enter") return submit();
  if (key === "Backspace") current = current.slice(0, -1);
  else if (/^[A-Z]$/.test(key) && current.length < answer.length) current += key;
  else return;
  paintRow(state.guesses.length, current);
}

function submit() {
  if (current.length < answer.length) { shake(); return toast("Not enough letters"); }
  if (!isAllowed(current)) { shake(); return toast("Not in Volo's vocabulary"); }

  const guess = current;
  const row = state.guesses.length;
  state.guesses.push(guess);
  current = "";
  busy = true;
  paintRow(row, guess, score(guess), true);

  if (guess === answer) state.status = "won";
  else if (state.guesses.length === MAX_GUESSES) state.status = "lost";
  save(GAME_KEY, state);

  setTimeout(() => {
    busy = false;
    paintKeys();
    if (state.status !== "playing") finish(true);
  }, answer.length * 250 + 300);
}

// ---------- end of game, stats, share ----------

function recordStats() {
  const s = load(STATS_KEY, { played: 0, wins: 0, streak: 0, max: 0, dist: {}, last: 0 });
  if (s.last === puzzle) return s;
  s.played++;
  if (state.status === "won") {
    s.wins++;
    s.streak = s.last === puzzle - 1 ? s.streak + 1 : 1;
    s.max = Math.max(s.max, s.streak);
    s.dist[state.guesses.length] = (s.dist[state.guesses.length] || 0) + 1;
  } else s.streak = 0;
  s.last = puzzle;
  save(STATS_KEY, s);
  return s;
}

const PRAISE = ["Legendary!", "Critical hit!", "Inspired!", "Well rolled!", "Close call!", "Phew!"];

// ---------- global stats (optional; see worker/) ----------

function clientId() {
  let id = load("vv-client", null);
  if (!id) { id = crypto.randomUUID(); save("vv-client", id); }
  return id;
}

// Send this game's result once. Retried on later visits if it failed.
async function reportResult() {
  if (!STATS_API || state.reported || state.status === "playing") return;
  try {
    const res = await fetch(`${STATS_API}/result`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        puzzle,
        guesses: state.status === "won" ? state.guesses.length : 0,
        hint: state.hintUsed,
        client: clientId(),
      }),
    });
    if (res.ok || res.status === 429 || res.status === 400) {
      state.reported = true;
      save(GAME_KEY, state);
    }
  } catch { /* offline; try again next visit */ }
}

async function showGlobal() {
  if (!STATS_API || state?.status === "playing") return;
  try {
    const g = await (await fetch(`${STATS_API}/stats?puzzle=${puzzle}`)).json();
    if (!g.total) return;
    const keys = ["1", "2", "3", "4", "5", "6", "X"];
    const top = Math.max(1, ...keys.map((k) => g.dist[k]));
    const mine = state.status === "won" ? String(state.guesses.length) : "X";
    const box = $("global-dist");
    box.innerHTML = "";
    box.classList.add("global");
    for (const k of keys) {
      const n = g.dist[k];
      const pct = Math.round((100 * n) / g.total);
      const bar = document.createElement("div");
      bar.className = "bar" + (k === mine ? " current" : "");
      bar.innerHTML = `<span>${k}</span><div style="width:${Math.max(8, (100 * n) / top)}%">${pct}%</div>`;
      box.appendChild(bar);
    }
    const players = `${g.total} ${g.total === 1 ? "player" : "players"}`;
    $("global-meta").textContent = `· ${players} · ${Math.round((100 * g.hints) / g.total)}% used the hint`;
    $("global").hidden = false;
  } catch { /* stats are a bonus; ignore failures */ }
}

function finish(fresh) {
  if (fresh) recordStats();
  reportResult();
  if (state.status === "won") {
    rowEl(state.guesses.length - 1).classList.add("win");
    if (fresh) toast(PRAISE[state.guesses.length - 1], 1800);
  }
  $("result").hidden = false;
  $("result-title").textContent = state.status === "won" ? "Victory" : "Critical fail";
  $("result-word").textContent = answer;
  $("result-hint").textContent = hint;
  $("share-row").hidden = false;
  $("hint-btn").disabled = true;
  setTimeout(openStats, fresh ? 1600 : 0);
}

function openStats() {
  const s = load(STATS_KEY, { played: 0, wins: 0, streak: 0, max: 0, dist: {} });
  $("st-played").textContent = s.played;
  $("st-win").textContent = s.played ? Math.round((100 * s.wins) / s.played) : 0;
  $("st-streak").textContent = s.streak;
  $("st-max").textContent = s.max;
  const top = Math.max(1, ...Object.values(s.dist));
  const dist = $("dist");
  dist.innerHTML = "";
  for (let i = 1; i <= MAX_GUESSES; i++) {
    const n = s.dist[i] || 0;
    const bar = document.createElement("div");
    bar.className = "bar" + (state?.status === "won" && state.guesses.length === i ? " current" : "");
    bar.innerHTML = `<span>${i}</span><div style="width:${Math.max(8, (100 * n) / top)}%">${n}</div>`;
    dist.appendChild(bar);
  }
  $("stats-dialog").showModal();
  showGlobal();
}

function shareText() {
  const tries = state.status === "won" ? state.guesses.length : "X";
  const icons = { correct: "🟩", present: "🟨", absent: "⬛" };
  const grid = state.guesses.map((g) => score(g).map((c) => icons[c]).join("")).join("\n");
  return `Volo's Vocabulary #${puzzle} ${tries}/${MAX_GUESSES}${state.hintUsed ? " 💡" : ""}\n${grid}\n${location.origin}${location.pathname}`;
}

async function share() {
  const text = shareText();
  try {
    if (navigator.share && matchMedia("(pointer: coarse)").matches) await navigator.share({ text });
    else { await navigator.clipboard.writeText(text); toast("Copied to clipboard"); }
  } catch { /* user cancelled */ }
}

function countdown() {
  const now = new Date();
  const next = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1);
  const s = Math.max(0, Math.floor((next - now) / 1000));
  const pad = (x) => String(x).padStart(2, "0");
  $("countdown").textContent = `${pad(Math.floor(s / 3600))}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}`;
}

// ---------- theme ----------

// With no saved choice the page follows the system setting (see style.css).
function currentTheme() {
  return document.documentElement.dataset.theme ||
    (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
}

function labelThemeButton() {
  const next = currentTheme() === "dark" ? "light" : "dark";
  $("theme-btn").setAttribute("aria-label", `Switch to ${next} mode`);
  $("theme-btn").title = `Switch to ${next} mode`;
}

function toggleTheme() {
  const next = currentTheme() === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("vv-theme", next); } catch { /* private mode */ }
  labelThemeButton();
}

// ---------- start ----------

async function init() {
  buildKeyboard();
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return;
    if (e.key === "Enter" || e.key === "Backspace") press(e.key);
    else if (/^[a-z]$/i.test(e.key)) press(e.key.toUpperCase());
  });
  document.querySelectorAll("[data-close]").forEach((b) =>
    b.addEventListener("click", () => b.closest("dialog").close()));
  document.querySelectorAll("dialog").forEach((d) =>
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); }));
  $("help-btn").addEventListener("click", () => $("help-dialog").showModal());
  $("theme-btn").addEventListener("click", toggleTheme);
  labelThemeButton();
  $("stats-btn").addEventListener("click", openStats);
  $("share-btn").addEventListener("click", share);
  $("hint-btn").addEventListener("click", () => {
    state.hintUsed = true;
    save(GAME_KEY, state);
    showHint();
  });

  try {
    const [today, words] = await Promise.all([
      fetch("today.json", { cache: "no-store" }).then((r) => r.json()),
      fetch("guesses.txt").then((r) => r.text()),
    ]);
    ({ w: answer, h: hint } = decode(today.d));
    puzzle = today.n;
    allowed = new Set(words.split("\n"));
  } catch (err) {
    $("puzzle-label").textContent = "Couldn't load today's puzzle";
    console.error(err);
    return;
  }

  $("puzzle-label").textContent = `#${puzzle} · ${answer.length} letters`;
  buildBoard();

  state = load(GAME_KEY, null);
  if (!state || state.n !== puzzle) state = { n: puzzle, guesses: [], hintUsed: false, status: "playing" };
  state.guesses.forEach((g, i) => paintRow(i, g, score(g), false));
  paintKeys();
  $("hint-btn").disabled = false;
  if (state.hintUsed) showHint();
  if (state.status !== "playing") finish(false);
  else if (!localStorage.getItem(STATS_KEY)) $("help-dialog").showModal();

  countdown();
  setInterval(countdown, 1000);
}

init();
