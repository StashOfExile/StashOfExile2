// n20261130zi, d63 owner 9 Dec: the admins' Review list of unmatched mods. A list only: nothing is matched or
// resolved, and the trade site's stat list is never downloaded. Install ids never leave the job: counts only.
//      node board/test/unmatched.test.mjs
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { unmatchedKey, unmatchedShown, groupUnmatched, unmatchedWeek, unmatchedByText, topBases, REVIEW_MIN, REVIEW_DAYS, REVIEW_MAX, WEEK_DAYS,
  BASES_MAX, PUBLIC_MIN, PUBLIC_MAX } from "../src/unmatched.js";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");

// ---- the same line from different items gives the same key
const same = [
  ["+# to maximum Life", "+12 to maximum Life", "+12(10-15) to maximum Life", "+12 (10-15) to maximum Life",
    "+#(#-#) to maximum Life", "+12 to maximum life", "  +12   to  maximum Life ", "+12 to maximum Life (implicit)",
    "+12 to maximum Life (crafted)", "+12 to maximum Life (desecrated)", "+12 to maximum Life (fractured)"],
  ["#% chance to Daze on Hit", "9(5-10)% chance to Daze on Hit", "9% chance to Daze on Hit", "9.5% chance to Daze on Hit",
    "9(5—10)% chance to Daze on Hit", "9(5–10)% chance to Daze on Hit"],
  ["Adds # to # Fire Damage", "Adds 3 to 5 Fire Damage", "Adds 3(2-4) to 5(4-6) Fire Damage", "Adds 3,000 to 5 Fire Damage"],
  ["-#% to Fire Resistance", "-10% to Fire Resistance", "-10(-15--5)% to Fire Resistance"],
];
for (const group of same) {
  const keys = new Set(group.map(unmatchedKey));
  assert.equal(keys.size, 1, `one key for ${JSON.stringify(group)}: ${JSON.stringify([...keys])}`);
}
assert.equal(unmatchedKey("+12(10-15) to maximum Life"), "+# to maximum life");

// ---- different lines stay apart
const apart = ["+# to maximum Life", "+# to maximum Mana", "#% increased maximum Life", "-#% to Fire Resistance",
  "+#% to Fire Resistance", "#% chance to Poison on Hit", "#% chance to Maim on Hit", "Dazes on Hit"];
assert.equal(new Set(apart.map(unmatchedKey)).size, apart.length, "different lines keep different keys");

// ---- text in brackets that is part of the wording stays
assert.equal(unmatchedKey("#% increased Quantity of Gold (Gold Piles)"), "#% increased quantity of gold (gold piles)");
assert.notEqual(unmatchedKey("+# to Level of all Spell Skills (Gold Piles)"), unmatchedKey("+# to Level of all Spell Skills"));

// ---- nothing that is not a mod
for (const bad of ["", "   ", "--------", "—", "{ Prefix Modifier }", "{ Unique Modifier — Life }", "# #", "123", null, undefined, 5])
  assert.equal(unmatchedKey(bad), "", `no key for ${JSON.stringify(bad)}`);

// ---- grouping: 3 or more installs, counted once each, whatever the variants
const T = 1795000000;
const rows = [
  { text: "+# to maximum Life", cid: "a", updated: T - 50 },
  { text: "+12(10-15) to maximum Life", cid: "a", updated: T - 40 },   // the same install twice counts once
  { text: "+12 to maximum Life", cid: "b", updated: T - 30 },
  { text: "+#(#-#) to maximum Life", cid: "c", updated: T - 10 },
  { text: "#% chance to Daze on Hit", cid: "a", updated: T - 20 },
  { text: "9% chance to Daze on Hit", cid: "b", updated: T - 20 },   // two installs: not on the list
  { text: "Adds # to # Fire Damage", cid: "a", updated: T - 5 },
  { text: "Adds 3 to 5 Fire Damage", cid: "b", updated: T - 5 },
  { text: "Adds 3(2-4) to 5(4-6) Fire Damage", cid: "c", updated: T - 6 },
  { text: "Adds # to # Fire Damage", cid: "d", updated: T - 7 },
  { text: "--------", cid: "a", updated: T }, { text: "--------", cid: "b", updated: T }, { text: "--------", cid: "c", updated: T },
];
const groups = groupUnmatched(rows);
assert.equal(REVIEW_MIN, 3);
assert.deepEqual(groups.map((g) => [g.text, g.installs]), [["Adds # to # Fire Damage", 4], ["+# to maximum Life", 3]],
  "most installs first; 2 installs and separators left out");
