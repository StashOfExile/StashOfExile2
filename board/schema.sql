-- StashOfExile2 community board (D1 / SQLite). Safe to run again: everything is IF NOT EXISTS.
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,                -- made by the board (no login: one per install)
  name TEXT NOT NULL,
  admin INTEGER NOT NULL DEFAULT 0,   -- set by entering ADMIN_KEY in the app
  banned INTEGER NOT NULL DEFAULT 0,
  created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  hash TEXT PRIMARY KEY,              -- sha256 of the token the app keeps
  user_id TEXT NOT NULL,
  created INTEGER NOT NULL,
  expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS joins (    -- new accounts per internet address per day (stops vote stuffing)
  ip TEXT NOT NULL,                   -- sha256 of the address + the day, never the address itself
  n INTEGER NOT NULL,
  day TEXT NOT NULL,
  PRIMARY KEY (ip)
);
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,                 -- 'strat' or 'one'
  author_id TEXT NOT NULL,
  data TEXT NOT NULL,                 -- the strat / one-liner JSON (the standard layout)
  search TEXT NOT NULL,               -- lower-case text for search
  category TEXT, type TEXT, tags TEXT,
  score INTEGER NOT NULL DEFAULT 0,
  reports INTEGER NOT NULL DEFAULT 0,
  hidden INTEGER NOT NULL DEFAULT 0,
  promoted INTEGER NOT NULL DEFAULT 0,
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS posts_list ON posts (kind, hidden, score, created);
CREATE TABLE IF NOT EXISTS votes (
  post_id INTEGER NOT NULL, user_id TEXT NOT NULL, created INTEGER NOT NULL,
  PRIMARY KEY (post_id, user_id)
);
CREATE TABLE IF NOT EXISTS reports (
  post_id INTEGER NOT NULL, user_id TEXT NOT NULL, reason TEXT, created INTEGER NOT NULL,
  PRIMARY KEY (post_id, user_id)
);
-- 2.31.0: the community Mod book. Each install sends, at most once an hour, a summary of the listings its price
-- checks saw: per (base, mod) how many and their median price. Kept as a weighted mean of log prices, so one
-- install can't swing a price (its weight per batch is capped) and nothing about the listing or player is stored.
CREATE TABLE IF NOT EXISTS mod_prices (
  league TEXT NOT NULL, base TEXT NOT NULL, sid TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,       -- listings behind it
  w REAL NOT NULL DEFAULT 0,          -- total weight
  slog REAL NOT NULL DEFAULT 0,       -- sum of weight * ln(median)
  batches INTEGER NOT NULL DEFAULT 0, -- how many summaries (roughly: how many players / hours)
  updated INTEGER NOT NULL,
  PRIMARY KEY (league, base, sid)
);
CREATE TABLE IF NOT EXISTS base_prices (
  league TEXT NOT NULL, base TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0, w REAL NOT NULL DEFAULT 0, slog REAL NOT NULL DEFAULT 0,
  batches INTEGER NOT NULL DEFAULT 0, updated INTEGER NOT NULL,
  PRIMARY KEY (league, base)
);
CREATE TABLE IF NOT EXISTS mod_votes (  -- a player's own Mod book rules (High / Normal / Ignore) count as their vote
  key TEXT NOT NULL, cid TEXT NOT NULL, value TEXT NOT NULL, updated INTEGER NOT NULL,
  PRIMARY KEY (key, cid)
);
CREATE TABLE IF NOT EXISTS contributors (
  cid TEXT PRIMARY KEY,               -- sha256 of the install's random id
  last INTEGER NOT NULL, batches INTEGER NOT NULL DEFAULT 0
);
-- 2.32.0: map ranks (Session tracker > Map library). A player's own ranks count as their vote.
CREATE TABLE IF NOT EXISTS map_votes (
  name TEXT NOT NULL, cid TEXT NOT NULL, rank TEXT NOT NULL, updated INTEGER NOT NULL,
  PRIMARY KEY (name, cid)
);

-- 2.48.0: bug reports from the app (POST /bugs) - only a per-address count per day, to stop floods
CREATE TABLE IF NOT EXISTS bug_limits (ip TEXT PRIMARY KEY, n INTEGER NOT NULL, day TEXT NOT NULL);

