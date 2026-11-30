// Volo's Vocabulary: the whole site runs on this one Cloudflare Worker.
//
//   static files      site/ (index.html, game.js, style.css, guesses.txt)
//   GET  /today.json  today's word + hint, lightly encoded, from the WORDLIST secret
//   POST /result      {puzzle, guesses (1-6, 0 = loss), hint, client} -> record once
//   GET  /stats?puzzle=N                                             -> distribution
//
// WORDLIST holds {"start": "YYYY-MM-DD", "words": [[word, hint], ...]}, made by
// scripts/make_secret.py. Only today's entry ever leaves the Worker.

const KEY = "volos-vocabulary"; // must match KEY in site/game.js
const MAX_PER_IP = 20;
const DAY_MS = 86_400_000;

let cachedList = null; // parsed WORDLIST, reused while the isolate is warm

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const list = await wordList(env);
    const today = puzzleNumber(list.start, Date.now());

    if (url.pathname === "/today.json" && (request.method === "GET" || request.method === "HEAD")) {
      const [w, h] = list.words[(today - 1) % list.words.length];
      return json({ n: today, d: encode({ w, h }) }, 200, {
        // Cache until the next UTC midnight, so the switch-over is exact.
        "Cache-Control": `public, max-age=${Math.max(1, Math.floor(secondsToMidnight()))}`,
      });
    }

    if (url.pathname === "/stats" && request.method === "GET") {
      const puzzle = Number(url.searchParams.get("puzzle"));
      if (!Number.isInteger(puzzle) || puzzle < 1 || puzzle > today + 1) {
        return json({ error: "bad puzzle" }, 400);
      }
      const { results } = await env.DB.prepare(
        "SELECT guesses, COUNT(*) AS n, SUM(hint) AS h FROM results WHERE puzzle = ? GROUP BY guesses",
      ).bind(puzzle).all();
      const dist = { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, X: 0 };
      let total = 0;
      let hints = 0;
      for (const row of results) {
        dist[row.guesses === 0 ? "X" : row.guesses] = row.n;
        total += row.n;
        hints += row.h;
      }
      return json({ puzzle, total, hints, dist }, 200, { "Cache-Control": "public, max-age=60" });
    }

    if (url.pathname === "/result" && request.method === "POST") {
      // Only accept posts from our own page.
      const origin = request.headers.get("Origin");
      if (!origin || new URL(origin).host !== url.host) return json({ error: "origin not allowed" }, 403);

      let body;
      try { body = await request.json(); } catch { return json({ error: "bad json" }, 400); }
      const { puzzle, guesses, hint, client } = body || {};
      if (!Number.isInteger(puzzle) || puzzle < 1 || Math.abs(puzzle - today) > 1) {
        return json({ error: "bad puzzle" }, 400);
      }
      if (!Number.isInteger(guesses) || guesses < 0 || guesses > 6) {
        return json({ error: "bad guesses" }, 400);
      }
      if (typeof client !== "string" || !/^[0-9a-f-]{36}$/.test(client)) {
        return json({ error: "bad client" }, 400);
      }

      const ip = await hash(`${env.IP_SALT || ""}:${puzzle}:${request.headers.get("CF-Connecting-IP") || ""}`);
      const seen = await env.DB.prepare(
        "SELECT COUNT(*) AS n FROM results WHERE puzzle = ? AND ip = ?",
      ).bind(puzzle, ip).first();
      if (seen.n >= MAX_PER_IP) return json({ ok: false, reason: "rate limited" }, 429);

      await env.DB.prepare(
        "INSERT OR IGNORE INTO results (puzzle, client, ip, guesses, hint, created) VALUES (?, ?, ?, ?, ?, ?)",
      ).bind(puzzle, client, ip, guesses, hint ? 1 : 0, Date.now()).run();
      return json({ ok: true });
    }

    // Anything else is a static file (served before the Worker runs) or missing.
    return env.ASSETS.fetch(request);
  },
};

// WORDLIST is gzipped JSON, base64-encoded (Cloudflare caps secrets at ~5 KB).
async function wordList(env) {
  if (!cachedList) {
    const bytes = Uint8Array.from(atob(env.WORDLIST.trim()), (c) => c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    cachedList = JSON.parse(await new Response(stream).text());
  }
  return cachedList;
}

// #1 on the start date (UTC), and #1 before it too.
function puzzleNumber(start, now) {
  const days = Math.floor((now - Date.parse(`${start}T00:00:00Z`)) / DAY_MS);
  return Math.max(days, 0) + 1;
}

function secondsToMidnight() {
  const now = new Date();
  return (Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1) - now) / 1000;
}

// XOR with KEY then base64: keeps the answer from being readable at a glance.
function encode(obj) {
  const raw = new TextEncoder().encode(JSON.stringify(obj));
  const key = new TextEncoder().encode(KEY);
  let bin = "";
  raw.forEach((b, i) => { bin += String.fromCharCode(b ^ key[i % key.length]); });
  return btoa(bin);
}

function json(body, status = 200, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...extra },
  });
}

async function hash(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].slice(0, 12).map((b) => b.toString(16).padStart(2, "0")).join("");
}
