-- Tawbah Official Website Analytics Schema (Cloudflare D1 SQLite)

CREATE TABLE IF NOT EXISTS daily_metrics (
  day TEXT PRIMARY KEY,
  page_views INTEGER NOT NULL DEFAULT 0,
  unique_visitors INTEGER NOT NULL DEFAULT 0,
  dl_android INTEGER NOT NULL DEFAULT 0,
  dl_windows INTEGER NOT NULL DEFAULT 0,
  dl_macos INTEGER NOT NULL DEFAULT 0,
  cta_instapay INTEGER NOT NULL DEFAULT 0,
  cta_telegram INTEGER NOT NULL DEFAULT 0,
  cta_paypal INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS visitor_sessions (
  session_key TEXT PRIMARY KEY,
  day TEXT NOT NULL,
  os TEXT NOT NULL,
  country TEXT NOT NULL,
  referrer TEXT NOT NULL,
  first_seen INTEGER NOT NULL,
  last_seen INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_last_seen ON visitor_sessions(last_seen);
CREATE INDEX IF NOT EXISTS idx_sessions_day ON visitor_sessions(day);

CREATE TABLE IF NOT EXISTS download_events (
  event_id TEXT PRIMARY KEY,
  created_at INTEGER NOT NULL,
  day TEXT NOT NULL,
  platform TEXT NOT NULL,
  version TEXT NOT NULL,
  os TEXT NOT NULL,
  country TEXT NOT NULL,
  referrer TEXT NOT NULL,
  session_key TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_downloads_created ON download_events(created_at DESC);

CREATE TABLE IF NOT EXISTS dimension_rollups (
  day TEXT NOT NULL,
  dim_type TEXT NOT NULL,
  dim_key TEXT NOT NULL,
  count INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, dim_type, dim_key)
);

CREATE TABLE IF NOT EXISTS kv_cache (
  cache_key TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  updated_at INTEGER NOT NULL
);
