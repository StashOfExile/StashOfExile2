// Every text field the board receives refuses links, except URL fields. The same cases as tests/test_fieldrule.py,
// from board/test/link_cases.json.
//      node board/test/fieldrule.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { looksLikeLink, linkProblem, LINK_MSG } from "../src/fieldrule.js";

const here = dirname(fileURLToPath(import.meta.url));
const CASES = JSON.parse(readFileSync(join(here, "link_cases.json"), "utf8"));

const missed = CASES.links.filter((t) => !looksLikeLink(t));
assert.deepEqual(missed, [], "every link case is caught");
const caught = CASES.plain.filter((t) => looksLikeLink(t));
assert.deepEqual(caught, [], "every plain case passes");
assert.ok(CASES.links.length >= 40 && CASES.plain.length >= 60, "many cases both ways");

assert.equal(LINK_MSG, "Links aren't allowed here.");
assert.equal(linkProblem("see www.example.com"), LINK_MSG);
assert.equal(linkProblem("1.5"), null);
assert.equal(linkProblem(undefined), null);

// the same message text as the app
const py = readFileSync(join(here, "../../soe2/core/fieldrule.py"), "utf8");
assert.ok(py.includes(`MESSAGE = "${LINK_MSG}"`), "the app and the board say the same words");
// the same word lists as the app
for (const name of ["SITE_TLDS", "WORDLIKE_TLDS", "FILE_ENDINGS"]) {
  const grab = (src, start) => src.slice(src.indexOf(start)).split(/\n(?=\S)|\);\n/)[0].match(/[a-z]+(?= |")/g).filter((w) => w.length >= 2 && w.length <= 9);
  const jsSrc = readFileSync(join(here, "../src/fieldrule.js"), "utf8");
  const a = new Set(grab(py, name + " = ").filter((w) => !["frozenset", "split"].includes(w)));
  const b = new Set(grab(jsSrc, "const " + name + " = ").filter((w) => !["words", "const"].includes(w)));
  assert.deepEqual([...a].sort(), [...b].sort(), name + " is the same list in both");
}

// long text stays quick
const t0 = Date.now();
looksLikeLink("a.".repeat(20000) + "b");
looksLikeLink("1.5 ".repeat(20000));
assert.ok(Date.now() - t0 < 1000, "long text stays quick");
console.log("fieldrule: ok");