-- 2.77.0: campaign zones a player's guide pack didn't know (POST /mods/batch "zones"); GET /campaign/zones pools them
CREATE TABLE IF NOT EXISTS campaign_zones (
  act TEXT NOT NULL, zone TEXT NOT NULL, cid TEXT NOT NULL, after TEXT NOT NULL DEFAULT '', level INTEGER NOT NULL DEFAULT 0,
  updated INTEGER NOT NULL,
  PRIMARY KEY (act, zone, cid)
);

-- 2.121.1: mod lines an install's price checks couldn't match (POST /mods/batch "unmatched": wording with numbers as #,
-- and the base type - nothing else); GET /mods/unmatched pools those seen by 2 or more installs
CREATE TABLE IF NOT EXISTS unmatched_mods (
  text TEXT NOT NULL, cid TEXT NOT NULL, base TEXT NOT NULL DEFAULT '', updated INTEGER NOT NULL,
  PRIMARY KEY (text, cid)
);

-- 2.78.0: atlas screenshots for strats (POST /images, GET /images/<id>) - small JPEGs, a strat names one "b:<id>"
CREATE TABLE IF NOT EXISTS images (
  id INTEGER PRIMARY KEY AUTOINCREMENT, author_id TEXT NOT NULL, data BLOB NOT NULL, created INTEGER NOT NULL
);

-- 2.85.0: edits with history, Suggest an edit, reviewers. (New columns on users / posts are added by the Worker
-- itself on first use - ALTER TABLE ... ADD COLUMN, see migrate() in src/index.js - so old databases keep working.)
CREATE TABLE IF NOT EXISTS revisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL,
  author_id TEXT NOT NULL,            -- who wrote this version (the post's author, or whoever suggested it)
  data TEXT NOT NULL,                 -- the whole strat / one-liner at this version
  status TEXT NOT NULL,               -- live, old (was live), suggested, pending (waits for reviewers), declined, withdrawn
  note TEXT NOT NULL DEFAULT '',      -- what changed and why (from the one who wrote it)
  created INTEGER NOT NULL,
  decided INTEGER, decided_by TEXT, why TEXT
);
CREATE INDEX IF NOT EXISTS revisions_post ON revisions (post_id, status);
CREATE TABLE IF NOT EXISTS reviews (  -- a reviewer's vote on a pending / suggested version or on a reported post
  target TEXT NOT NULL,               -- "rev:<id>" or "post:<id>"
  user_id TEXT NOT NULL, vote TEXT NOT NULL, created INTEGER NOT NULL,
  PRIMARY KEY (target, user_id)
);
CREATE TABLE IF NOT EXISTS limits (   -- per-day counters (edits, suggestions, reports, admin-key tries ...)
  key TEXT PRIMARY KEY, n INTEGER NOT NULL, day TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS limits_day ON limits (day);   -- Free plan: the daily delete

-- 2.86.0: global leaderboards (the Worker also creates these itself on first use)
-- 3.0.6: up to 10 rows per account / board / key / league / class (its fastest runs): UNIQUE now ends with (secs, at).
-- A database made before 3.0.6 has the old UNIQUE (user_id, cat, key, league, cls): the Worker copies it into the new
-- table by itself on its first request (lbMulti() in src/index.js; rows and ids kept) - nothing to run by hand.
CREATE TABLE IF NOT EXISTS lb (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,
  cat TEXT NOT NULL,                  -- campaign, zone (2.124.0), map, boss, trial
  key TEXT NOT NULL,                  -- the act / map / fight
  league TEXT NOT NULL, cls TEXT NOT NULL DEFAULT '',
  secs REAL NOT NULL,                 -- one of the account's fastest times (self-reported, from the game's log)
  level INTEGER NOT NULL DEFAULT 0, deaths INTEGER NOT NULL DEFAULT 0,
  at INTEGER NOT NULL, sent INTEGER NOT NULL,
  reports INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0,
  UNIQUE (user_id, cat, key, league, cls, secs, at)
);
CREATE INDEX IF NOT EXISTS lb_board ON lb (cat, key, league, hidden, secs);
CREATE TABLE IF NOT EXISTS lb_reports (
  lb_id INTEGER NOT NULL, user_id TEXT NOT NULL, reason TEXT, created INTEGER NOT NULL,
  PRIMARY KEY (lb_id, user_id)
);

-- 2.132.0: gem prices pooled from players' own searches (runeshape / book gems) - the newest wins
CREATE TABLE IF NOT EXISTS gem_prices (
  league TEXT NOT NULL, kind TEXT NOT NULL, level INTEGER NOT NULL, name TEXT NOT NULL,
  div REAL NOT NULL, n INTEGER NOT NULL DEFAULT 1, updated INTEGER NOT NULL,
  PRIMARY KEY (league, kind, level, name)
);

