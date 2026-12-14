// Usage Statistics, owner 14 Dec 2026: a week's counts of pages and tools, no ID. Only names the app knows, each
// count capped, one report per address per week, addresses kept 8 days.
//      node board/test/usagestats.test.mjs
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { isoWeek, weeksOpen, cleanReport, addReport, totals, sweep, CAP, MAX_ROWS, IP_DAYS } from "../src/usagestats.js";

const here = dirname(fileURLToPath(import.meta.url));
const known = JSON.parse(readFileSync(join(here, "../src/usage_names.json"), "utf8"));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const day = (s) => Date.parse(s + "T12:00:00Z") / 1000;

// ---- ISO weeks
for (const [d, w] of [["2026-12-14", "2026-W51"], ["2026-12-20", "2026-W51"], ["2026-12-21", "2026-W52"],
  ["2027-01-01", "2026-W53"], ["2026-01-01", "2026-W01"], ["2024-12-30", "2025-W01"], ["2021-01-03", "2020-W53"]]) {
  assert.equal(isoWeek(day(d)), w, d);
}
const T = day("2026-12-14");
assert.deepEqual(weeksOpen(T), ["2026-W51", "2026-W50", "2026-W49"]);

// ---- what a report may hold
assert.ok(known.pages.includes("Price Checks") && known.tools.includes("Read Key"), "names made from the app");
const good = { week: "2026-W50", v: "3.5.0", pages: { "Price Checks": 14, "Made Up Page": 3 }, tools: { "Read Key": 9999, "Notes": 0 } };
assert.deepEqual(cleanReport(good, known, T), { week: "2026-W50", v: "3.5.0",
  rows: [{ kind: "pages", name: "Price Checks", n: 14 }, { kind: "tools", name: "Read Key", n: CAP }] });
for (const bad of [null, "x", { ...good, week: "2026-W40" }, { ...good, week: "2026-W52" }, { ...good, v: "" },
  { ...good, v: "<script>" }, { week: "2026-W50", v: "3.5.0", pages: { "Made Up Page": 3 } },
  { week: "2026-W50", v: "3.5.0", pages: ["Price Checks"] }]) {
  assert.equal(cleanReport(bad, known, T), null, JSON.stringify(bad));
}
const many = { week: "2026-W51", v: "3", pages: Object.fromEntries(known.pages.map((p) => [p, 1])),
  tools: Object.fromEntries(known.tools.map((p) => [p, 1])) };
assert.ok(cleanReport(many, known, T).rows.length <= MAX_ROWS);
assert.ok(!/"id"|cid|install_id/.test(JSON.stringify(cleanReport(good, known, T))), "no ID is read");

// ---- the database
const raw = new DatabaseSync(":memory:");
for (const m of src.matchAll(/`(CREATE TABLE IF NOT EXISTS usage_(?:totals|week_ips)[^`]*)`|"(CREATE TABLE IF NOT EXISTS usage_week_ips[^"]*)"/g)) {
  raw.exec(m[1] || m[2]);
}
const stmt = (sql, args = []) => ({
  bind: (...a) => stmt(sql, a),
  run: async () => { const r = raw.prepare(sql).run(...args); return { meta: { changes: Number(r.changes) } }; },
  all: async () => ({ results: raw.prepare(sql).all(...args) }),
  _go: () => raw.prepare(sql).run(...args),
});
const env = { DB: { prepare: (sql) => stmt(sql), batch: async (list) => list.forEach((x) => x._go()) } };

assert.deepEqual(await addReport(env, good, "ip-a|W50", T, known), { ok: true, counted: true });
assert.deepEqual(await addReport(env, good, "ip-a|W50", T, known), { ok: true, counted: false }, "one per address per week");
assert.deepEqual(await addReport(env, { ...good, pages: { "Price Checks": 2, "Calendar": 1 } }, "ip-b|W50", T, known),
  { ok: true, counted: true });
assert.deepEqual(await addReport(env, { week: "2026-W50", v: "3" }, "ip-c|W50", T, known), { ok: false, error: "bad report" });
const got = await totals(env, T);
assert.equal(got.weeks.length, 1);
const w = got.weeks[0];
assert.equal(w.week, "2026-W50");
assert.equal(w.reports, 2);
assert.deepEqual(w.pages, [{ name: "Calendar", total: 1, installs: 1 }, { name: "Price Checks", total: 16, installs: 2 }],
  "least used first");
assert.deepEqual(w.tools, [{ name: "Read Key", total: 2 * CAP, installs: 2 }]);
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM usage_week_ips").get().n, 2);
await sweep(env, T + (IP_DAYS + 1) * 86400).run();
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM usage_week_ips").get().n, 0, "addresses go after 8 days");
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM usage_totals").get().n, 4, "the totals stay");

// ---- the routes
assert.ok(/path === "\/usage\/week" && req\.method === "POST"\) return usageWeek/.test(src));
assert.ok(/path === "\/admin\/usage" && req\.method === "GET"\) return usageAdmin/.test(src));
assert.ok(/async function usageAdmin\(env, me\) \{\s*if \(!me\?\.admin\) return fail\(403/.test(src), "admins only");
assert.ok(src.includes(`"DELETE FROM usage_week_ips WHERE at < ?").bind(now() - ${IP_DAYS} * 86400)`), "the daily sweep runs, IP_DAYS");
console.log("usage statistics: ok");
