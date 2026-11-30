// owner 2026-11-30: Leave for an install - shared data stays without its id; votes, ping and key go; secret + limit.
//      node board/test/leave.test.mjs
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { createHash } from "node:crypto";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("const LEAVES_PER_DAY"), src.indexOf("async function modBatch"));
const raw = new DatabaseSync(":memory:");
raw.exec(readFileSync(join(here, "../schema.sql"), "utf8"));
const wrap = (sql, args = []) => ({
  bind: (...a) => wrap(sql, a),
  run: async () => raw.prepare(sql).run(...args),
  first: async () => raw.prepare(sql).get(...args) ?? null,
  all: async () => ({ results: raw.prepare(sql).all(...args) }),
});
const env = { DB: { prepare: (sql) => wrap(sql), batch: async (ss) => { for (const s of ss) await s.run(); } } };
const sha256 = async (x) => createHash("sha256").update(String(x)).digest("hex");
const json = (o, status = 200) => ({ status, body: o });
const fail = (status, error) => ({ status, body: { error } });
let left = 0;
const allowance = async (_e, _w, _k, max) => (left += 1) <= max;
const ipKey = async () => "ip";
const sameText = (a, b) => a === b;
const randomHex = () => "abcd1234abcd1234";
const readBody = async (req) => req.body;
const installLeave = new Function("readBody", "allowance", "ipKey", "sha256", "sameText", "randomHex", "json", "fail",
  code + "; return installLeave;")(readBody, allowance, ipKey, sha256, sameText, randomHex, json, fail);

const cidRaw = "c".repeat(32), key = "b".repeat(64), uid = "d".repeat(32), other = "e".repeat(32);
const cid = await sha256(cidRaw), oc = await sha256(other);
raw.exec(`INSERT INTO install_keys VALUES ('${cid}', '${await sha256(key)}', 1)`);
for (const c of [cid, oc]) {
  raw.exec(`INSERT INTO mod_shares VALUES ('L', 'B', 's1', '${c}', 1, 1, 0, 1)`);
  raw.exec(`INSERT INTO mod_votes VALUES ('m1', '${c}', 'high', 1)`);
  raw.exec(`INSERT INTO map_votes VALUES ('Map', '${c}', 'S', 1)`);
  raw.exec(`INSERT INTO contributors VALUES ('${c}', 1, 1)`);
}
raw.exec(`INSERT INTO usage_pings (pid, last) VALUES ('${await sha256(uid)}', 1)`);

const leave = (b) => installLeave({ body: b }, env);
assert.equal((await leave({ cid: cidRaw, key: "f".repeat(64), usage_id: uid })).status, 403, "the wrong secret: refused");
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM mod_votes WHERE cid = ?").get(cid).n, 1, "nothing changed");
assert.equal((await leave({ cid: cidRaw })).status, 400, "no secret: refused");
assert.equal((await leave({ cid: cidRaw, key, usage_id: uid })).status, 200);
const n = (sql, ...a) => raw.prepare(sql).get(...a).n;
assert.equal(n("SELECT COUNT(*) AS n FROM mod_shares WHERE cid = ?", cid), 0, "the install id is gone from its shares");
assert.equal(n("SELECT COUNT(*) AS n FROM mod_shares WHERE cid LIKE 'gone-%'"), 1, "the share itself stays");
for (const t of ["mod_votes", "map_votes", "contributors", "install_keys"])
  assert.equal(n(`SELECT COUNT(*) AS n FROM ${t} WHERE cid = ?`, cid), 0, `${t}: deleted`);
assert.equal(n("SELECT COUNT(*) AS n FROM usage_pings"), 0, "the usage ping: deleted");
assert.equal(n("SELECT COUNT(*) AS n FROM mod_votes WHERE cid = ?", oc), 1, "another install is untouched");
assert.equal(n("SELECT COUNT(*) AS n FROM mod_shares WHERE cid = ?", oc), 1);
left = 99;
assert.equal((await leave({ cid: other, key })).status, 429, "rate limited per address");
console.log("leave: ok");
