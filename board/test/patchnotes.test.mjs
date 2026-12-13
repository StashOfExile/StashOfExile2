// Patch notes, 3.3.0: PoE2 only, never dropping one. 3.4.1 owner: from the Steam news feed only, never GGG's forum.
//      node board/test/patchnotes.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { linkOk } from "../src/links.js";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("// patch notes: start"), src.indexOf("// patch notes: end"));
const { patchMerge, patchIsPoe2 } = new Function("linkOk", code + "; return { patchMerge, patchIsPoe2 };")(linkOk);
assert.ok(readFileSync(join(here, "../wrangler.toml"), "utf8").includes("crons"), "the board runs once an hour");

const S = "https://store.steampowered.com/news/app/2694490/view/";
const found = [{ title: "0.5.5h Patch Notes", url: S + "1", at: 10 }, { title: "3.28.0k Patch Notes", url: S + "2", at: 9 },
  { title: "Hotfix 1.0.0b", url: S + "3", at: 8 }, { title: "Community Spotlight", url: S + "4", at: 7 }];
assert.ok(patchIsPoe2("0.5.5h Patch Notes") && patchIsPoe2("Hotfix 1.0.0b"));
assert.ok(!patchIsPoe2("3.28.0k Patch Notes"), "Path of Exile 1 is left out");
assert.ok(!patchIsPoe2("Community Spotlight"));

let { list, added } = patchMerge([], found, 1000);
assert.equal(added, 2);
assert.deepEqual(list.map((n) => n.title).sort(), ["0.5.5h Patch Notes", "Hotfix 1.0.0b"]);
({ list, added } = patchMerge(list, [], 2000));
assert.equal(list.length, 2, "an empty read drops nothing");
assert.equal(added, 0);

// the same patch posted twice is one entry
({ list } = patchMerge(list, [{ title: "Path of Exile 2: 0.5.5h Patch Notes", url: S + "x", at: 5 }], 3000));
assert.equal(list.length, 2, "0.5.5h once");
({ list } = patchMerge(list, [{ title: "0.5.5h Hotfix 2", url: S + "7", at: 6 }], 3000));
assert.equal(list.length, 3, "a hotfix is its own entry");

// A34: a note's link passes the "news" field's check
({ list, added } = patchMerge(list, [{ title: "0.6.0 Patch Notes", url: "https://example.com/0.6.0", at: 20 }], 4000));
assert.equal(added, 0, "a link from another site is left out");
assert.ok(!/pathofexile\.com\/forum|patchCheck|patchfeed/.test(src), "the board never reads GGG's forum");
console.log("patchnotes: ok");
