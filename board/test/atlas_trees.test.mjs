// A strat may carry the nodes it takes on each mechanic Atlas tree: {tree: [node id, ...]}, six trees, up to 60 short
// digit ids a tree, no repeats. Anything else is refused. The ids are game ids, never typed text.
//      node board/test/atlas_trees.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const rules = JSON.parse(readFileSync(join(here, "../src/schema.json"), "utf8"));

// The checker, run on its own: index.js imports packages this test doesn't need.
const start = src.indexOf("const ATLAS_TREES = ");
const end = src.indexOf("// end atlasTreesOk");
assert.ok(start > 0 && end > start, "the checker is in index.js");
const body = src.slice(start, end).replace("export function", "function");
const atlasTreesOk = new Function(body + "\nreturn atlasTreesOk;")();

assert.ok(atlasTreesOk({ ritual: ["5933", "7074"], temple: [] }), "two trees, short ids");
assert.ok(atlasTreesOk({}), "no trees");
for (const bad of [null, [], "ritual", { essence: ["1"] }, { ritual: "5933" }, { ritual: [5933] },
  { ritual: ["59a3"] }, { ritual: ["1234567"] }, { ritual: ["5933", "5933"] }, { ritual: ["١٢"] },
  { ritual: Array.from({ length: 61 }, (_, i) => String(i)) }, { ritual: ["<b>"] }])
  assert.ok(!atlasTreesOk(bad), `refused: ${JSON.stringify(bad)}`);
assert.ok(atlasTreesOk({ ritual: Array.from({ length: 60 }, (_, i) => String(i)) }), "60 ids");

const strat = src.slice(src.indexOf("export function validateStrat("), src.indexOf("export function validateOne("));
assert.match(strat, /s\.atlas_trees !== undefined && !atlasTreesOk\(s\.atlas_trees\)/, "a strat's field is checked");
assert.ok(rules.order.includes("atlas_trees"), "a strat may have the field");
assert.match(src, /const NOT_TYPED = new Set\(\[[^\]]*"atlas_trees"/, "node ids aren't run through the word filter");
console.log("atlas trees: ok");
