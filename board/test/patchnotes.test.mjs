// Patch notes, 3.3.0: PoE2 only, never dropping one. 3.4.1 owner: from the Steam news feed, never GGG's forum pages;
// since the owner's OK of 21 Dec 2026 also from GGG Tracker's feed, tested in ggg_tracker.test.mjs.
//      node board/test/patchnotes.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { linkOk } from "../src/links.js";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("// patch notes: start"), src.indexOf("// patch notes: end"));
const { patchMerge, patchIsPoe2, patchBotPost, patchHide } = new Function("linkOk", code + "; return { patchMerge, patchIsPoe2, patchBotPost, patchHide };")(linkOk);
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

// A91: GGG's forum posts from the SoE2 bot, title and link only
const F = "https://www.pathofexile2.com/forum/view-thread/";
assert.ok(patchBotPost({ title: "1.0.0c Hotfix", url: F + "100", at: 50 }).note, "a hotfix gets in");
assert.ok(patchBotPost({ title: "Path of Exile 2: 1.0.1 Patch Notes", url: "https://pathofexile2.com/forum/view-thread/101" }).note);
assert.ok(patchBotPost({ title: "Realm restart at 4pm", url: F + "102" }).note, "a restart gets in");
assert.ok(!patchBotPost({ title: "3.28.0d Hotfix", url: F + "103" }).note, "Path of Exile 1 never gets in");
assert.ok(!patchBotPost({ title: "Hotfix 1.0.0c", url: "https://www.pathofexile.com/forum/view-thread/104" }).note,
  "only pathofexile2.com links");
assert.ok(!patchBotPost({ title: "Community Spotlight", url: F + "105" }).note, "not a patch post");
assert.ok(!patchBotPost({ title: "1.0.0c Hotfix", url: "http://www.pathofexile2.com/forum/view-thread/106" }).note, "https only");
assert.ok(!patchBotPost({ title: "1.0.0c Hotfix", url: "https://evil.example/?u=https://www.pathofexile2.com/" }).note);
assert.ok(!patchBotPost(null).note && !patchBotPost([]).note);
assert.equal(patchBotPost({ title: "<b>1.0.0c</b> Hotfix", url: F + "107" }).note.title, "1.0.0c Hotfix", "plain text only");
// the same patch from Steam and from the bot is one entry
let both = patchMerge([], [{ title: "1.0.0c Hotfix", url: S + "200", at: 40 }], 5000).list;
both = patchMerge(both, [patchBotPost({ title: "1.0.0c Hotfix", url: F + "201", at: 41 }).note], 5001);
assert.equal(both.list.length, 1, "deduped by version against the Steam feed");
assert.equal(both.added, 0);
both = patchMerge(both.list, [patchBotPost({ title: "1.0.0d Hotfix", url: F + "202", at: 42 }).note], 5002);
assert.equal(both.added, 1, "a hotfix Steam never posted gets in");
assert.ok(/path === "\/patchnotes\/bot" && req\.method === "POST"/.test(src), "the bot's endpoint");
const send = src.slice(src.indexOf("async function patchBotSend"), src.indexOf("async function patchList"));
assert.ok(send.includes("sameText(t[1], key)") && send.includes("String(key).length < 32"), "a 32+ character shared key");
assert.ok(!/fetch\(/.test(send), "the board fetches nothing for a bot post");
// owner, 23 Dec 2026: GGG took the 1.0.1 post down and it stayed on the list. An admin hides it.
{
  const P = "https://pathofexile2.com/community/post/";
  const live = [{ title: "1.0.1 Patch Notes", url: P + "23392", at: 1000, seen: 1000 },
    { title: "1.0.0c Hotfix 5", url: P + "2", at: 900, seen: 900 }];
  const h = patchHide(live, [], P + "23392", 2000);
  assert.deepEqual(h.list.map((n) => n.url), [P + "2"], "only that post goes");
  assert.equal(live.length, 2, "the list it was given is untouched");
  const again = (n) => patchMerge(h.list, [n], 3000, h.hidden).added;
  assert.equal(again({ title: "1.0.1 Patch Notes", url: P + "23392", at: 1000 }), 0, "the feed still has it: not added again");
  assert.equal(again({ title: "1.0.1 Patch Notes", url: P + "23392", at: 9000 }), 0, "nor with a newer date");
  assert.equal(again({ title: "1.0.1 Patch Notes", url: P + "23389", at: 990 }), 0, "nor its other copy from that day");
  assert.equal(again({ title: "1.0.1 Patch Notes", url: P + "24000", at: 2500 }), 1, "posted again later: it is on the list");
  assert.equal(again({ title: "1.0.1 Hotfix 1", url: P + "24001", at: 1500 }), 1, "a hotfix is another post");
  assert.equal(again({ title: "1.0.2 Patch Notes", url: P + "24002", at: 1500 }), 1);
  assert.equal(patchHide(live, [], P + "9", 2000), null, "a post that isn't on the list");
}
console.log("patchnotes: ok");
