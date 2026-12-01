// d11 (owner 2026-11-30): Leave, every row kind, three ways - without an account, with an account, and with
// "Also delete everything I posted". Prints the before/after table and fails if a row differs from the Leave lines.
//      node board/test/leave_all.test.mjs [--table]
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { createHash } from "node:crypto";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const leaveCode = src.slice(src.indexOf("const LEAVES_PER_DAY"), src.indexOf("async function modBatch"));
const meCode = src.slice(src.indexOf("async function postImages"), src.indexOf("async function vote("));
const migrations = [...src.matchAll(/"(ALTER TABLE [^"]+)"/g)].map((m) => m[1]);
const sha = (x) => createHash("sha256").update(String(x)).digest("hex");
const sha256 = async (x) => sha(x);
const json = (o, status = 200) => ({ status, body: o });
const fail = (status, error) => ({ status, body: { error } });

function fresh() {
  const raw = new DatabaseSync(":memory:");
  raw.exec(readFileSync(join(here, "../schema.sql"), "utf8"));
  for (const m of migrations) { try { raw.exec(m); } catch { /* (a column the schema already has) */ } }
  const wrap = (sql, args = []) => ({
    bind: (...a) => wrap(sql, a),
    run: async () => raw.prepare(sql).run(...args),
    first: async () => raw.prepare(sql).get(...args) ?? null,
    all: async () => ({ results: raw.prepare(sql).all(...args) }),
  });
  const env = { DB: { prepare: (sql) => wrap(sql), batch: async (ss) => { for (const s of ss) await s.run(); } } };
  return { raw, env };
}

const A = "a".repeat(32), KEY = "b".repeat(64), UID = "d".repeat(32), B = "e".repeat(32);
const cA = sha(A), cB = sha(B), pA = sha(UID);

function seed(raw) {
  const q = (s) => raw.exec(s);
  q(`INSERT INTO install_keys (cid, key, at) VALUES ('${cA}', '${sha(KEY)}', 1)`);
  for (const c of [cA, cB]) {
    q(`INSERT INTO mod_shares VALUES ('L', 'Ring', 's1', '${c}', 1, 1, 0, 1)`);
    q(`INSERT INTO base_shares VALUES ('L', 'Ring', '${c}', 1, 1, 0, 1)`);
    q(`INSERT INTO gem_shares VALUES ('L', 'skill', 20, 'Gem', '${c}', 1.5, 1)`);
    q(`INSERT INTO campaign_zones VALUES ('Act 1', 'Zone', '${c}', '', 3, 1)`);
    q(`INSERT INTO unmatched_mods VALUES ('+# to Foo', '${c}', 'Ring', 1)`);
    q(`INSERT INTO mod_votes VALUES ('m1', '${c}', 'high', 1)`);
    q(`INSERT INTO map_votes VALUES ('Map', '${c}', 'S', 1)`);
    q(`INSERT INTO contributors (cid, last, batches) VALUES ('${c}', 1, 1)`);
  }
  q(`INSERT INTO usage_pings (pid, last) VALUES ('${pA}', 1), ('${sha("f".repeat(32))}', 1)`);
  q(`INSERT INTO app_errors (sig, kind, place, first_v, last_v, first, last, n) VALUES ('only', 'error', 'x', '3', '3', 1, 1, 1),
     ('both', 'error', 'y', '3', '3', 1, 1, 2)`);
  q(`INSERT INTO app_error_installs (sig, cid, last) VALUES ('only', '${cA}', 1), ('both', '${cA}', 1), ('both', '${cB}', 1)`);
  // community accounts: U is this install's, V someone else's
  q(`INSERT INTO users (id, name, created) VALUES ('uU', 'Player One', 1), ('uV', 'Player Two', 1)`);
  q(`INSERT INTO sessions (hash, user_id, created, expires) VALUES ('h', 'uU', 1, 9e9)`);
  q(`INSERT INTO posts (id, kind, author_id, data, search, created, updated) VALUES
     (1, 'strat', 'uU', '{"atlas_image":"b:${"9".repeat(32)}"}', 's', 1, 1), (2, 'strat', 'uV', '{}', 's', 1, 1)`);
  q(`INSERT INTO images (id, author_id, data, created, key) VALUES (1, 'uU', x'00', 1, '${"9".repeat(32)}')`);
  q(`INSERT INTO revisions (post_id, author_id, data, status, created) VALUES (2, 'uU', '{}', 'suggested', 1)`);
  q(`INSERT INTO votes (post_id, user_id, created) VALUES (2, 'uU', 1), (1, 'uV', 1)`);
  q(`INSERT INTO reviews (target, user_id, vote, created) VALUES ('post:2', 'uU', 'ok', 1)`);
  q(`INSERT INTO reports (post_id, user_id, reason, created) VALUES (2, 'uU', 'spam', 1)`);
  q(`INSERT INTO lb (user_id, cat, key, league, secs, at, sent) VALUES ('uU', 'map', 'Map', 'L', 60, 1, 1),
     ('uV', 'map', 'Map', 'L', 70, 1, 1)`);
}

