// CodeQL fixes (owner 2 Dec): patchText decodes &amp; last and leaves no tag behind; slug cuts long input first.
//      node board/test/codeql_fixes.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("// patch notes: start"), src.indexOf("// patch notes: end"));
const { patchText, patchParse } = new Function(code + "; return { patchText, patchParse };")();

assert.equal(patchText("A &amp;lt;b&amp;gt; c"), "A &lt;b&gt; c", "&amp; is decoded last");
assert.equal(patchText("Fish &amp; Chips"), "Fish & Chips");
assert.equal(patchText("&lt;Sanctum&gt; &quot;x&quot; it&#39;s"), "<Sanctum> \"x\" it's");
assert.equal(patchText("<scr<b>ipt>alert(1)</scr</b>ipt>"), "alert(1)", "nested tags leave nothing behind");
assert.equal(patchText("<![CDATA[0.5.5h Patch Notes]]>"), "0.5.5h Patch Notes");
assert.equal(patchText(null), "");
assert.ok(patchText("x".repeat(100000)).length <= 2000, "long input is cut first");
const one = patchParse('<rss><item><title>Hotfix &amp;amp; 1.0.0b</title><link>/forum/view-thread/9</link></item></rss>');
assert.equal(one[0].title, "Hotfix &amp; 1.0.0b");

const line = src.split("\n").find((l) => l.startsWith("const slug = "));
const slug = new Function(line.replace("const slug = ", "return "))();
assert.equal(slug("Hiveblood + Wombgift!"), "hiveblood-wombgift");
assert.equal(slug(""), "strat");
const t0 = Date.now(); slug("-".repeat(200000) + "a"); assert.ok(Date.now() - t0 < 200, "a long name stays fast");
assert.equal(slug("a".repeat(500)).length, 60);
console.log("codeql fixes: ok");