const life = groups[1];
assert.equal(life.variants, 4, "four wordings grouped");
assert.equal(life.last, T - 10);
assert.equal(life.first, T - 50);
for (const g of groups) {
  assert.deepEqual(Object.keys(g).sort(), ["bases", "first", "installs", "last", "text", "variants"], "counts only, no install ids");
  assert.ok(!JSON.stringify(g).includes('"cid"'));
}
// the shown wording is a # form when one was sent, so no single player's roll shows
assert.equal(groupUnmatched([
  { text: "+13 to maximum Life", cid: "x", updated: T }, { text: "+12 to maximum Life", cid: "y", updated: T },
  { text: "+11 to maximum Life", cid: "z", updated: T }])[0].text, "+# to maximum Life");
assert.equal(groupUnmatched(rows, 5).length, 0);
assert.equal(groupUnmatched([]).length, 0);
assert.ok(REVIEW_DAYS === 30 && REVIEW_MAX === 500);
const many = [];
// letters only: digits would become # and merge
for (let i = 0; i < 600; i++) for (const c of ["a", "b", "c"]) many.push({ text: `+# to Stat ${String.fromCharCode(97 + (i % 26), 97 + Math.floor(i / 26) % 26)}`, cid: c, updated: T });
assert.equal(groupUnmatched(many).length, REVIEW_MAX, "capped");

// ---- owner 13 Dec 2026: the bases each line shows up on, most installs first, counts only
{
  const b = groupUnmatched([
    { text: "+12 to Spirit", cid: "a", base: "Gold Ring", updated: T }, { text: "+13 to Spirit", cid: "b", base: "Gold Ring", updated: T },
    { text: "+11 to Spirit", cid: "c", base: "Ruby Ring", updated: T }, { text: "+10 to Spirit", cid: "d", base: "", updated: T },
    { text: "+9 to Spirit", cid: "e", base: null, updated: T }])[0];
  assert.deepEqual(b.bases, [{ base: "Gold Ring", installs: 2 }, { base: "Ruby Ring", installs: 1 }], "empty bases left out");
  const lots = new Map(Array.from({ length: 15 }, (_, i) => [`Base ${String.fromCharCode(97 + i)}`, new Set(Array.from({ length: i + 1 }, (_, j) => `c${j}`))]));
  const top = topBases(lots);
  assert.equal(top.length, BASES_MAX);
  assert.deepEqual(top[0], { base: "Base o", installs: 15 });
  assert.deepEqual(topBases(null), []);
}
// ---- the public list: every base a line was sent on, the most-seen one as base for older readers
{
  const list = unmatchedByText([
    { text: "+# to Spirit", base: "Gold Ring", n: 3, last: 10 }, { text: "+# to Spirit", base: "Ruby Ring", n: 1, last: 20 },
    { text: "+# to Spirit", base: "", n: 1, last: 5 }, { text: "Lone line", base: "Iron Ring", n: 1, last: 30 },
    { text: "Two lines", base: "Jade Amulet", n: 2, last: 1 }]);
  assert.deepEqual(list.map((g) => [g.text, g.n]), [["+# to Spirit", 5], ["Two lines", 2]], "2 installs or more, most first");
  assert.deepEqual(list[0], { text: "+# to Spirit", n: 5, base: "Gold Ring", last: 20,
    bases: [{ base: "Gold Ring", installs: 3 }, { base: "Ruby Ring", installs: 1 }] });
  assert.ok(PUBLIC_MIN === 2 && PUBLIC_MAX === 1000);
  assert.equal(unmatchedByText(null).length, 0);
  assert.ok(/GROUP BY text, base/.test(src) && /unmatchedByText\(rows\.results\)/.test(src), "the route groups by line and base");
}

// ---- the board: the hourly job builds the list once a day; admins only read it
const code = src.slice(src.indexOf("// ------------------------------------------------------------------ unmatched review"),
  src.indexOf("// unmatched review: end"));
assert.ok(code.length > 100, "the job's code is marked in index.js");
assert.ok(!/fetch\(/.test(code), "the job downloads nothing");
assert.ok(!/trade2|pathofexile\.com/.test(code), "nothing from the trade site");
assert.ok(!/UPDATE unmatched_mods|DELETE FROM unmatched_mods|INSERT INTO unmatched_mods/.test(code), "nothing resolved or changed");
assert.ok(/unmatchedReviewJob\(env\)/.test(src.slice(src.indexOf("async scheduled("))), "the hourly job runs it");
assert.ok(/path === "\/admin\/unmatched" && req\.method === "GET"\) return unmatchedReview\(env, me\)/.test(src),
  "the admin route is wired after sign-in");

