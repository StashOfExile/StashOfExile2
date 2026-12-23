// GGG Tracker's RSS feed, owner's OK of 21 Dec 2026: GGG's own Path of Exile 2 patch posts only, never dropping one.
//      node board/test/ggg_tracker.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { linkOk } from "../src/links.js";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const part = (a, b) => src.slice(src.indexOf(a), src.indexOf(b));
const code = part("// patch notes: start", "// patch notes: end") + part("// ggg tracker: start", "// ggg tracker: end");
const make = new Function("linkOk", "metaGet", "metaSet", "scanProblem", "patchUnsnap", "now", "fetch",
  code + "; return { gggItems, gggKeep, gggCheck, GGG_RSS };");

const item = (title, link, date = "Mon, 21 Dec 2026 02:20:26 -0800") =>
  `<item><title>${title}</title><link>${link}</link><guid isPermaLink="false">x</guid>` +
  `<pubDate>${date}</pubDate><description>text</description></item>`;
const feed = (...items) => `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" ` +
  `xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>GGG Tracker</title><link>https://gggtracker.com</link>` +
  `<atom:link href="https://gggtracker.com/rss" rel="self"></atom:link>${items.join("")}</channel></rss>`;
const F = "https://www.pathofexile.com/forum/view-post/", C = "https://pathofexile2.com/community/post/";
const RSS = feed(
  item("Kieren_GGG - 1.0.1 Patch Notes", F + "100"),                       // kept, the staff name taken off
  item("Kieren_GGG - 1.0.1b Hotfix", "https://www.pathofexile.com/forum/view-thread/101"),   // kept
  item("Community_Team - Realm restart at 4pm", C + "102"),               // kept: pathofexile2.com is PoE2 only
  item("Yrone_GGG - Account lock", F + "103"),                             // news, dropped
  item("Community_Team - ExileCon 2026 behind the scenes", C + "104"),    // news, dropped
  item("Natalia_GGG - 3.28.0d Hotfix", F + "105"),                         // Path of Exile 1, dropped
  item("Natalia_GGG - Realm restart for Hotfix", F + "106"),               // the shared forum with no PoE2 version
  item("Kieren_GGG - 1.0.2 Patch Notes", "https://evil.example/?u=" + F + "107"),          // another site, dropped
  item("Kieren_GGG - 1.0.3 Patch Notes", "http://www.pathofexile.com/forum/view-post/108"), // not https, dropped
  item("Kieren_GGG - 1.0.4 Patch Notes", "https://www.pathofexile.com/trade2/search/poe2/x"), // not a post
  item("Kieren_GGG - 1.0.5 Patch Notes", "https://www.example.org/r/pathofexile2/comments/1"), // not GGG's site
  item("Kieren_GGG - 1.0.6 Patch Notes", F + "109 onclick=x"),            // a space in the link, dropped
);

const { gggItems, gggKeep, GGG_RSS } = make(linkOk);
assert.equal(GGG_RSS, "https://gggtracker.com/rss", "the one feed the site offers");
const items = gggItems(RSS);
assert.equal(items.length, 12);
const kept = gggKeep(items, 1798000000);
assert.deepEqual(kept.map((n) => n.title), ["1.0.1 Patch Notes", "1.0.1b Hotfix", "Realm restart at 4pm"]);
assert.deepEqual(kept.map((n) => n.url), [F + "100", "https://www.pathofexile.com/forum/view-thread/101", C + "102"]);
assert.equal(kept[0].at, Math.floor(Date.parse("Mon, 21 Dec 2026 02:20:26 -0800") / 1000), "the post's own date");
assert.equal(gggKeep([{ title: "1.0.1 Patch Notes", link: F + "1", date: "Fri, 1 Jan 2100 00:00:00 +0000" }], 1798000000)[0].at,
  0, "a date far ahead is not trusted");
assert.equal(gggKeep([{ title: "1.0.1 Patch Notes", link: F + "1", date: "soon" }], 1798000000)[0].at, 0);
assert.equal(gggKeep([{ title: "<b>1.0.1</b> Patch Notes &amp; fixes", link: F + "1" }], 1)[0].title, "1.0.1 Patch Notes & fixes",
  "plain text only");
assert.equal(gggKeep([{ title: "x".repeat(300) + " 1.0.1 Patch Notes", link: F + "1" }], 1).length, 0,
  "a title is cut to 160 and must still say patch notes");
