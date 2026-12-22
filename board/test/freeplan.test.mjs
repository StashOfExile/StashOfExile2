// Free plan (owner 2026-11-30): fewer D1 rows read and written, and the same answers for every app.
//      node board/test/freeplan.test.mjs
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { createHash } from "node:crypto";
import { CODES_TABLE } from "../src/discordpost.js";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const schema = readFileSync(join(here, "../schema.sql"), "utf8");
const cut = (from, to) => {
  const a = src.indexOf(from), b = src.indexOf(to, a + 1);
  assert.ok(a >= 0 && b > a, `index.js has "${from}" ... "${to}"`);
  return src.slice(a, b);
};
const sha256 = async (x) => createHash("sha256").update(String(x)).digest("hex");
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "cache-control": "no-store" } });

const MIGRATIONS = new Function("CODES_TABLE", cut("const MIGRATIONS = [", "async function migrate") + "; return MIGRATIONS;")(CODES_TABLE);

// A D1 stand-in on a real SQLite that records every statement it runs.
function fresh(made = true) {
  const raw = new DatabaseSync(":memory:");
  raw.exec(schema);
  if (made) for (const m of MIGRATIONS) { try { raw.exec(m); } catch { /* the schema has it */ } }
  const log = [];
  const named = (sql) => sql.replace(/\?(\d+)/g, ":p$1");
  const args = (sql, a) => (/\?\d/.test(sql)
    ? [Object.fromEntries(a.map((v, i) => [`:p${i + 1}`, v]).filter(([k]) => sql.includes("?" + k.slice(2))))] : a);
  const wrap = (sql, a = []) => ({
    bind: (...b) => wrap(sql, b),
    run: async () => { log.push(sql); const r = raw.prepare(named(sql)).run(...args(sql, a)); return { meta: { changes: Number(r.changes) } }; },
    first: async () => { log.push(sql); return raw.prepare(named(sql)).get(...args(sql, a)) ?? null; },
    all: async () => { log.push(sql); return { results: raw.prepare(named(sql)).all(...args(sql, a)) }; },
  });
  const env = { DB: { prepare: (sql) => wrap(sql), batch: async (ss) => { for (const s of ss) await s.run(); } } };
  return { raw, env, log };
}
const count = (raw, sql, ...a) => raw.prepare(sql).get(...a).n;