const raw = new DatabaseSync(":memory:");
raw.exec("CREATE TABLE unmatched_mods (text TEXT NOT NULL, cid TEXT NOT NULL, base TEXT NOT NULL DEFAULT '', updated INTEGER NOT NULL, PRIMARY KEY (text, cid))");
raw.exec("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)");
let reads = 0;
const named = (sql) => sql.replace(/\?(\d)/g, "@p$1");
const params = (sql, args) => Object.fromEntries([...new Set(sql.match(/\?\d/g) ?? [])].map((q) => [`p${q[1]}`, args[Number(q[1]) - 1]]));
const wrap = (sql, args = []) => ({
  bind: (...a) => wrap(sql, a),
  run: async () => { const r = raw.prepare(named(sql)).run(params(sql, args)); return { meta: { changes: Number(r.changes) } }; },
  all: async () => { reads++; return { results: raw.prepare(named(sql)).all(params(sql, args)) }; },
  first: async () => { reads++; return raw.prepare(named(sql)).get(params(sql, args)) ?? null; },
});
const env = { DB: { prepare: (sql) => wrap(sql) } };
const metaGet = async (e, k) => (await e.DB.prepare("SELECT v FROM meta WHERE k = ?1").bind(k).first())?.v ?? null;
const metaSet = async (e, k, v) => e.DB.prepare("INSERT INTO meta (k, v) VALUES (?1, ?2) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, String(v)).run();
let NOW = Date.UTC(2026, 11, 9, 4, 10) / 1000;
// d66 A, owner 10 Dec: resolved lines are kept in their own table, made by the board's migrations
const mig = /`?"?(CREATE TABLE IF NOT EXISTS unmatched_resolved [^"`]+)["`]/.exec(src);
assert.ok(mig, "a migration makes the resolved table");
raw.exec(mig[1]);
const readBody = async (req) => req.body;
const J = new Function("json", "fail", "now", "metaGet", "metaSet", "groupUnmatched", "unmatchedKey", "unmatchedShown", "unmatchedWeek",
  "readBody", "REVIEW_MIN", "REVIEW_DAYS",
  code + "; return { unmatchedReviewJob, unmatchedReview, unmatchedResolve };")(
  (o, status = 200) => ({ status, body: o }), (status, error) => ({ status, body: { error } }), () => NOW,
  metaGet, metaSet, groupUnmatched, unmatchedKey, unmatchedShown, unmatchedWeek, readBody, REVIEW_MIN, REVIEW_DAYS);

const put = raw.prepare("INSERT INTO unmatched_mods (text, cid, base, updated) VALUES (?, ?, ?, ?)");
for (const [t, c, d] of [["+# to maximum Life", "a", 1], ["+12 to maximum Life", "b", 2], ["+#(#-#) to maximum Life", "c", 3],
  ["#% chance to Daze on Hit", "a", 1], ["#% chance to Daze on Hit", "b", 1], ["Old line", "a", 40], ["Old line", "b", 40],
  ["Old line", "c", 40]])
  put.run(t, c, "Ring", NOW - d * 86400);

const admin = { id: "x", admin: true }, user = { id: "u", admin: false };
assert.equal((await J.unmatchedReview(env, user)).status, 403, "players can't read it");
assert.equal((await J.unmatchedReview(env, null)).status, 403);
let got = await J.unmatchedReview(env, admin);
assert.equal(got.status, 200);
assert.deepEqual({ ...got.body, week: undefined }, { at: 0, days: REVIEW_DAYS, min: REVIEW_MIN, groups: [], week: undefined },
  "empty before the first run");
assert.equal(got.body.week.line, "This week: 0 unmatched mods, 0 resolved, 0 to review");

assert.equal(await J.unmatchedReviewJob(env), false, "before 05:00 UTC it waits");
NOW = Date.UTC(2026, 11, 9, 5, 10) / 1000;
assert.equal(await J.unmatchedReviewJob(env), true, "the first run after 05:00 UTC builds it");
assert.equal(await J.unmatchedReviewJob(env), false, "once a day");
got = (await J.unmatchedReview(env, admin)).body;
assert.equal(got.at, NOW);
assert.deepEqual(got.groups.map((g) => [g.text, g.installs, g.variants]), [["+# to maximum Life", 3, 3]],
  "3 installs in 30 days; 2 installs and older rows left out");
assert.ok(!JSON.stringify(got).includes('"a"') && !JSON.stringify(got).includes("cid"), "no install ids");
assert.deepEqual(got.groups[0].bases, [{ base: "Ring", installs: 3 }], "owner 13 Dec: the bases a line was sent on, with counts");
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM unmatched_mods").get().n, 8, "the reported lines are left as they are");
NOW += 86400;
put.run("#% chance to Daze on Hit", "c", "", NOW);
reads = 0;
assert.equal(await J.unmatchedReviewJob(env), true, "the next day builds it again");
assert.ok(reads <= 3, `a few reads a day: ${reads}`);
got = (await J.unmatchedReview(env, admin)).body;
assert.deepEqual(got.groups.map((g) => [g.text, g.installs]), [["#% chance to Daze on Hit", 3], ["+# to maximum Life", 3]]);

// ---- d66 A, owner 10 Dec: an admin marks a line resolved and it leaves the list; the weekly count
assert.ok(/path === "\/admin\/unmatched\/resolve" && req\.method === "POST"\) return unmatchedResolve\(req, env, me\)/.test(src),
  "the resolve route is wired after sign-in");