-- 2.137.0: Error reports (opt-in, its own switch): one row per kind of error - where in the code, the error's type, the
-- trade site's short answer - counted; app_error_installs counts installs (hashed id), kept 30 days. GET /errors is for
-- board admins only.
CREATE TABLE IF NOT EXISTS app_errors (
  sig TEXT PRIMARY KEY, kind TEXT NOT NULL, place TEXT NOT NULL, etype TEXT NOT NULL DEFAULT '',
  frames TEXT NOT NULL DEFAULT '', msg TEXT NOT NULL DEFAULT '', first_v TEXT NOT NULL, last_v TEXT NOT NULL,
  os TEXT NOT NULL DEFAULT '', first INTEGER NOT NULL, last INTEGER NOT NULL, n INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS app_error_installs (sig TEXT NOT NULL, cid TEXT NOT NULL, last INTEGER NOT NULL, PRIMARY KEY (sig, cid));
-- UI overhaul: the anonymous usage count (sha256 of a random id per install, when it was last seen)
-- ok = 1: sent by an app at 3.1 or newer (only those are counted)
CREATE TABLE IF NOT EXISTS usage_pings (pid TEXT PRIMARY KEY, last INTEGER NOT NULL, ok INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS usage_pings_last ON usage_pings (ok, last);   -- Free plan: the counts and the daily delete
-- 3.3.0: how often the shared data is downloaded: a count per day, kind and app version, nothing about who
CREATE TABLE IF NOT EXISTS downloads (day TEXT NOT NULL, what TEXT NOT NULL, v TEXT NOT NULL DEFAULT '',
  n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, what, v));
-- 3.3.0: the Calendar's events. Posted by admins only; a draft is one the board suggested and no admin approved yet
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT NOT NULL,
  start INTEGER NOT NULL, end INTEGER NOT NULL DEFAULT 0, link TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'live', source TEXT NOT NULL DEFAULT '', by_id TEXT NOT NULL DEFAULT '',
  at INTEGER NOT NULL DEFAULT 0);
-- 3.3.0: pooled prices kept per install (a hashed install id), so the pool is the middle of many players and fades
-- with time. The older mod_prices, base_prices and gem_prices tables are read once into these, then left alone.
CREATE TABLE IF NOT EXISTS mod_shares (league TEXT NOT NULL, base TEXT NOT NULL, sid TEXT NOT NULL, cid TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0, w REAL NOT NULL DEFAULT 0, slog REAL NOT NULL DEFAULT 0, updated INTEGER NOT NULL,
  PRIMARY KEY (league, base, sid, cid));
CREATE TABLE IF NOT EXISTS base_shares (league TEXT NOT NULL, base TEXT NOT NULL, cid TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0, w REAL NOT NULL DEFAULT 0, slog REAL NOT NULL DEFAULT 0, updated INTEGER NOT NULL,
  PRIMARY KEY (league, base, cid));
CREATE TABLE IF NOT EXISTS gem_shares (league TEXT NOT NULL, kind TEXT NOT NULL, level INTEGER NOT NULL,
  name TEXT NOT NULL, cid TEXT NOT NULL, div REAL NOT NULL, updated INTEGER NOT NULL,
  PRIMARY KEY (league, kind, level, name, cid));
-- 3.3.0: data reports from Codex pages; admins review them, and hidden rows reach every app
CREATE TABLE IF NOT EXISTS data_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, page TEXT NOT NULL, ref TEXT NOT NULL,
  kind TEXT NOT NULL, item TEXT NOT NULL DEFAULT '', line TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
  version TEXT NOT NULL DEFAULT '', n INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'open',
  at INTEGER NOT NULL, done_at INTEGER NOT NULL DEFAULT 0, UNIQUE (page, ref, kind));
-- Free plan (2026-11-30): shared answers kept for up to an hour, one row each (index.js snapshot())
CREATE TABLE IF NOT EXISTS snapshots (k TEXT PRIMARY KEY, v TEXT NOT NULL, at INTEGER NOT NULL);
-- owner 2026-11-30: an install's own secret (sha256), so only that install can make the board forget it
CREATE TABLE IF NOT EXISTS install_keys (cid TEXT PRIMARY KEY, key TEXT NOT NULL, at INTEGER NOT NULL);
