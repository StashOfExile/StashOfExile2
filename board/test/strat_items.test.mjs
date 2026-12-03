// 3.4.1 owner (compliance): the app searches nothing for a strat. A strat's items may be fragments and carry the
// author's price for one ("est", checked like est_cost).
//      node board/test/strat_items.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
assert.match(src, /const ITEM_KINDS = \[[^\]]*"fragment"/, "a fragment is an item kind");
const ok = src.slice(src.indexOf("const okItem"), src.indexOf("if (!Array.isArray(it) || it.length > 30"));
assert.ok(ok.includes("(x.est === undefined || amountProblems(x.est).length === 0)"), "a price is checked like est_cost");
assert.match(ok, /\["kind", "base", "name", "count", "lasts", "key_mods", "mods", "rarity", "est"\]\.includes\(k\)/,
  "est is the one new field; anything else is still refused");
console.log("strat items: ok");
