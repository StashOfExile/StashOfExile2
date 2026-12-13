// A strat's source links come only from known Path of Exile sites: https, a listed domain or a subdomain of one, no
// user info, no port, no IP host, no punycode. The same list as soe2/core/linkallow.py.
//      node board/test/strat_sources.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");

// A34: the checker lives in links.js, the list in linkallow.js, both shared with the app's soe2/core/links.py
import { linkOk, linkTextOk } from "../src/links.js";
import { FIELDS } from "../src/linkallow.js";
const sourceLinkOk = (u) => linkOk(u, "source");
const sourceTextOk = (t) => linkTextOk(t, "source");
assert.match(src, /export const sourceLinkOk = \(url\) => linkOk\(url, "source"\)/, "index.js uses the one checker");

const py = readFileSync(join(here, "../../soe2/core/linkallow.py"), "utf8");
const block = py.slice(py.indexOf('json.loads("""') + 'json.loads("""'.length, py.indexOf('""")'));
assert.deepEqual(JSON.parse(block).source.domains, FIELDS.source.domains, "the board and the app list the same sites");

for (const u of ["https://mobalytics.gg/poe-2/builds/x", "https://maxroll.gg/poe2/farming/abyss",
  "https://www.youtube.com/watch?v=abc", "https://youtu.be/abc", "https://www.pathofexile.com/forum/view-thread/1", "https://pathofexile2.com/",
  "https://poe2db.tw/us/Abyss", "https://poe.ninja/poe2/economy", "https://pathofbuilding.community/",
  "https://www.twitch.tv/someone", "https://MAXROLL.GG/poe2"])
  assert.ok(sourceLinkOk(u), `allowed: ${u}`);

for (const u of ["https://example.com/", "https://maxroll.gg.evil.com/", "https://evilmaxroll.gg/",
  "https://poe.ninja@evil.com/", "https://user:pw@maxroll.gg/", "https://1.2.3.4/", "https://[::1]/",
  "https://3232235777/", "https://xn--maxrll-wxa.gg/", "https://maxroll.gg:8080/", "https://mаxroll.gg/",
  "http://maxroll.gg/poe2", "javascript:alert(1)", "//maxroll.gg/", "https://maxroll.gg\\@evil.com/", "", null, 5])
  assert.ok(!sourceLinkOk(u), `refused: ${u}`);

assert.ok(sourceTextOk("GimmickNL's guide"), "a plain title");
assert.ok(!sourceTextOk("see evil.com/free-currency"), "a link-like title");
assert.ok(!sourceTextOk("see www.evil.com"), "a www title");

const strat = src.slice(src.indexOf("export function validateStrat("), src.indexOf("export function validateOne("));
assert.match(strat, /sourceLinkOk\(x\.url\)/, "each source's link is checked");
assert.match(strat, /sourceTextOk\(String\(x\.title \?\? ""\)\)/, "each source's title is checked");
console.log("strat sources: ok");
