// One switch for every install: TRADE_OFF on the board says "off" on the answers the app already asks for.
//      node board/test/tradeswitch.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("function tradeWord"), src.indexOf("// ------------------------------------------------------------------ routing"));
const { tradeWord, tradeStamp } = new Function(code + "; return { tradeWord, tradeStamp };")();

assert.equal(tradeWord({}), "on");
assert.equal(tradeWord(undefined), "on");
assert.equal(tradeWord({ TRADE_OFF: "0" }), "on");
assert.equal(tradeWord({ TRADE_OFF: "yes" }), "on", "only 1 switches it off");
assert.equal(tradeWord({ TRADE_OFF: "1" }), "off");
assert.equal(tradeWord({ TRADE_OFF: 1 }), "off");

const res = new Response("{}", { status: 200, headers: { "content-type": "application/json", "ETag": "\"a\"" } });
const off = tradeStamp(res, { TRADE_OFF: "1" });
assert.equal(off.headers.get("X-SOE2-Trade"), "off");
assert.equal(off.headers.get("ETag"), "\"a\"", "the answer's own headers stay");
assert.equal(off.status, 200);
assert.equal(await off.text(), "{}");
assert.equal(tradeStamp(new Response(null, { status: 304 }), {}).headers.get("X-SOE2-Trade"), "on");
for (const use of ["tradeStamp(await ninjaProxy(", "tradeStamp(await cached(\"/events\"", "tradeStamp(await cached(\"/patchnotes\""])
  assert.ok(src.includes(use), use);
console.log("tradeswitch ok");
