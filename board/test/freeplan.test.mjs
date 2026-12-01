// Free plan (owner 2026-11-30): fewer D1 rows read and written, and the same answers for every app.
//      node board/test/freeplan.test.mjs
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { createHash } from "node:crypto";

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

const MIGRATIONS = new Function(cut("const MIGRATIONS = [", "async function migrate") + "; return MIGRATIONS;")();

// A D1 stand-in on a real SQLite that records every statement it runs.
function fresh() {
  const raw = new DatabaseSync(":memory:");
  raw.exec(schema);
  for (const m of MIGRATIONS) { try { raw.exec(m); } catch { /* the schema has it */ } }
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
console.log("free plan: ok");