assert.deepEqual(gggKeep([null, {}, { title: 5, link: [] }], 1), [], "odd items are skipped");

// a broken feed is no feed
assert.equal(gggItems(""), null);
assert.equal(gggItems(null), null);
assert.equal(gggItems("<html><body>Bad gateway</body></html>"), null, "not RSS");
assert.equal(gggItems(RSS.slice(0, RSS.length - 40)), null, "cut short");
assert.equal(gggItems(feed(item("1.0.1 Patch Notes", F + "1")).replace("</item>", "")), null, "an item never closed");
assert.equal(gggItems("<rss>" + "x".repeat(1024 * 1024) + "</channel></rss>"), null, "too big");
assert.deepEqual(gggItems(feed()), [], "an empty feed is a feed with nothing new");
assert.equal(gggItems(feed(...Array.from({ length: 500 }, (_, i) => item("1.0." + i + " Patch Notes", F + i)))).length,
  200, "at most 200 items");

// gggCheck against a fake board and a fake feed: no network
function board(answer) {
  const meta = new Map([["patch_notes", JSON.stringify([{ title: "1.0.0 Patch Notes",
    url: "https://store.steampowered.com/news/app/2694490/view/1", at: 10, seen: 10 }])]]);
  const calls = [];
  let t = 1798000000;
  const fetch = async (url, opts) => {
    calls.push({ url, ua: opts?.headers?.["User-Agent"], signal: !!opts?.signal });
    if (answer instanceof Error) throw answer;
    return answer;
  };
  const api = make(linkOk, async (_e, k) => meta.get(k) ?? null, async (_e, k, v) => { meta.set(k, String(v)); },
    async () => null, async () => { meta.set("unsnapped", "1"); }, () => t, fetch);
  return { api, meta, calls, later: (s) => { t += s; } };
}
const ok = (body, status = 200) => ({ status, ok: status === 200, headers: new Map(), text: async () => body });
const notes = (b) => JSON.parse(b.meta.get("patch_notes"));

let b = board(ok(RSS));
let r = await b.api.gggCheck({});
assert.equal(r.added, 3);
assert.equal(notes(b).length, 4, "added to the kept list");
assert.equal(b.meta.get("unsnapped"), "1", "every app sees the new notes");
assert.equal(b.calls.length, 1);
assert.equal(b.calls[0].url, "https://gggtracker.com/rss");
assert.equal(b.calls[0].ua, "StashOfExile2-board (contact: stashofexile@gmail.com)", "the board's honest User-Agent");
assert.ok(b.calls[0].signal, "a read that hangs stops");
r = await b.api.gggCheck({});
assert.equal(r.checked, false, "once an hour");
assert.equal(b.calls.length, 1);
b.later(3600);
r = await b.api.gggCheck({});
assert.equal(r.added, 0, "the same posts again add nothing");
assert.equal(notes(b).length, 4);

// a hidden post is still in the feed every hour: it stays off the list, and the same patch posted later comes in
b = board(ok(RSS));
b.meta.set("patch_hidden", JSON.stringify([{ url: C + "1", title: "1.0.1 Patch Notes", until: 1798000000 }]));
r = await b.api.gggCheck({});
assert.equal(r.added, 2);
assert.ok(!notes(b).some((n) => n.title === "1.0.1 Patch Notes"));

for (const [why, answer] of [["a 404", ok("", 404)], ["a 429", ok("", 429)], ["a 500", ok("", 500)],
  ["a timeout", new Error("timed out")], ["a broken feed", ok("<rss><channel><item><title>1.0.9 Patch Notes")]]) {
  b = board(answer);
  const before = b.meta.get("patch_notes");
  r = await b.api.gggCheck({});
  assert.equal(r.added, 0, why);
  assert.equal(b.meta.get("patch_notes"), before, `${why} leaves the list as it was`);
  assert.equal(b.calls.length, 1, `${why}: one try`);
  r = await b.api.gggCheck({});
  assert.equal(b.calls.length, 1, `${why}: never tried again before the next hour`);
}

// the scheduled handler reads it once an hour; the board still never reads the game's website
assert.ok(/await steamCheck\(env\)[^\n]*\n\s*await gggCheck\(env\)/.test(src), "on the hourly schedule");
const fetches = [...src.matchAll(/fetch\(([^,)]+)/g)].map((m) => m[1].trim());
assert.ok(!fetches.some((f) => /pathofexile/i.test(f)), "no fetch of GGG's sites");
console.log("ggg_tracker: ok");
