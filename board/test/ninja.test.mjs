// poe.ninja through the board (3.3.0): economy endpoints only, one cache entry per league and type.
//      node board/test/ninja.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("const NINJA_TTL"), src.indexOf("async function ninjaProxy"));
const { ninjaUpstream } = new Function(code + "; return { ninjaUpstream };")();
const u = (s) => new URL("https://board.example" + s);

assert.equal(ninjaUpstream(u("/ninja/poe2/api/economy/exchange/current/overview?league=Rise&type=Currency")),
  "https://poe.ninja/poe2/api/economy/exchange/current/overview?league=Rise&type=Currency");
assert.equal(ninjaUpstream(u("/ninja/poe2/api/economy/stash/current/item/overview?type=UniqueWeapon&league=Rise&x=1")),
  "https://poe.ninja/poe2/api/economy/stash/current/item/overview?league=Rise&type=UniqueWeapon");
assert.equal(ninjaUpstream(u("/ninja/poe2/api/economy/leagues")), "https://poe.ninja/poe2/api/economy/leagues");
assert.equal(ninjaUpstream(u("/ninja/poe2/api/builds/overview")), null, "builds are not passed on");
assert.equal(ninjaUpstream(u("/ninja/poe2/api/character?account=x")), null);
assert.equal(ninjaUpstream(u("/ninja/../../admin")), null);
console.log("ninja ok");