// ---------------------------------------------------------------- 1: no delete per call; the daily one covers it
{
  const { raw, env, log } = fresh();
  let DAY = "2026-12-01";
  const allowance = new Function("sha256", "today", cut("async function allowance", "const limitFor") + "; return allowance;")(
    sha256, () => DAY);
  // yesterday: this player used the whole allowance, and housekeeping has not run yet
  raw.prepare("INSERT INTO limits (key, n, day) VALUES (?, 3, ?)").run(await sha256("vote|u1|2026-11-30"), "2026-11-30");
  assert.equal(await allowance(env, "vote", "u1", 3), true, "yesterday's full row does not count today");
  assert.equal(await allowance(env, "vote", "u1", 3), true);
  assert.equal(await allowance(env, "vote", "u1", 3), true);
  assert.equal(await allowance(env, "vote", "u1", 3), false, "today's limit holds with yesterday's row present");
  assert.equal(await allowance(env, "vote", "u2", 3), true, "another player has their own count");
  assert.equal(await allowance(env, "vote", "u1", 3, false), false, "asking without counting: the same answer");
  assert.equal(count(raw, "SELECT n FROM limits WHERE day = '2026-12-01' AND key = ?", await sha256("vote|u1|2026-12-01")), 3);
  DAY = "2026-12-02";
  assert.equal(await allowance(env, "vote", "u1", 3), true, "the next day starts at zero");
  assert.ok(!log.some((q) => /^\s*DELETE/i.test(q)), "an allowance check deletes nothing");
  assert.ok(!/DELETE/i.test(cut("async function usagePing", "async function usageCountNow")), "a usage ping deletes nothing");

  // the daily clean-up removes what the calls used to
  let T = Date.parse("2026-12-02T00:30:00Z") / 1000;
  const meta = {
    metaGet: async (e, k) => (await e.DB.prepare("SELECT v FROM meta WHERE k = ?").bind(k).first())?.v ?? null,
    metaSet: async (e, k, v) => e.DB.prepare("INSERT INTO meta (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, String(v)).run(),
  };
  const housekeeping = new Function("today", "now", "metaGet", "metaSet", "DOWNLOAD_DAYS", "SHARE_FADE", "GEM_DAYS", "REPORT_KEEP",
    cut("let sweptDay", "// Free plan (owner 2026-11-30): answers every app") + "; return housekeeping;")(
    () => DAY, () => T, meta.metaGet, meta.metaSet, 90, 30 * 86400, 14, 30 * 86400);
  const ping = raw.prepare("INSERT INTO usage_pings (pid, last, ok) VALUES (?, ?, ?)");
  ping.run("old-counted", T - 31 * 86400, 1); ping.run("old-uncounted", T - 31 * 86400, 0);
  ping.run("new-counted", T - 86400, 1); ping.run("new-uncounted", T - 86400, 0);
  log.length = 0;
  await housekeeping(env);
  assert.equal(count(raw, "SELECT COUNT(*) AS n FROM limits WHERE day <> '2026-12-02'"), 0, "older limit rows: gone");
  assert.equal(count(raw, "SELECT COUNT(*) AS n FROM limits WHERE day = '2026-12-02'"), 1, "today's limit rows: kept");
  assert.deepEqual(raw.prepare("SELECT pid FROM usage_pings ORDER BY pid").all().map((r) => r.pid), ["new-counted", "new-uncounted"],
    "pings older than 30 days go, counted or not");
  const before = log.length;
  await housekeeping(env);
  assert.equal(log.length, before, "the same day again: no database work in this isolate");

  // both indexes exist on a new database and on an existing one, and the daily deletes use them
  for (const [name, on] of [["limits_day", "limits (day)"], ["usage_pings_last", "usage_pings (ok, last)"]]) {
    const sql = `CREATE INDEX IF NOT EXISTS ${name} ON ${on}`;
    assert.ok(schema.includes(sql), `schema.sql: ${name}`);
    assert.ok(cut("const MIGRATIONS = [", "async function migrate").includes(`"${sql}"`), `migrations: ${name}`);
    raw.exec(sql); raw.exec(sql);                                   // safe to run again
  }
  for (const [name, del] of [["limits_day", /"(DELETE FROM limits WHERE [^"]+)"/], ["usage_pings_last", /"(DELETE FROM usage_pings WHERE [^"]+last < \?)"/]]) {
    const sql = del.exec(cut("async function housekeeping", "async function snapshot"))[1];
    const plan = raw.prepare("EXPLAIN QUERY PLAN " + sql).all(0).map((r) => r.detail).join(" | ");
    assert.match(plan, new RegExp(`SEARCH .* USING (COVERING )?INDEX ${name}`), `${sql}: ${plan}`);
  }
}

// ---------------------------------------------------------------- 2: nothing per request; a cold start reads one row
{
  const metaGet = async (e, k) => (await e.DB.prepare("SELECT v FROM meta WHERE k = ?").bind(k).first())?.v ?? null;
  const metaSet = async (e, k, v) => e.DB.prepare("INSERT INTO meta (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, String(v)).run();
  const isolate = () => new Function("sha256", "metaGet", "metaSet", "now", "SHARE_CAP", "CODES_TABLE",
    cut("let migrated = false", "const today = () =>") + "; return migrate;")(sha256, metaGet, metaSet, () => 1000, 50, CODES_TABLE);
  for (const [label, db] of [["a database made from schema.sql", fresh()], ["one made from schema.sql alone", fresh(false)]]) {
    const { raw, env, log } = db;
    const first = isolate();
    await first(env);
    assert.ok(log.length > MIGRATIONS.length, `${label}: the first start runs the list`);
    assert.equal(count(raw, "SELECT COUNT(*) AS n FROM meta WHERE k = 'schema_sig'"), 1, `${label}: stamped`);
    for (const t of ["limits", "usage_pings", "snapshots", "install_keys", "lb"]) raw.prepare(`SELECT COUNT(*) AS n FROM ${t}`).get();
    log.length = 0;
    await first(env); await first(env);
    assert.equal(log.length, 0, `${label}: later requests in the same isolate do no database work`);
    const cold = isolate();
    await cold(env);
    assert.deepEqual(log, ["SELECT v FROM meta WHERE k = ?"], `${label}: a cold start reads one meta row`);
    raw.prepare("UPDATE meta SET v = 'an older list' WHERE k = 'schema_sig'").run();
    log.length = 0;
    await isolate()(env);
    assert.ok(log.length > MIGRATIONS.length, `${label}: a changed list runs again`);
    assert.notEqual(raw.prepare("SELECT v FROM meta WHERE k = 'schema_sig'").get().v, "an older list");
  }
  {                                             // a statement that fails for another reason: not stamped, tried again
    const { raw, env } = fresh();
    let down = true;
    const prepare = env.DB.prepare;
    env.DB.prepare = (sql) => {
      if (down && sql.startsWith("CREATE TABLE IF NOT EXISTS snapshots")) return { run: async () => { throw new Error("D1_ERROR: Network connection lost."); } };
      return prepare(sql);
    };
    await isolate()(env);
    assert.equal(count(raw, "SELECT COUNT(*) AS n FROM meta WHERE k = 'schema_sig'"), 0, "a failed statement leaves no stamp");
    down = false;
    await isolate()(env);
    assert.equal(count(raw, "SELECT COUNT(*) AS n FROM meta WHERE k = 'schema_sig'"), 1, "the next cold start finishes it");
  }

  // before routing: no meta read and no Steam check; the hourly job does those
  const route = cut("async fetch(req, env, ctx)", "async scheduled(");
  assert.ok(!/metaGet|metaSet|steamCheck|patchCheck|saleCheck/.test(route), "the request path asks meta and Steam nothing itself");
  assert.ok(!/housekeeping\(/.test(route), "n20261130h: the daily sweep is the hourly job's, not a request's");
  assert.equal((route.match(/await migrate\(env\)/g) || []).length, 1, "migrate: once, its one meta row on a cold start");
  const hourly = src.slice(src.indexOf("async scheduled("));
  for (const f of ["migrate", "housekeeping", "steamCheck", "saleCheck"]) assert.ok(hourly.includes(`${f}(env)`), `hourly: ${f}`);

  // the download count: the day's rows are read once per version in an isolate; every download is still counted
  const { raw, env, log } = fresh();
  let DAY = "2026-12-01";
  const { countDownload } = new Function("json", "fail", "today",
    cut("const DOWNLOADS", "function countedVersion") + "; return { countDownload };")(json, null, () => DAY);
  const get = (ua) => ({ method: "GET", headers: { get: (k) => (k === "User-Agent" ? ua : null) } });
  const reads = () => log.filter((q) => /^\s*SELECT/.test(q)).length, writes = () => log.filter((q) => /^\s*INSERT/.test(q)).length;
  for (let i = 0; i < 5; i++) await countDownload(get("StashOfExile2/3.4.0"), env, "/gems");
  assert.deepEqual([reads(), writes()], [1, 5], "five downloads: one read, five counted");
  await countDownload(get("StashOfExile2/3.3.3"), env, "/gems");
  await countDownload(get("StashOfExile2/3.4.0"), env, "/events");
  assert.equal(reads(), 3, "another version or kind is checked once too");
  assert.equal(count(raw, "SELECT n FROM downloads WHERE day = ? AND what = 'gem prices' AND v = '3.4.0'", DAY), 5);
  DAY = "2026-12-02";
  await countDownload(get("StashOfExile2/3.4.0"), env, "/gems");
  assert.equal(reads(), 4, "a new day checks again");
  assert.equal(count(raw, "SELECT n FROM downloads WHERE day = ? AND v = '3.4.0'", DAY), 1);
  // the cap on versions per day still holds when most rows are already known to the isolate
  for (let i = 0; i < 60; i++) await countDownload(get(`StashOfExile2/9.${i}.0`), env, "/gems");
  for (let i = 0; i < 60; i++) await countDownload(get(`StashOfExile2/9.${i}.0`), env, "/gems");
  assert.equal(count(raw, "SELECT COUNT(*) AS n FROM downloads WHERE day = ? AND what = 'gem prices' AND v <> 'other'", DAY), 40);
  assert.equal(count(raw, "SELECT SUM(n) AS n FROM downloads WHERE day = ? AND what = 'gem prices'", DAY), 121, "none lost");
}

// ---------------------------------------------------------------- 3: shared answers kept for 10 minutes
{
  // Cloudflare's cache, stood in for: an answer is kept for its max-age and found by its address alone
  let T = 0, kept = new Map();
  globalThis.caches = { default: {
    match: async (k) => { const e = kept.get(k.url); return e && T < e.until ? e.res.clone() : undefined; },
    put: async (k, res) => {
      const age = /max-age=(\d+)/.exec(res.headers.get("Cache-Control") || "");
      assert.ok(age && res.status === 200, "only a good answer with a lifetime is kept");
      kept.set(k.url, { res, until: T + Number(age[1]) });
    },
    delete: async (k) => kept.delete(k.url),
  } };
  const { cached, uncache, CACHE_SECS } = new Function(cut("async function uncache", "const randomHex") + "; return { cached, uncache, CACHE_SECS };")();
  assert.equal(CACHE_SECS, 600);
  let made = 0, status = 200;
  const make = async () => { made += 1; return json(status === 200 ? { n: made } : { error: "server error" }, status); };
  const ask = async (key = "/mods/ratings") => { const r = await cached(key, CACHE_SECS, make); return [r.status, await r.text(), r.headers.get("cache-control")]; };

  const first = await ask();
  assert.deepEqual(first, [200, '{"n":1}', "no-store"]);
  T = 599;
  assert.deepEqual(await ask(), first, "within 10 minutes: the same body, status and headers");
  assert.equal(made, 1, "worked out once");
  T = 601;
  assert.deepEqual(await ask(), [200, '{"n":2}', "no-store"], "after 10 minutes: worked out again");
  assert.deepEqual(await ask("/mods/stats?league=A"), [200, '{"n":3}', "no-store"]);
  assert.deepEqual(await ask("/mods/stats?league=B"), [200, '{"n":4}', "no-store"], "another league has its own answer");
  assert.deepEqual(await ask("/mods/stats?league=A"), [200, '{"n":3}', "no-store"]);
  status = 500;
  assert.equal((await ask("/gems?league=A"))[0], 500);
  status = 200;
  assert.deepEqual((await ask("/gems?league=A")).slice(0, 2), [200, '{"n":6}'], "an error is not kept");
  await uncache("/mods/ratings");
  assert.equal((await ask())[1], '{"n":7}', "an admin's change drops the kept answer here");
  delete globalThis.caches;
  assert.equal((await cached("/x", CACHE_SECS, make)).status, 200, "no cache (tests, local): answered straight");

  // the seven routes: 10 minutes, answered before the board looks at who is asking, from nothing about the caller
  const route = cut("async fetch(req, env, ctx)", "async scheduled(");
  const anon = route.slice(0, route.indexOf("const me = await who(req, env)"));
  const line = (path) => {
    const at = anon.indexOf(`if (path === "${path}"`);
    assert.ok(at >= 0, `${path} is answered before who()`);
    return anon.slice(at, anon.indexOf("\n      if (path", at + 1));
  };
  assert.match(line("/gems"), /gems: \[\] \}\)/, "/gems: answers empty (3.4.1: no pooled prices)");
  for (const path of ["/mods/stats", "/mods/ratings", "/maps/ratings", "/events", "/official", "/patchnotes"]) {
    const l = line(path);
    assert.match(l, /return (tradeStamp\(await )?cached\([^,]+, CACHE_SECS, \(\) =>/, `${path}: kept 10 minutes`);   // /events also carries the trade word
    const maker = l.slice(l.indexOf("CACHE_SECS"));
    assert.ok(!/\b(req|me|headers)\b/.test(maker), `${path}: the answer is made from nothing about the caller`);
  }
  assert.match(line("/usage/count"), /return usageCount\(env\)/);
  assert.match(cut("async function usageCount(", "async function usageCountNow"), /cached\("\/usage\/count", CACHE_SECS,/);
  for (const f of ["modStats(url, env)", "modRatings(env)", "mapRatings(env)", "eventList(env)", "official(env)", "usageCountNow(env)"])
    assert.ok(src.includes(`async function ${f}`), `${f} takes no request`);
  // the league is the only part of the address it reads, and it is in the key
  for (const f of ["async function modStats"]) {
    const body = src.slice(src.indexOf(f), src.indexOf("\n}\n", src.indexOf(f)));
    assert.deepEqual([...body.matchAll(/searchParams\.get\("(\w+)"\)/g)].map((m) => m[1]), ["league"], f);
  }
  // admin and signed-in views are never kept
  const signedIn = route.slice(route.indexOf("const me = await who(req, env)"));
  assert.ok(!/cached\(/.test(signedIn), "nothing after who() is kept");
  for (const f of ["eventDrafts", "patchList", "downloadList", "reportList", "errorList"])
    assert.ok(!/cached\(|snapshot\(/.test(src.slice(src.indexOf(`async function ${f}(`), src.indexOf("\n}\n", src.indexOf(`async function ${f}(`)))), f);
}
// n20261130za: /patchnotes for every app is one snapshot row behind Cloudflare's cache; never an admin's view, and
// new notes from the hourly job drop both
{
  assert.match(src, /cached\("\/patchnotes", CACHE_SECS, \(\) => snapshot\(env, "\/patchnotes", PATCH_SNAP_SECS, \(\) => patchList\(env, null\)\)\)/);
  const steam = cut("async function steamCheck", "async function eventCheckNow");
  assert.match(steam, /if \(m\.added\) \{[^}]*await patchUnsnap\(env\);/, "new notes drop the kept answer");
  const { raw, env, log } = fresh();
  raw.prepare("INSERT INTO snapshots (k, v, at) VALUES ('/patchnotes', '{}', 1), ('/official', '{}', 1)").run();
  const dropped = [];
  const { patchUnsnap } = new Function("uncache", cut("const PATCH_SNAP_SECS", "async function steamCheck") +
    "; return { patchUnsnap };")(async (k) => dropped.push(k));
  await patchUnsnap(env);
  assert.deepEqual(raw.prepare("SELECT k FROM snapshots ORDER BY k").all().map((r) => r.k), ["/official"]);
  assert.deepEqual(dropped, ["/patchnotes"]);
  assert.ok(log.length === 1, "one statement");
}
console.log("free plan: ok");
