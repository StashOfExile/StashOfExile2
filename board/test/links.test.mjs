// The board's link checker and link safety scan: the same rules and lists as the app's soe2/core/links.py.
// No network: every scan request is a stand-in.
//      node board/test/links.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { FIELDS } from "../src/linkallow.js";
import * as L from "../src/links.js";

const here = dirname(fileURLToPath(import.meta.url));

// the app and the board list the same sites
const py = readFileSync(join(here, "../../soe2/core/linkallow.py"), "utf8");
const block = py.slice(py.indexOf('json.loads("""') + 'json.loads("""'.length, py.indexOf('""")'));
assert.deepEqual(JSON.parse(block), FIELDS, "the app and the board list the same sites");

// the forum's hosts come from the list itself, so its name is spelled only there
const forum = Object.keys(FIELDS.source.hosts).sort((a, b) => a.length - b.length);
const main = forum[0];
assert.equal(forum.length, 3);
assert.deepEqual(forum.slice(1).sort(), [`old.${main}`, `www.${main}`].sort());

const is = (u, f, want) => assert.equal(L.linkCheck(u, f), want, `${f}: ${u}`);

is("https://maxroll.gg/poe2/farming", "source", L.OK);
for (const u of ["http://maxroll.gg/x", "javascript:alert(1)", "//maxroll.gg/", "maxroll.gg/x"]) is(u, "source", L.R_HTTPS);
for (const u of ["https://user:pw@maxroll.gg/", "https://poe.ninja@evil.com/"]) is(u, "source", L.R_USER);
for (const u of ["https://1.2.3.4/", "https://[::1]/", "https://3232235777/", "https://0x7f.0.0.1/"]) is(u, "event", L.R_IP);
is("https://maxroll.gg:8080/", "source", L.R_PORT);
for (const u of ["https://xn--maxrll-wxa.gg/", "https://mаxroll.gg/", "https://exa_mple.com/"]) is(u, "event", L.R_HOST);
is("https://maxroll.gg/" + "a".repeat(400), "source", L.R_LONG);
is("https://maxroll.gg./x", "source", L.OK);
is("https://maxroll.gg/", "nowhere", L.R_SITE);
for (const u of ["https://maxroll.gg/a b", "https://maxroll.gg\\@evil.com/", "", null, 5, "https://", "https:///x"])
  assert.notEqual(L.linkCheck(u, "source"), L.OK, `refused: ${u}`);

for (const u of ["https://www.youtube.com/watch?v=abc", "https://m.youtube.com/x", "https://MAXROLL.GG/poe2"]) is(u, "source", L.OK);
for (const u of ["https://example.com/", "https://maxroll.gg.evil.com/", "https://evilmaxroll.gg/"]) is(u, "source", L.R_SITE);

for (const h of forum) {
  for (const p of ["/r/pathofexile2", "/r/PathOfExile2/comments/abc/t/", "/r/pathofexilebuilds/x", "/r/pathof",
    "/R/PATHOFEXILE2?x=1", "/r/pathofexile2#top"]) is(`https://${h}${p}`, "source", L.OK);
  for (const p of ["", "/", "/r/poe2", "/r/pathofexile2foo", "/r/pathof2", "/r/pathof-x", "/user/x",
    "/r/other/r/pathofexile2", "/r/pathofexile2x/"]) is(`https://${h}${p}`, "source", L.R_SITE);
}
for (const u of [`https://np.${main}/r/pathofexile2`, `https://evil${main}/r/pathofexile2`, `https://${main}.evil.com/r/pathofexile2`])
  is(u, "source", L.R_SITE);
is(`http://${main}/r/pathofexile2`, "source", L.R_HTTPS);

is("https://www.pathofexile.com/trade2/search/poe2/Standard/Ab3", "trade", L.OK);
is("https://evil.com/trade2/search/poe2/Standard/Ab3", "trade", L.R_SITE);
is("https://store.steampowered.com/news/app/2694490/view/1", "news", L.OK);
is("https://example.com/x", "news", L.R_SITE);
is("https://example.com/race", "event", L.OK);

