// The words check for reports, ideas, names and posts, cut out of src/index.js, and the closed /bugs route.
//      node board/test/bugs.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { linkProblem } from "../src/fieldrule.js";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const cut = (from, to) => src.slice(src.indexOf(from), src.indexOf(to));
const GAMEWORDS_SRC = "const GAMEWORDS = " + readFileSync(join(here, "../src/gamewords.json"), "utf8") + ";";
const code = GAMEWORDS_SRC + cut("const MATCHER", "const APPROVALS").replace(/export /g, "");
const { RegExpMatcher, englishDataset, englishRecommendedTransformers } = await import("obscenity");

const lib = new Function("RegExpMatcher", "englishDataset", "englishRecommendedTransformers", "linkProblem",
  `${code}; return { typedProblem, textProblem, nameProblem, postProblem };`)(RegExpMatcher, englishDataset,
  englishRecommendedTransformers, linkProblem);

// the route old versions post to is closed: it answers with one line they show, and nothing is sent anywhere
assert.ok(!/api\.github\.com\/repos\/[^"`]*\/issues/.test(src), "the board opens no issue");
assert.ok(!/GITHUB_TOKEN/.test(src), "the board uses no GitHub token");
assert.match(src, /path === "\/bugs" && req\.method === "POST"\) return fail\(410, OLD_REPORTS\)/);
assert.match(src, /const OLD_REPORTS = "Update the app to report bugs\.";/);
console.log("bugs.test.mjs: ok");

// 3.2.0 owner: inappropriate words are refused, like usernames - in the title and the typed words, never in the log
{
  assert.match(lib.typedProblem("PENIS"), /^Please keep it clean: reword "PENIS"/);
  assert.ok(lib.typedProblem("you f4ggot make it"));
  assert.equal(lib.typedProblem("The Assassin's homogeneous grid, 1488 exalted, then a Cocktail."), null);
  assert.equal(lib.textProblem("my tranny build"), 'Please keep it clean: reword "tranny" and send again.');
  assert.equal(lib.textProblem("Hitler's map"), 'Please keep it clean: reword "hitler" and send again.');
  assert.equal(lib.textProblem("Therapist, Raccoon, Spice and a Torpedo"), null);
  // 3.3.0: the game's own words pass, and so does a version number
  for (const ok of ["Strongbox farming", "Area contains an additional Strongbox", "Bestial Rage", "the strongest build",
    "Game version 4.5.5.2"]) assert.equal(lib.textProblem(ok), null, ok);
  for (const bad of ["pen1s", "P3nis", "p3n1s", "p e n i s", "p.e.n.i.s", "p-e-n-i-s", "P 3 N 1 S", "peeeenis", "pénis",
    "f*ck", "phuck", "c u n t", "cvnt", "kunt", "n1gg3r", "fa66ot", "sp1c", "n4zi", "kys", "kill urself", "Hang your self"])
    assert.ok(lib.textProblem(`my ${bad} here`), bad);
  for (const ok of ["the pen is broken", "analysis", "cumulative", "assassin", "Sextant", "Cockatrice", "Scunthorpe",
    "Nigeria", "Niggle", "Nazir", "spicy", "a b c", "T 1 6 map", "i hit 1 4 8 8 dmg", "kill your self-cast",
    "I'm off to die in the Trial", "Titan", "harass"])
    assert.equal(lib.textProblem(ok), null, ok);
}
// 3.2.1 owner: racist words and slurs are refused in names, reports, ideas and every typed text in a post
for (const bad of ["nigger", "n1gger", "N1GG3R", "n i g g e r", "n.i.g.g.e.r", "niqqer", "niqqa", "nigga", "nibba",
  "nigguh", "kike", "kyke", "chink", "gook", "spic", "spik", "wetback", "beaner", "raghead", "coon", "jigaboo",
  "towelhead", "paki", "faggot", "f4ggot", "tranny", "retard", "heil hitler", "sieg heil", "kkk", "white power",
  "slant eye", "zipperhead", "go back to africa"]) {
  assert.ok(lib.textProblem(`you ${bad}`), bad);
  assert.ok(lib.nameProblem(bad), bad);
}
assert.ok(lib.nameProblem("1488"));
for (const ok of ["I hit 1488 damage", "Raccoon", "cocoon", "Pakistan", "spike", "Kyle", "nibbler", "the wet backpack", "Nigeria"])
  assert.equal(lib.textProblem(ok), null, ok);
assert.ok(lib.postProblem({ name: "Clean name", steps: ["run maps", "kill the n1gger boss"] }));
assert.ok(lib.postProblem({ summary: "p e n i s" }));
assert.equal(lib.postProblem({ name: "Breach farm", regex: "!ass|pen", items: [{ base: "Cockatrice", mods: ["+1 kkk"] }] }), null);
// every typed field refuses links; the strat's Source is its URL field
assert.equal(lib.postProblem({ name: "Breach farm", steps: ["buy at goldshop.net"] }), "Links aren't allowed here.");
assert.equal(lib.postProblem({ summary: "see www.example.com" }), "Links aren't allowed here.");
assert.equal(lib.postProblem({ name: "Breach farm", summary: "1.5 div an hour, 12.5k gold",
  sources: [{ title: "https://maxroll.gg/poe2", url: "https://maxroll.gg/poe2" }] }), null);
console.log("bugs: clean words ok");