const ask = (body) => ({ body });
assert.equal((await J.unmatchedResolve(ask({ text: "+# to maximum Life" }), env, user)).status, 403, "players can't resolve");
assert.equal((await J.unmatchedResolve(ask({ text: "+# to maximum Life" }), env, null)).status, 403);
for (const bad of [{}, { text: "" }, { text: "--------" }, { text: 5 }, { text: "x".repeat(400) }])
  assert.equal((await J.unmatchedResolve(ask(bad), env, admin)).status, 400, `no line: ${JSON.stringify(bad).slice(0, 40)}`);
got = await J.unmatchedResolve(ask({ text: "+13 to maximum Life" }), env, admin);
assert.equal(got.status, 200);
assert.deepEqual(got.body, { ok: true, text: "+# to maximum Life", resolved: true }, "any roll of the line resolves it");
got = (await J.unmatchedReview(env, admin)).body;
assert.deepEqual(got.groups.map((g) => g.text), ["#% chance to Daze on Hit"], "a resolved line leaves the list");
assert.equal(got.week.line, "This week: 2 unmatched mods, 1 resolved, 1 to review");
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM unmatched_mods").get().n, 9, "the reported lines are still left as they are");
const at1 = raw.prepare("SELECT at FROM unmatched_resolved").get().at;
NOW += 60;
await J.unmatchedResolve(ask({ text: "+# to maximum Life" }), env, admin);
assert.equal(raw.prepare("SELECT at FROM unmatched_resolved").get().at, at1, "resolving twice keeps the first time");
// the next day's list leaves it out too
NOW += 86400;
await J.unmatchedReviewJob(env);
assert.deepEqual((await J.unmatchedReview(env, admin)).body.groups.map((g) => g.text), ["#% chance to Daze on Hit"]);
// undo puts it back
got = await J.unmatchedResolve(ask({ text: "+# to maximum Life", undo: true }), env, admin);
assert.deepEqual(got.body, { ok: true, text: "+# to maximum Life", resolved: false });
assert.equal((await J.unmatchedReview(env, admin)).body.groups.length, 2, "undo puts it back on the list");
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM unmatched_resolved").get().n, 0);
assert.ok(!/cid|user_id|me\.id/.test(mig[1]), "the resolved table keeps no install or admin id");

// unmatchedWeek on its own: reported this week, resolved this week, still to review
const W = 1795000000, DAY = 86400;
const gs = [{ text: "A line", last: W - DAY }, { text: "B line", last: W - 8 * DAY }, { text: "C line", last: W - 2 * DAY },
  { text: "D line", last: W - 3 * DAY }];
assert.equal(WEEK_DAYS, 7);
let wk = unmatchedWeek(gs, new Map(), W);
assert.deepEqual([wk.unmatched, wk.resolved, wk.review], [3, 0, 4], "3 reported in 7 days, 4 on the list");
assert.equal(wk.since, W - 7 * DAY);
// C resolved this week counts as resolved; D resolved 10 days ago stays out of this week's unmatched count
wk = unmatchedWeek(gs, new Map([["c line", W - DAY], ["d line", W - 10 * DAY], ["gone line", W - 2 * DAY]]), W);
assert.deepEqual([wk.unmatched, wk.resolved, wk.review], [2, 2, 2]);
assert.equal(wk.line, "This week: 2 unmatched mods, 2 resolved, 2 to review");
assert.deepEqual(unmatchedWeek(null, null, W).line, "This week: 0 unmatched mods, 0 resolved, 0 to review");

console.log("unmatched review: ok");