assert.ok(L.linkTextOk("By Krakenbul", "source"));
assert.ok(L.linkTextOk("costs 1.5 div", "source"));
assert.ok(!L.linkTextOk("see evil.com/free-currency", "source"));
// closing marks after a link are trimmed, and a long run of them stays quick
assert.equal(L.trimTail("https://poe.ninja/x)."), "https://poe.ninja/x");
assert.equal(L.trimTail(")))"), "");
{
  const t0 = Date.now();
  L.linkTextOk("https://poe.ninja/" + ")".repeat(50000) + "x", "source");
  assert.ok(Date.now() - t0 < 1000, "a long run of closing marks stays quick");
}
assert.ok(!L.linkTextOk("see www.evil.com", "source"));

// the scan: what an answer means
assert.equal(L.scanAnswer({ Status: 0, Answer: [{ type: 1, data: "93.184.216.34" }] }), L.SAFE);
assert.equal(L.scanAnswer({ Status: 0, Answer: [{ type: 1, data: "0.0.0.0" }] }), L.BLOCKED);
assert.equal(L.scanAnswer({ Status: 0, Answer: [{ type: 1, data: "1.2.3.4" }], Comment: ["EDE(17): Filtered"] }), L.BLOCKED);
assert.equal(L.scanAnswer({ Status: 2 }), L.UNKNOWN);
assert.equal(L.scanAnswer({ Status: 3 }), L.UNKNOWN);
assert.equal(L.scanAnswer({ Status: 0, Answer: [] }), L.UNKNOWN);
assert.equal(L.scanAnswer(null), L.UNKNOWN);

// the scan sends the site name only, and is off until LINK_SCAN is "1"
const asked = [];
const fake = (answers) => async (url, opts) => {
  asked.push({ url, opts });
  const host = new URL(url).searchParams.get("name");
  if (answers[host] === "down") throw new Error("offline");
  return { ok: true, json: async () => answers[host] };
};
const good = { Status: 0, Answer: [{ type: 1, data: "1.2.3.4" }] };
const bad = { Status: 0, Answer: [{ type: 1, data: "0.0.0.0" }] };
const f = fake({ "maxroll.gg": good, "evil.example": bad, "down.example": "down" });

assert.equal(await L.scanProblem({}, ["https://evil.example/x"], f), null, "off: nothing is asked");
assert.equal(asked.length, 0);

L.scanForget();
assert.equal(await L.scanProblem({ LINK_SCAN: "1" }, ["https://maxroll.gg/poe2/secret?x=1"], f), null);
assert.equal(asked.length, 1);
assert.equal(asked[0].url, `${L.SCAN_URL}?name=maxroll.gg&type=A`, "only the site name is sent");
assert.equal(asked[0].opts.headers.accept, "application/dns-json");
assert.ok(!asked[0].url.includes("secret"));

assert.match(await L.scanProblem({ LINK_SCAN: "1" }, ["https://evil.example/x"], f), /blocked/);
assert.match(await L.scanProblem({ LINK_SCAN: "1" }, ["https://down.example/x"], f), /Couldn't check/);

const n = asked.length;
await L.scanProblem({ LINK_SCAN: "1" }, ["https://maxroll.gg/other"], f);
assert.equal(asked.length, n, "an answer is kept for a day");
await L.scanProblem({ LINK_SCAN: "1" }, ["https://down.example/x"], f);
assert.equal(asked.length, n + 1, "no answer is not kept");
assert.equal(await L.scanHost("maxroll.gg", f, Date.now() + 86400 * 1000 + 1), L.SAFE);
assert.equal(asked.length, n + 2, "a day later it asks again");

// index.js routes every link it takes through this checker
const src = readFileSync(join(here, "../src/index.js"), "utf8");
assert.match(src, /from "\.\/links\.js"/);
assert.match(src, /linkCheck\(link, "event"\)/, "event links");
assert.match(src, /linkOk\(f\.url, "news"\)/, "patch note links");
assert.match(src, /scanProblem\(env, /, "the scan runs on posted links");
assert.ok(!/SOURCE_DOMAINS/.test(src), "one list, in linkallow.js");
console.log("links: ok");
