// Free plan (owner 2026-11-30): a shared answer is worked out at most once per window and kept in one row.
//      node board/test/snapshot.test.mjs
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("async function snapshot"), src.indexOf("async function uncache"));
const raw = new DatabaseSync(":memory:");
raw.exec(readFileSync(join(here, "../schema.sql"), "utf8"));
const wrap = (sql, args = []) => ({
  bind: (...a) => wrap(sql, a),
  run: async () => raw.prepare(sql).run(...args),
  first: async () => raw.prepare(sql).get(...args) ?? null,
});
const env = { DB: { prepare: (sql) => wrap(sql) } };
let T = 1000, made = 0;
const snapshot = new Function("now", code + "; return snapshot;")(() => T);
const make = async () => { made += 1; return new Response(JSON.stringify({ n: made }), { status: 200 }); };
assert.deepEqual(await (await snapshot(env, "/x", 3600, make)).json(), { n: 1 }, "worked out the first time");
T += 1800;
assert.deepEqual(await (await snapshot(env, "/x", 3600, make)).json(), { n: 1 }, "within the hour: the kept row");
assert.equal(made, 1);
T += 1801;
assert.deepEqual(await (await snapshot(env, "/x", 3600, make)).json(), { n: 2 }, "after the hour: worked out again");
const bad = async () => new Response("no", { status: 500 });
assert.equal((await snapshot(env, "/y", 3600, bad)).status, 500, "a failed answer is not kept");
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM snapshots WHERE k = '/y'").get().n, 0);
console.log("snapshot: ok");
