/**
 * Tawbah Official Analytics & Telemetry API — Cloudflare Worker + D1 SQL
 * Privacy-first, bot-filtered, idempotent real analytics for Tawbah (Android, Windows, macOS).
 */

const ALLOWED_ORIGINS = new Set([
  "https://saeedali33.github.io",
  "http://localhost:8080",
  "http://localhost:5500",
  "http://127.0.0.1:5500",
  "http://127.0.0.1:8080",
]);

const BOT_UA_REGEX = /bot|crawl|spider|slurp|facebookexternalhit|whatsapp|telegrambot|twitterbot|discordbot|preview|curl|wget|python-requests|headlesschrome|lighthouse/i;

let schemaReady = false;

function corsHeaders(origin) {
  const allowOrigin = ALLOWED_ORIGINS.has(origin) ? origin : "https://saeedali33.github.io";
  return {
    "Access-Control-Allow-Origin": allowOrigin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, Idempotency-Key",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function jsonResponse(body, status = 200, origin = "", extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      ...corsHeaders(origin),
      ...extraHeaders,
    },
  });
}

function errorResponse(code, message, status, origin = "") {
  return jsonResponse({ error: { code, message } }, status, origin);
}

async function sha256Hex(input) {
  const data = new TextEncoder().encode(input);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

async function constantTimeEqual(a, b) {
  const ha = await sha256Hex(String(a || ""));
  const hb = await sha256Hex(String(b || ""));
  if (ha.length !== hb.length) return false;
  let diff = 0;
  for (let i = 0; i < ha.length; i++) {
    diff |= ha.charCodeAt(i) ^ hb.charCodeAt(i);
  }
  return diff === 0;
}

function detectOS(ua) {
  const s = String(ua || "");
  if (/Android/i.test(s)) return "Android";
  if (/iPhone|iPad|iPod/i.test(s)) return "iOS";
  if (/Windows/i.test(s)) return "Windows";
  if (/Macintosh|Mac OS X/i.test(s)) return "macOS";
  if (/Linux/i.test(s)) return "Linux";
  return "Other";
}

function normalizeReferrer(rawRef, utmSource) {
  const src = String(utmSource || "").replace(/[^a-z0-9._ -]/gi, "").trim().toLowerCase();
  if (src) {
    if (src.includes("telegram") || src === "tg") return "Telegram";
    if (src.includes("whatsapp") || src === "wa") return "WhatsApp";
    if (src.includes("facebook") || src === "fb") return "Facebook";
    if (src.includes("youtube") || src === "yt") return "YouTube";
    if (src.includes("twitter") || src === "x") return "X / Twitter";
    return src.slice(0, 32);
  }
  const r = String(rawRef || "").trim().toLowerCase();
  if (!r) return "Direct";
  try {
    const host = new URL(r).hostname.replace(/^www\./, "");
    if (host.includes("saeedali33.github.io")) return "Direct";
    if (host.includes("t.me") || host.includes("telegram")) return "Telegram";
    if (host.includes("whatsapp")) return "WhatsApp";
    if (host.includes("facebook") || host.includes("fb.com")) return "Facebook";
    if (host.includes("google.")) return "Google";
    if (host.includes("bing.")) return "Bing";
    if (host.includes("youtube.") || host.includes("youtu.be")) return "YouTube";
    if (host.includes("twitter.") || host.includes("x.com") || host.includes("t.co")) return "X / Twitter";
    if (host.includes("github.com")) return "GitHub";
    return host.slice(0, 40);
  } catch {
    return "Direct";
  }
}

async function ensureSchema(db) {
  if (schemaReady) return;
  await db.batch([
    db.prepare(`CREATE TABLE IF NOT EXISTS daily_metrics (
      day TEXT PRIMARY KEY,
      page_views INTEGER NOT NULL DEFAULT 0,
      unique_visitors INTEGER NOT NULL DEFAULT 0,
      dl_android INTEGER NOT NULL DEFAULT 0,
      dl_windows INTEGER NOT NULL DEFAULT 0,
      dl_macos INTEGER NOT NULL DEFAULT 0,
      cta_instapay INTEGER NOT NULL DEFAULT 0,
      cta_telegram INTEGER NOT NULL DEFAULT 0,
      cta_paypal INTEGER NOT NULL DEFAULT 0
    )`),
    db.prepare(`CREATE TABLE IF NOT EXISTS visitor_sessions (
      session_key TEXT PRIMARY KEY,
      day TEXT NOT NULL,
      os TEXT NOT NULL,
      country TEXT NOT NULL,
      referrer TEXT NOT NULL,
      first_seen INTEGER NOT NULL,
      last_seen INTEGER NOT NULL
    )`),
    db.prepare(`CREATE TABLE IF NOT EXISTS download_events (
      event_id TEXT PRIMARY KEY,
      created_at INTEGER NOT NULL,
      day TEXT NOT NULL,
      platform TEXT NOT NULL,
      version TEXT NOT NULL,
      os TEXT NOT NULL,
      country TEXT NOT NULL,
      referrer TEXT NOT NULL,
      session_key TEXT NOT NULL
    )`),
    db.prepare(`CREATE TABLE IF NOT EXISTS dimension_rollups (
      day TEXT NOT NULL,
      dim_type TEXT NOT NULL,
      dim_key TEXT NOT NULL,
      count INTEGER NOT NULL DEFAULT 0,
      PRIMARY KEY (day, dim_type, dim_key)
    )`),
    db.prepare(`CREATE TABLE IF NOT EXISTS kv_cache (
      cache_key TEXT PRIMARY KEY,
      payload TEXT NOT NULL,
      updated_at INTEGER NOT NULL
    )`),
  ]);
  schemaReady = true;
}

async function getGithubReleaseBaseline(db) {
  const nowSec = Math.floor(Date.now() / 1000);
  try {
    const cached = await db
      .prepare("SELECT payload, updated_at FROM kv_cache WHERE cache_key = 'gh_releases'")
      .first();
    if (cached && nowSec - Number(cached.updated_at) < 600) {
      return JSON.parse(cached.payload);
    }
  } catch {}

  const baseline = { android: 0, windows: 0, macos: 0, total: 0 };
  try {
    const res = await fetch("https://api.github.com/repos/saeedali33/Tawbah/releases", {
      headers: { "User-Agent": "Tawbah-Cloudflare-Analytics/1.0", Accept: "application/vnd.github+json" },
    });
    if (res.ok) {
      const releases = await res.json();
      if (Array.isArray(releases)) {
        for (const rel of releases) {
          for (const asset of rel.assets || []) {
            const name = String(asset.name || "").toLowerCase();
            const count = Number(asset.download_count || 0);
            if (name.endsWith(".apk")) baseline.android += count;
            else if (name.endsWith(".exe")) baseline.windows += count;
            else if (name.endsWith(".dmg") || name.endsWith(".zip")) baseline.macos += count;
          }
        }
      }
      baseline.total = baseline.android + baseline.windows + baseline.macos;
      await db
        .prepare(
          "INSERT INTO kv_cache (cache_key, payload, updated_at) VALUES ('gh_releases', ?1, ?2) ON CONFLICT(cache_key) DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at"
        )
        .bind(JSON.stringify(baseline), nowSec)
        .run();
      return baseline;
    }
  } catch {}

  try {
    const stale = await db
      .prepare("SELECT payload FROM kv_cache WHERE cache_key = 'gh_releases'")
      .first();
    if (stale) return JSON.parse(stale.payload);
  } catch {}
  return baseline;
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders(origin) });
    }

    if (!env.DB) {
      return errorResponse("DB_NOT_CONFIGURED", "Cloudflare D1 database binding DB is missing", 500, origin);
    }

    await ensureSchema(env.DB);
    const url = new URL(request.url);
    const path = url.pathname;

    // -------------------------------------------------------------------------
    // 1. POST /api/v1/events — Record Real Pageview, Heartbeat, Download, or CTA
    // -------------------------------------------------------------------------
    if (request.method === "POST" && path === "/api/v1/events") {
      const ua = request.headers.get("User-Agent") || "";
      if (BOT_UA_REGEX.test(ua)) {
        return jsonResponse({ recorded: false, reason: "bot_filtered" }, 202, origin);
      }

      let body;
      try {
        body = await request.json();
      } catch {
        return errorResponse("INVALID_JSON", "Request body must be valid JSON", 400, origin);
      }

      const type = String(body.type || "").trim();
      if (!["pageview", "heartbeat", "download", "cta"].includes(type)) {
        return errorResponse("VALIDATION_ERROR", "Invalid event type", 422, origin);
      }

      const nowSec = Math.floor(Date.now() / 1000);
      const day = new Date().toISOString().slice(0, 10);
      const ip = request.headers.get("CF-Connecting-IP") || "0.0.0.0";
      const country = String((request.cf && request.cf.country) || request.headers.get("CF-IPCountry") || "UN").toUpperCase();
      const os = detectOS(ua);
      const referrer = normalizeReferrer(body.referrer, body.utmSource);
      const salt = String(env.PRIVACY_SALT || "tawbah-sanctuary-v1");
      const sessionKey = (await sha256Hex(`${day}|${ip}|${ua}|${salt}`)).slice(0, 32);

      await env.DB.prepare("INSERT OR IGNORE INTO daily_metrics (day) VALUES (?1)").bind(day).run();

      if (type === "pageview") {
        const ins = await env.DB.prepare(
          "INSERT OR IGNORE INTO visitor_sessions (session_key, day, os, country, referrer, first_seen, last_seen) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?6)"
        )
          .bind(sessionKey, day, os, country, referrer, nowSec)
          .run();

        const isNewUnique = Number((ins.meta && ins.meta.changes) || 0) > 0;
        if (!isNewUnique) {
          await env.DB.prepare("UPDATE visitor_sessions SET last_seen = ?1 WHERE session_key = ?2")
            .bind(nowSec, sessionKey)
            .run();
        }

        const stmts = [
          env.DB.prepare(
            `UPDATE daily_metrics SET page_views = page_views + 1${
              isNewUnique ? ", unique_visitors = unique_visitors + 1" : ""
            } WHERE day = ?1`
          ).bind(day),
        ];

        if (isNewUnique) {
          stmts.push(
            env.DB.prepare(
              "INSERT INTO dimension_rollups (day, dim_type, dim_key, count) VALUES (?1, 'country', ?2, 1) ON CONFLICT(day, dim_type, dim_key) DO UPDATE SET count = count + 1"
            ).bind(day, country),
            env.DB.prepare(
              "INSERT INTO dimension_rollups (day, dim_type, dim_key, count) VALUES (?1, 'os', ?2, 1) ON CONFLICT(day, dim_type, dim_key) DO UPDATE SET count = count + 1"
            ).bind(day, os),
            env.DB.prepare(
              "INSERT INTO dimension_rollups (day, dim_type, dim_key, count) VALUES (?1, 'referrer', ?2, 1) ON CONFLICT(day, dim_type, dim_key) DO UPDATE SET count = count + 1"
            ).bind(day, referrer)
          );
        }
        await env.DB.batch(stmts);
        return jsonResponse({ recorded: true, unique: isNewUnique }, 201, origin);
      }

      if (type === "heartbeat") {
        await env.DB.prepare("UPDATE visitor_sessions SET last_seen = ?1 WHERE session_key = ?2")
          .bind(nowSec, sessionKey)
          .run();
        return jsonResponse({ recorded: true }, 200, origin);
      }

      if (type === "download") {
        const platform = String(body.platform || "").toLowerCase();
        if (!["android", "windows", "macos"].includes(platform)) {
          return errorResponse("VALIDATION_ERROR", "platform must be android, windows, or macos", 422, origin);
        }
        const version = String(body.version || "1.4.0").slice(0, 16);
        const headerKey = request.headers.get("Idempotency-Key") || String(body.idempotencyKey || "").trim();
        // Atomic idempotency: at most 1 counted download per session+platform per 10-minute window unless distinct key supplied
        const bucket = Math.floor(nowSec / 600);
        const eventId = headerKey
          ? (await sha256Hex(`dl:${sessionKey}:${platform}:${headerKey}`)).slice(0, 36)
          : (await sha256Hex(`dl:${sessionKey}:${platform}:${bucket}`)).slice(0, 36);

        const dlIns = await env.DB.prepare(
          "INSERT OR IGNORE INTO download_events (event_id, created_at, day, platform, version, os, country, referrer, session_key) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)"
        )
          .bind(eventId, nowSec, day, platform, version, os, country, referrer, sessionKey)
          .run();

        const counted = Number((dlIns.meta && dlIns.meta.changes) || 0) > 0;
        if (counted) {
          const col = platform === "android" ? "dl_android" : platform === "windows" ? "dl_windows" : "dl_macos";
          await env.DB.prepare(`UPDATE daily_metrics SET ${col} = ${col} + 1 WHERE day = ?1`).bind(day).run();
        }
        return jsonResponse({ recorded: true, counted }, counted ? 201 : 200, origin);
      }

      if (type === "cta") {
        const target = String(body.target || "").toLowerCase();
        if (!["instapay", "telegram", "paypal"].includes(target)) {
          return errorResponse("VALIDATION_ERROR", "target must be instapay, telegram, or paypal", 422, origin);
        }
        const col = target === "instapay" ? "cta_instapay" : target === "telegram" ? "cta_telegram" : "cta_paypal";
        await env.DB.prepare(`UPDATE daily_metrics SET ${col} = ${col} + 1 WHERE day = ?1`).bind(day).run();
        return jsonResponse({ recorded: true }, 201, origin);
      }
    }

    // -------------------------------------------------------------------------
    // 2. GET /api/v1/stats/public — Genuine Public Counters for Homepage
    // -------------------------------------------------------------------------
    if (request.method === "GET" && path === "/api/v1/stats/public") {
      const nowSec = Math.floor(Date.now() / 1000);
      const activeCutoff = nowSec - 300;

      const [totalsRow, activeRow, ghBaseline] = await Promise.all([
        env.DB.prepare(
          `SELECT
            COALESCE(SUM(page_views), 0) AS total_views,
            COALESCE(SUM(unique_visitors), 0) AS unique_visitors,
            COALESCE(SUM(dl_android), 0) AS dl_android,
            COALESCE(SUM(dl_windows), 0) AS dl_windows,
            COALESCE(SUM(dl_macos), 0) AS dl_macos
          FROM daily_metrics`
        ).first(),
        env.DB.prepare("SELECT COUNT(*) AS active_now FROM visitor_sessions WHERE last_seen >= ?1")
          .bind(activeCutoff)
          .first(),
        getGithubReleaseBaseline(env.DB),
      ]);

      const androidTotal = Number(totalsRow.dl_android || 0) + Number(ghBaseline.android || 0);
      const windowsTotal = Number(totalsRow.dl_windows || 0) + Number(ghBaseline.windows || 0);
      const macosTotal = Number(totalsRow.dl_macos || 0) + Number(ghBaseline.macos || 0);

      return jsonResponse(
        {
          totalViews: Number(totalsRow.total_views || 0),
          uniqueVisitors: Number(totalsRow.unique_visitors || 0),
          activeNow: Math.max(1, Number(activeRow.active_now || 0)),
          downloads: {
            total: androidTotal + windowsTotal + macosTotal,
            android: androidTotal,
            windows: windowsTotal,
            macos: macosTotal,
            directWeb: {
              android: Number(totalsRow.dl_android || 0),
              windows: Number(totalsRow.dl_windows || 0),
              macos: Number(totalsRow.dl_macos || 0),
            },
            githubReleases: ghBaseline,
          },
          version: "1.4.0",
        },
        200,
        origin,
        { "Cache-Control": "public, max-age=10" }
      );
    }

    // -------------------------------------------------------------------------
    // 3. GET /api/v1/stats/admin — Protected Owner Analytics Dashboard API
    // -------------------------------------------------------------------------
    if (request.method === "GET" && path === "/api/v1/stats/admin") {
      const authHeader = request.headers.get("Authorization") || "";
      const token = authHeader.startsWith("Bearer ") ? authHeader.slice(7).trim() : "";
      if (!env.ADMIN_SECRET || !token) {
        return errorResponse("UNAUTHORIZED", "Admin secret token required", 401, origin);
      }
      const authorized = await constantTimeEqual(token, env.ADMIN_SECRET);
      if (!authorized) {
        return errorResponse("FORBIDDEN", "Invalid admin token", 403, origin);
      }

      const days = Math.min(90, Math.max(7, Number(url.searchParams.get("days") || 30)));
      const cutoffDay = new Date(Date.now() - (days - 1) * 86400000).toISOString().slice(0, 10);
      const today = new Date().toISOString().slice(0, 10);
      const activeCutoff = Math.floor(Date.now() / 1000) - 300;

      const [totalsRow, todayRow, activeRow, seriesRes, countriesRes, osRes, refRes, recentDlRes, ghBaseline] =
        await Promise.all([
          env.DB.prepare(
            `SELECT
              COALESCE(SUM(page_views), 0) AS total_views,
              COALESCE(SUM(unique_visitors), 0) AS unique_visitors,
              COALESCE(SUM(dl_android), 0) AS dl_android,
              COALESCE(SUM(dl_windows), 0) AS dl_windows,
              COALESCE(SUM(dl_macos), 0) AS dl_macos,
              COALESCE(SUM(cta_instapay), 0) AS cta_instapay,
              COALESCE(SUM(cta_telegram), 0) AS cta_telegram,
              COALESCE(SUM(cta_paypal), 0) AS cta_paypal
            FROM daily_metrics`
          ).first(),
          env.DB.prepare("SELECT * FROM daily_metrics WHERE day = ?1").bind(today).first(),
          env.DB.prepare("SELECT COUNT(*) AS active_now FROM visitor_sessions WHERE last_seen >= ?1")
            .bind(activeCutoff)
            .first(),
          env.DB.prepare("SELECT * FROM daily_metrics WHERE day >= ?1 ORDER BY day ASC").bind(cutoffDay).all(),
          env.DB.prepare(
            "SELECT dim_key AS country, SUM(count) AS visitors FROM dimension_rollups WHERE dim_type = 'country' AND day >= ?1 GROUP BY dim_key ORDER BY visitors DESC LIMIT 15"
          )
            .bind(cutoffDay)
            .all(),
          env.DB.prepare(
            "SELECT dim_key AS os, SUM(count) AS visitors FROM dimension_rollups WHERE dim_type = 'os' AND day >= ?1 GROUP BY dim_key ORDER BY visitors DESC"
          )
            .bind(cutoffDay)
            .all(),
          env.DB.prepare(
            "SELECT dim_key AS referrer, SUM(count) AS visitors FROM dimension_rollups WHERE dim_type = 'referrer' AND day >= ?1 GROUP BY dim_key ORDER BY visitors DESC LIMIT 12"
          )
            .bind(cutoffDay)
            .all(),
          env.DB.prepare(
            "SELECT created_at, platform, version, os, country, referrer FROM download_events ORDER BY created_at DESC LIMIT 25"
          ).all(),
          getGithubReleaseBaseline(env.DB),
        ]);

      const webAndroid = Number(totalsRow.dl_android || 0);
      const webWindows = Number(totalsRow.dl_windows || 0);
      const webMacos = Number(totalsRow.dl_macos || 0);
      const totalAndroid = webAndroid + Number(ghBaseline.android || 0);
      const totalWindows = webWindows + Number(ghBaseline.windows || 0);
      const totalMacos = webMacos + Number(ghBaseline.macos || 0);

      const tRow = todayRow || {};
      const todayDownloads =
        Number(tRow.dl_android || 0) + Number(tRow.dl_windows || 0) + Number(tRow.dl_macos || 0);

      return jsonResponse(
        {
          generatedAt: new Date().toISOString(),
          rangeDays: days,
          kpis: {
            activeNow: Number(activeRow.active_now || 0),
            todayViews: Number(tRow.page_views || 0),
            todayUniques: Number(tRow.unique_visitors || 0),
            todayDownloads,
            totalViews: Number(totalsRow.total_views || 0),
            totalUniques: Number(totalsRow.unique_visitors || 0),
            totalDownloads: totalAndroid + totalWindows + totalMacos,
            downloadsByPlatform: {
              android: totalAndroid,
              windows: totalWindows,
              macos: totalMacos,
              webOnly: { android: webAndroid, windows: webWindows, macos: webMacos },
              githubReleases: ghBaseline,
            },
            ctaClicks: {
              instapay: Number(totalsRow.cta_instapay || 0),
              telegram: Number(totalsRow.cta_telegram || 0),
              paypal: Number(totalsRow.cta_paypal || 0),
            },
          },
          dailySeries: (seriesRes && seriesRes.results) || [],
          countries: (countriesRes && countriesRes.results) || [],
          operatingSystems: (osRes && osRes.results) || [],
          referrers: (refRes && refRes.results) || [],
          recentDownloads: (recentDlRes && recentDlRes.results) || [],
        },
        200,
        origin,
        { "Cache-Control": "no-store" }
      );
    }

    return errorResponse("NOT_FOUND", "Endpoint not found", 404, origin);
  },
};
