// A Breach strat may carry the nodes it takes on the Genesis Tree: [node id, ...], up to 250 short digit ids, no
// repeats. Anything else is refused. The ids are game ids, never typed text.
//      node board/test/genesis_tree.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const rules = JSON.parse(readFileSync(join(here, "../src/schema.json"), "utf8"));

const start = src.indexOf("const GENESIS_MAX = ");
const end = src.indexOf("// end genesisTreeOk");
assert.ok(start > 0 && end > start, "the checker is in index.js");
const body = src.slice(start, end).replace("export function", "function");
const genesisTreeOk = new Function(body + "\nreturn genesisTreeOk;")();

assert.ok(genesisTreeOk(["166", "640"]), "short ids");
assert.ok(genesisTreeOk([]), "none");
assert.ok(genesisTreeOk(Array.from({ length: 250 }, (_, i) => String(i))), "250 ids");
for (const bad of [null, {}, "166", { genesis: ["166"] }, [166], ["16a"], ["1234567"], ["166", "166"], ["١٢"],
  Array.from({ length: 251 }, (_, i) => String(i)), ["<b>"]])
  assert.ok(!genesisTreeOk(bad), `refused: ${JSON.stringify(bad)}`);

const strat = src.slice(src.indexOf("export function validateStrat("), src.indexOf("export function validateOne("));
assert.match(strat, /s\.genesis_tree !== undefined && !genesisTreeOk\(s\.genesis_tree\)/, "a strat's field is checked");
assert.ok(rules.order.includes("genesis_tree"), "a strat may have the field");
assert.match(src, /const NOT_TYPED = new Set\(\[[^\]]*"genesis_tree"/, "node ids aren't run through the word filter");
console.log("genesis tree: ok");