const CID_TABLES = ["mod_shares", "base_shares", "gem_shares", "campaign_zones", "unmatched_mods", "mod_votes",
  "map_votes", "contributors", "install_keys", "app_error_installs"];
function snap(raw) {
  const n = (sql, ...a) => raw.prepare(sql).get(...a).n;
  const row = {};
  for (const t of CID_TABLES) row[t] = [n(`SELECT COUNT(*) AS n FROM ${t} WHERE cid = ?`, cA),
    n(`SELECT COUNT(*) AS n FROM ${t} WHERE cid LIKE 'gone-%'`)];
  row.usage_pings = [n("SELECT COUNT(*) AS n FROM usage_pings WHERE pid = ?", pA), 0];
  row["app_errors (only this install)"] = [n("SELECT COUNT(*) AS n FROM app_errors WHERE sig = 'only'"), 0];
  row["app_errors (also others)"] = [n("SELECT COUNT(*) AS n FROM app_errors WHERE sig = 'both'"), 0];
  const name = raw.prepare("SELECT name FROM users WHERE id = 'uU'").get()?.name ?? "(deleted)";
  row.account_name = [name, 0];
  for (const [t, col] of [["posts", "author_id"], ["images", "author_id"], ["revisions", "author_id"], ["votes", "user_id"],
    ["reviews", "user_id"], ["reports", "user_id"], ["lb", "user_id"], ["sessions", "user_id"]])
    row[t] = [n(`SELECT COUNT(*) AS n FROM ${t} WHERE ${col} = 'uU'`), 0];
  return row;
}

async function run(account, all) {
  const { raw, env } = fresh();
  seed(raw);
  const before = snap(raw);
  const installLeave = new Function("readBody", "allowance", "ipKey", "sha256", "sameText", "randomHex", "json", "fail",
    leaveCode + "; return installLeave;")(async (r) => r.body, async () => true, async () => "ip", sha256,
    (a, b) => a === b, () => "abcd1234abcd1234", json, fail);
  const leaveMe = new Function("json", "fail", meCode + "; return leaveMe;")(json, fail);
  if (account) assert.equal((await leaveMe(env, { id: "uU" }, all)).status, 200);
  assert.equal((await installLeave({ body: { cid: A, key: KEY, usage_id: UID } }, env)).status, 200);
  return [before, snap(raw)];
}

const cases = [["no account", false, false], ["account", true, false], ["account + delete everything posted", true, true]];
const out = {};
for (const [label, acct, all] of cases) out[label] = await run(acct, all);

// The Leave lines (d11): what stays and what goes.
for (const [label, acct, all] of cases) {
  const [b, a] = out[label];
  for (const t of ["mod_shares", "base_shares", "gem_shares", "campaign_zones", "unmatched_mods", "mod_votes", "map_votes"]) {
    assert.equal(a[t][0], 0, `${label}: ${t} no longer carries the install id`);
    assert.equal(a[t][1], b[t][0], `${label}: ${t} stays`);
  }
  for (const t of ["contributors", "install_keys", "app_error_installs", "usage_pings"]) assert.equal(a[t][0], 0, `${label}: ${t} deleted`);
  assert.equal(a["app_errors (only this install)"][0], 0, `${label}: an error report only this install sent is deleted`);
  assert.equal(a["app_errors (also others)"][0], 1, `${label}: one others sent too keeps their count`);
  if (!acct) {
    assert.equal(a.account_name[0], "Player One", "no account: the account isn't touched");
    continue;
  }
  assert.equal(a.lb[0], 0, `${label}: leaderboard times deleted`);
  assert.equal(a.sessions[0], 0, `${label}: signed out`);
  if (all) {
    assert.equal(a.account_name[0], "(deleted)");
    for (const t of ["posts", "images", "revisions", "votes", "reviews", "reports"]) assert.equal(a[t][0], 0, `${label}: ${t} deleted`);
  } else {
    assert.equal(a.account_name[0], "Former member", "the name is replaced");
    for (const t of ["posts", "images", "revisions", "votes", "reviews", "reports"]) assert.equal(a[t][0], b[t][0], `${label}: ${t} stay`);
  }
}

if (process.argv.includes("--table")) {
  const keys = Object.keys(out["no account"][0]);
  console.log("| Row | Before | " + cases.map(([l]) => `After: ${l}`).join(" | ") + " |");
  console.log("|---|---|" + cases.map(() => "---").join("|") + "|");
  const cell = (k, v) => (CID_TABLES.includes(k) ? `${v[0]} with id, ${v[1]} without` : String(v[0]));
  for (const k of keys)
    console.log(`| ${k} | ${cell(k, out["no account"][0][k])} | ` + cases.map(([l]) => cell(k, out[l][1][k])).join(" | ") + " |");
}
console.log("leave_all: ok");
