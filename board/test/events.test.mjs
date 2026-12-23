// The Calendar's events, 3.3.0: anyone reads the live ones, only admins add, change or delete.
//      node board/test/events.test.mjs
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { linkCheck, linkOk, scanProblem, OK as LINK_OK } from "../src/links.js";
import { linkProblem } from "../src/fieldrule.js";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const code = src.slice(src.indexOf("const EVENT_KINDS"), src.indexOf("// events: end"));
const table = /`(CREATE TABLE IF NOT EXISTS events[^`]+)`/.exec(src)[1];
assert.ok(readFileSync(join(here, "../schema.sql"), "utf8").includes("CREATE TABLE IF NOT EXISTS events"),
  "schema.sql has the table too");

const raw = new DatabaseSync(":memory:");
raw.exec(table);
const named = (sql) => sql.replace(/\?(\d)/g, "@p$1");
const params = (sql, args) => Object.fromEntries([...new Set(sql.match(/\?\d/g) ?? [])].map((q) => [`p${q[1]}`, args[Number(q[1]) - 1]]));
const wrap = (sql, args = []) => ({
  bind: (...a) => wrap(sql, a),
  run: async () => {
    const r = raw.prepare(named(sql)).run(params(sql, args));
    return { meta: { changes: Number(r.changes), last_row_id: Number(r.lastInsertRowid) } };
  },
  all: async () => ({ results: raw.prepare(named(sql)).all(params(sql, args)) }),
});
const env = { DB: { prepare: (sql) => wrap(sql) }, AUTO_EVENTS: "0" };   // the draft flow; AUTO_EVENTS on: below
const json = (o, status = 200) => ({ status, body: o });
const fail = (status, error) => ({ status, body: { error } });
let NOW = 1795000000;
const now = () => NOW;
const readBody = async (req) => req.body;
const textProblem = (t) => (String(t).includes("BADWORD") ? "Please keep it clean" : null);
const typedProblem = (t) => linkProblem(t) || textProblem(t);
const meta = {};
const metaGet = async (_e, k) => meta[k] ?? null;
const metaSet = async (_e, k, v) => { meta[k] = String(v); };
let FEEDS = {}, asked = [], steamDown = false;
const fetchStub = async (url, opts) => {
  asked.push([url, opts?.headers?.["User-Agent"] ?? ""]);
  if (steamDown) throw new Error("down");
  const appid = /appid=(\d+)/.exec(url)[1];
  return { ok: true, json: async () => ({ appnews: { newsitems: FEEDS[appid] ?? [] } }) };
};
const uncache = async () => {};                                 // the Cloudflare cache: not in tests
const E = new Function("json", "fail", "now", "readBody", "textProblem", "typedProblem", "metaGet", "metaSet", "fetch", "uncache",
  "linkCheck", "linkOk", "scanProblem", "LINK_OK",
  code + "; return { eventProblem, eventList, eventDrafts, eventSave, eventKeepDraft, eventDelete, canPostEvents, steamKind, steamStart, steamEnd, steamTime, steamDrafts, steamCheck, eventCheckNow, saleNext, saleCheck };")(json, fail, now, readBody, textProblem, typedProblem, metaGet, metaSet, fetchStub, uncache,
  linkCheck, linkOk, scanProblem, LINK_OK);

const admin = { id: "a1", admin: 1 }, user = { id: "u1", admin: 0 }, banned = { id: "a2", admin: 1, banned: 1 };
const good = { kind: "league", name: "  League   start ", start: NOW + 86400, end: 0, link: "https://example.com/x", note: "" };

// who may post
assert.equal(E.canPostEvents(admin), true);
for (const who of [user, banned, null, undefined]) assert.equal(E.canPostEvents(who), false);
for (const who of [user, banned, null]) {
  assert.equal((await E.eventSave({ body: good }, env, who)).status, 403);
  assert.equal((await E.eventDelete(env, who, 1)).status, 403);
  assert.equal((await E.eventDrafts(env, who)).status, 403);
}
assert.equal((await E.eventList(env)).body.events.length, 0, "nothing got in");

// what is refused
const bad = (over, want) => assert.match(E.eventProblem({ ...good, ...over }, NOW) ?? "ok", want, JSON.stringify(over));
bad({ kind: "mine" }, /pick a kind/);
bad({ kind: "anything" }, /pick a kind/);
bad({ name: "   " }, /needs a name/);
bad({ name: "x".repeat(61) }, /over 60/);
bad({ name: "a BADWORD" }, /keep it clean/);
bad({ name: "league at www.example.com" }, /Links aren't allowed here/);       // no links in typed text
bad({ note: "more on example.gg" }, /Links aren't allowed here/);
assert.equal(E.eventProblem({ ...good, name: "League 0.4 start, 1.5x drops" }, NOW), null, "numbers are not links");
bad({ note: "a BADWORD" }, /keep it clean/);
bad({ note: "n".repeat(401) }, /too long/);
bad({ start: "soon" }, /not a real date/);
bad({ start: 1.5 }, /not a real date/);
bad({ start: NOW + 10 * 366 * 86400 }, /not a real date/);
bad({ end: NOW }, /ends before/);
bad({ end: -1 }, /ends before/);
bad({ link: "http://example.com" }, /https/);
bad({ link: "javascript:alert(1)" }, /https/);
bad({ link: "https://x.com/ a" }, /https/);
bad({ link: "https://x.com/" + "a".repeat(300) }, /https/);
bad({ link: "https://1.2.3.4/x" }, /No IP address/);                 // A34: the one link checker
bad({ link: "https://user@x.com/" }, /No user name/);
assert.equal(E.eventProblem(null, NOW), "bad event");
assert.equal(E.eventProblem([], NOW), "bad event");
assert.equal(E.eventProblem(good, NOW), null);
assert.equal(E.eventProblem({ ...good, link: "" }, NOW), null, "a link is not needed");
assert.equal((await E.eventSave({ body: { ...good, kind: "mine" } }, env, admin)).status, 400);

// an admin posts, changes and deletes
const made = await E.eventSave({ body: good }, env, admin);
assert.equal(made.status, 201);
assert.deepEqual(made.body.event, { id: "b1", kind: "league", name: "League start", start: NOW + 86400, end: 0,
  link: "https://example.com/x", note: "", by: "StashOfExile2" });
let list = (await E.eventList(env)).body.events;
assert.deepEqual(list.map((e) => e.id), ["b1"]);
assert.deepEqual(Object.keys(list[0]).sort(), ["by", "end", "id", "kind", "link", "name", "note", "start"], "no admin id goes out");
const changed = await E.eventSave({ body: { ...good, name: "New name", kind: "race" } }, env, admin, 1);
assert.equal(changed.status, 200);
assert.equal((await E.eventList(env)).body.events[0].name, "New name");
assert.equal((await E.eventSave({ body: good }, env, admin, 99)).status, 404);

// a draft is not shown until an admin saves it
raw.prepare("INSERT INTO events (kind, name, start, status, source) VALUES ('drops', 'Draft drops', ?, 'draft', 'steam:1')").run(NOW + 5);
assert.deepEqual((await E.eventList(env)).body.events.map((e) => e.id), ["b1"]);
const drafts = (await E.eventDrafts(env, admin)).body.events;
assert.deepEqual(drafts.map((e) => [e.id, e.source]), [["b2", "steam:1"]]);
// Save as draft: the edit is kept, it stays a draft, players never see it
assert.equal((await E.eventKeepDraft({ body: { kind: "drops", name: "Edited drops", start: NOW + 5 } }, env, user, 2)).status, 403);
assert.equal((await E.eventKeepDraft({ body: { kind: "drops", name: "", start: NOW + 5 } }, env, admin, 2)).status, 400);
assert.equal((await E.eventKeepDraft({ body: { kind: "drops", name: "Edited drops", start: NOW + 5 } }, env, admin, 2)).status, 200);
assert.deepEqual((await E.eventDrafts(env, admin)).body.events.map((e) => [e.id, e.name]), [["b2", "Edited drops"]]);
assert.deepEqual((await E.eventList(env)).body.events.map((e) => e.id), ["b1"], "still a draft: nobody sees it");
assert.equal((await E.eventKeepDraft({ body: good }, env, admin, 1)).status, 404, "a live event never turns back into a draft");
assert.equal((await E.eventList(env)).body.events[0].name, "New name");
await E.eventSave({ body: { kind: "drops", name: "Draft drops", start: NOW + 5 } }, env, admin, 2);
assert.deepEqual((await E.eventList(env)).body.events.map((e) => e.id), ["b2", "b1"], "approved: live, earliest first");
assert.equal((await E.eventDrafts(env, admin)).body.events.length, 0);

// old ones drop off the list, a running one stays
raw.prepare("INSERT INTO events (kind, name, start, end) VALUES ('event', 'Long ago', ?, 0)").run(NOW - 40 * 86400);
raw.prepare("INSERT INTO events (kind, name, start, end) VALUES ('event', 'Still running', ?, ?)").run(NOW - 40 * 86400, NOW + 86400);
assert.deepEqual((await E.eventList(env)).body.events.map((e) => e.name), ["Still running", "Draft drops", "New name"]);

assert.equal((await E.eventDelete(env, admin, 1)).status, 200);
assert.equal((await E.eventDelete(env, admin, 1)).status, 404);
assert.ok(!(await E.eventList(env)).body.events.some((e) => e.id === "b1"));
// ---- Steam news: which of GGG's titles become drafts, taken from the real feed on 2026-11-24
const kinds = {
  "Path of Exile 1: Covens of Umbra Twitch Drops": "drops",
  "The Final Path of Exile 1 ExileCon Qualifier Begins Tomorrow - New Twitch Drops": "drops",
  "Curse of the Allflame Twitch Drops": "drops",
  "Play Path of Exile: Covens of Umbra on November 13 PST": "league",
  "Path of Exile: Curse of the Allflame Releases on July 24 PDT": "league",
  "Path of Exile 1 3.30 Expansion Timeline": "league",
  "Path of Exile: Covens of Umbra is Now Available!": "league",
  "Path of Exile: Curse of the Allflame is Now Live!": "league",
  "Play the Return of the Ancestors Event on June 25th PDT": "event",
  "Zizaran’s Class Gauntlet Event Starts on April 8th": "race",
  "The Third Path of Exile 1 ExileCon Qualifier Is Going Live!": "race",
  "Path of Exile 1 ExileCon Qualifiers Begin Next Week": null,
  "The Last of the Druids Microtransactions Are Now Available in Store": null,
  "The Third Edict Mystery Box Microtransactions Now Available in Store": null,
  "New Skill Effects - Kirac's Vault is Now Available": null,
  "Weekend Stash Tab Sale": null,
  "Fan Art Competition Winners": null,
  "Path of Exile: Covens of Umbra - What We’re Working On": null,
  "3.28.0e Patch Notes Preview": null,
  "ExileCon 2026 Race Qualifier VODs": null,
  "Rapture Gauntlet Stats": null,
  "Path of Exile: Mirage Original Soundtrack": null,
  "New Unique - The Draugur’s Lantern": null,
  "Hideout Showcase": null,
};
for (const [title, want] of Object.entries(kinds)) assert.equal(E.steamKind(title), want, title);
// events go live on their own now, so a shop post must never read as a league
assert.equal(E.steamKind("New Skill Effects - Kirac's Vault is Now Available"), null);

const P = Math.floor(Date.UTC(2026, 10, 3, 21) / 1000);          // posted 3 Nov 2026
const utc = (y, m, d) => Math.floor(Date.UTC(y, m, d, 20) / 1000);
assert.equal(E.steamStart("Play Path of Exile: Covens of Umbra on November 13 PST", P), utc(2026, 10, 13));
assert.equal(E.steamStart("Play the Return of the Ancestors Event on June 25th PDT", P), utc(2026, 5, 25), "this year when not long past");
assert.equal(E.steamStart("Qualifier Begins Tomorrow - New Twitch Drops", P), utc(2026, 10, 4));
assert.equal(E.steamStart("Curse of the Allflame Twitch Drops", P), P, "no day in the title: the post's own time");
assert.equal(E.steamStart("Starts on January 9", Math.floor(Date.UTC(2026, 11, 20) / 1000)), utc(2027, 0, 9), "a December post about January");
assert.equal(E.steamStart("on November 99", P), P);

NOW = P + 3600;
const item = (gid, title, over = {}) => ({ gid, title, date: P, feedname: "steam_community_announcements", ...over });
const drafted = E.steamDrafts(238960, [
  item("1", "Covens of Umbra Twitch Drops"),
  item("2", "A new Path of Exile update promises loot Twitch Drops", { feedname: "PCGamesN" }),
  item("3", "Weekend Stash Tab Sale"),
  item("4", "Old Twitch Drops", { date: P - 40 * 86400 }),
  item("5", "Twitch Drops BADWORD"),
  item("six", "Twitch Drops with an odd id"),
  item("7", "Twitch Drops from the future", { date: P + 9 * 86400 }),
  { gid: "8" }, null, "junk",
  item("9", "Play Path of Exile: Covens of Umbra on November 13 PST"),
], NOW);
assert.deepEqual(drafted.map((d) => [d.source, d.kind]), [["steam:1", "drops"], ["steam:9", "league"]],
  "only GGG's own recent posts, never the press feeds");
assert.equal(drafted[0].link, "https://store.steampowered.com/news/app/238960");
assert.equal(E.eventProblem({ ...drafted[1], end: 0 }, NOW), null, "a draft is a valid event once an admin saves it");
assert.deepEqual(E.steamDrafts(1, "junk", NOW), []);

// the check itself: every 6 hours, drafts only, never twice, a dismissed one stays dismissed
raw.exec("DELETE FROM events");
FEEDS = { 238960: [item("11", "Covens of Umbra Twitch Drops")], 2694490: [item("21", "Play Path of Exile 2: Something on December 11 PST")] };
assert.equal((await E.eventCheckNow(env, user)).status, 403);
assert.equal(asked.length, 0, "nobody but an admin makes the board call Steam");
let res = await E.steamCheck(env);
assert.deepEqual(res, { checked: true, added: 2, read: 2 });
assert.equal(asked.length, 2);
assert.ok(asked.every(([u, ua]) => u.startsWith("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=") &&
  u.includes("feeds=steam_community_announcements") && ua.startsWith("StashOfExile2-board")), "says who is asking");
assert.equal((await E.eventList(env)).body.events.length, 0, "a draft reaches no user");
let dr = (await E.eventDrafts(env, admin)).body.events;
assert.deepEqual(dr.map((d) => d.source).sort(), ["steam:11", "steam:21"]);
assert.deepEqual(await E.steamCheck(env), { checked: false, added: 0 }, "not again inside 6 hours");
assert.equal(asked.length, 2);
NOW += 7 * 3600;
assert.equal((await E.steamCheck(env)).added, 0, "the same posts are not drafted twice");
const drops = dr.find((d) => d.source === "steam:11"), league = dr.find((d) => d.source === "steam:21");
assert.equal((await E.eventDelete(env, admin, Number(drops.id.slice(1)))).status, 200);
assert.equal((await E.eventCheckNow(env, admin)).body.added, 0, "dismissed stays dismissed");
assert.equal((await E.eventDrafts(env, admin)).body.events.length, 1);
assert.equal((await E.eventDelete(env, admin, Number(drops.id.slice(1)))).status, 404, "a dismissed one cannot be deleted again");
await E.eventSave({ body: { kind: "league", name: "PoE2 league start", start: league.start } }, env, admin, Number(league.id.slice(1)));
assert.deepEqual((await E.eventList(env)).body.events.map((e) => e.name), ["PoE2 league start"], "approved by an admin: live");
assert.equal((await E.eventCheckNow(env, admin)).body.added, 0, "an approved one is not drafted again");
steamDown = true;
assert.deepEqual((await E.eventCheckNow(env, admin)).body, { checked: true, added: 0, read: 0 }, "Steam down: no error, nothing added");
steamDown = false;
FEEDS = { 238960: Array.from({ length: 30 }, (_x, i) => item(String(100 + i), `Twitch Drops ${i}`, { date: NOW })) };
assert.equal((await E.eventCheckNow(env, admin)).body.added, 10, "at most 10 new drafts a check");
NOW += 200 * 86400;
FEEDS = {};
await E.eventCheckNow(env, admin);
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM events WHERE status <> 'live'").get().n, 0, "old drafts are swept");
assert.equal(raw.prepare("SELECT COUNT(*) AS n FROM events WHERE status = 'live'").get().n, 1, "live events are kept");

// AUTO_EVENTS on (the default): a Steam post goes live with no admin
{
  raw.exec("DELETE FROM events");
  const live = { DB: env.DB };
  FEEDS = { 238960: [item("31", "Covens of Umbra Twitch Drops", { date: NOW })], 2694490: [] };
  steamDown = false;
  NOW += 7 * 3600;
  await E.steamCheck(live, true);
  assert.deepEqual((await E.eventList(live)).body.events.map((e) => e.name), ["Covens of Umbra Twitch Drops"], "live immediately");
}

// 3.3.0 owner: GGG's own time and zone become one moment, shown in each player's time
{
  const posted = Date.UTC(2026, 10, 20) / 1000;
  assert.equal(E.steamStart("Path of Exile 2 Full Release on December 11", posted, "Launches December 11 at 1pm PST (10am NZDT December 12)."),
    Date.UTC(2026, 11, 11, 21, 0) / 1000, "1pm PST is 21:00 UTC");
  assert.equal(E.steamStart("Twitch Drops start December 12 at 11am NZDT", posted), Date.UTC(2026, 11, 11, 22, 0) / 1000, "11am NZDT is 22:00 UTC the day before");
  assert.equal(E.steamStart("Race on July 4 at 2:30 PM PT", Date.UTC(2026, 5, 1) / 1000), Date.UTC(2026, 6, 4, 21, 30) / 1000, "PT in summer is PDT");
  assert.equal(E.steamTime("Launches December 11 PST"), null, "a zone with no time is not a time");
  assert.equal(E.steamTime("at 1pm PST")?.said, "1pm PST");
  assert.equal(E.steamStart("Full Release on December 11 PST", posted), Date.UTC(2026, 11, 11, 20) / 1000, "no time: 20:00 UTC as before");
}
// owner, 23 Dec 2026: when Twitch Drops end, from GGG's own post
{
  const at = (...a) => Date.UTC(...a) / 1000;
  const two = "Week 1 Start Time: December 12th 11:00 AM PST (Dec 12, 2025 2:00 PM (EST) in your local time) End Time: December 20th 01:59 AM PST " +
    "(Dec 20, 2025 4:59 AM (EST) in your local time) Week 2 Start Time: December 20th 02:00 AM PST End Time: December 28th 01:59 AM PST";
  assert.equal(E.steamEnd(two, at(2025, 11, 12, 19)), at(2025, 11, 28, 9, 59), "the last week's end");
  assert.equal(E.steamEnd("[b]End Time:[/b] 8:30PM December 10th PST", at(2026, 11, 11)), at(2026, 11, 11, 4, 30), "the time first");
  assert.equal(E.steamEnd("End Time: January 3rd 3:00 AM PST", at(2026, 11, 20)), at(2027, 0, 3, 11), "into the new year");
  assert.equal(E.steamEnd("Week 1 End Time: December 20th 01:59 AM PST Week 2 End Time: December 28th 01:59 AM PST", at(2025, 11, 12)),
    at(2025, 11, 28, 9, 59), "two close together: the last one");
  for (const no of ["", null, "End Time: February 31st 1 AM PST", "End Time: December 20th", "End Time: December 20th 01:59 AM", "End Time: soon PST", "ends December 20th 1 AM PST",
    "End Time: December 99th 1 AM PST", "End Time: December 1st 1 AM PST", "End Time: August 9th 1 AM PDT"])
    assert.equal(E.steamEnd(no, at(2026, 11, 11)), 0, `${no}: no end, not a guess`);
  assert.equal(E.steamDrafts(1, [item("41", "Play Path of Exile 2 on November 13 PST", { contents: two })], P + 3600)[0].end, 0, "drops only");
  // GGG's three posts of this league as Steam sent them on 23 Dec 2026, the lines with the times and their markup
  const real = (gid, title, date, contents) => E.steamDrafts(2694490, [item(gid, title, { date, contents })], date + 3600)[0];
  const span = (d) => [d.kind, d.start, d.end];
  assert.deepEqual(span(real("1851729137108622", "Path of Exile 2 Full Release Launch Twitch Drops", 1796779321,
    "[p]Full Release on December 11th PST[/p][h2][b]\nWeek 1 Twitch Drops[/b][/h2][p]Start Time: 11am Dec 11 PST[/p][p]End Time: 3am Dec 19 PST[/p]" +
    "[p]after [b]3 hours[/b][/p][h2][b]Week 2 Twitch Drops[/b][/h2][p]Start Time: 3am Dec 19 PST[/p][p]End Time: 3am Dec 26 PST[/p][p]You will get")),
  ["drops", at(2026, 11, 11, 19), at(2026, 11, 26, 11)], "the launch post: from 11 Dec to 26 Dec, with short month names");
  assert.deepEqual(span(real("1851729137112511", "Path of Exile 2: The Game Awards 2026 Twitch Drops", 1796866213,
    "[p]tune in at 4PM Dec 10PST[/p]\n\n[b]Start Time:[/b] 4PM December 10th PST\n[b]End Time:[/b] 8:30PM December 10th PST\n\n[b]You will get")),
  ["drops", at(2026, 11, 11, 0), at(2026, 11, 11, 4, 30)], "one evening");
  assert.deepEqual(span(real("1848664643343024", "ExileCon 2026 Twitch Drops", 1793909652,
    "during this time:\n\n[b]Start time[/b]: November 6 at 12:30 PM PST\n[b]End time[/b]: November 7 at 11:59PM PST\n\nAccumulate")),
  ["drops", at(2026, 10, 6, 20, 30), at(2026, 10, 8, 7, 59)], "two days");
  // on the board: a new one has its end, one already there gets it, an admin's stays
  raw.exec("DELETE FROM events");
  NOW = at(2026, 11, 9);
  const body = "x".repeat(700) + " End Time: December 26th 2:59 AM PST";
  const post = (gid) => item(gid, `Launch Twitch Drops ${gid}`, { date: NOW, contents: body });
  FEEDS = { 238960: [], 2694490: [post("51"), post("52"), post("53")] };
  steamDown = false;
  raw.prepare("INSERT INTO events (kind, name, start, end, status, source, by_id) VALUES ('drops', 'Old', ?, 0, 'live', 'steam:52', '')").run(NOW);
  raw.prepare("INSERT INTO events (kind, name, start, end, status, source, by_id) VALUES ('drops', 'Mine', ?, 0, 'live', 'steam:53', 'admin')").run(NOW);
  await E.steamCheck({ DB: env.DB }, true);
  assert.deepEqual(raw.prepare("SELECT source, end FROM events ORDER BY source").all().map((r) => [r.source, r.end]),
    [["steam:51", at(2026, 11, 26, 10, 59)], ["steam:52", at(2026, 11, 26, 10, 59)], ["steam:53", 0]]);
}
// r75 / r77 owner: the Stash Tab Sale - every 3 weeks from June 19, 2026; drafted once it has started, for an admin
{
  assert.equal(E.saleNext(Date.UTC(2026, 10, 28) / 1000), Date.UTC(2026, 11, 4) / 1000, "Nov 28 -> Dec 4 00:00 UTC");
  assert.equal(E.saleNext(Date.UTC(2026, 11, 5) / 1000), Date.UTC(2026, 11, 4) / 1000, "during the sale: this one");
  assert.equal(E.saleNext(Date.UTC(2026, 11, 9) / 1000), Date.UTC(2026, 11, 25) / 1000, "after it: the next");
  const keep = NOW;
  const auto = { ...env, AUTO_EVENTS: "1" };
  NOW = Date.UTC(2026, 11, 3, 23) / 1000;
  assert.equal((await E.saleCheck(auto)).drafted, false, "not before it starts");
  NOW = Date.UTC(2026, 11, 4, 0, 10) / 1000;
  assert.equal((await E.saleCheck(auto)).drafted, true, "drafted once it has started");
  assert.equal((await E.saleCheck(auto)).drafted, false, "once");
  const d = (await E.eventDrafts(auto, { admin: 1 })).body.events.find((e) => e.kind === "sale");
  assert.ok(d && d.name === "Stash Tab Sale", "a draft, even with AUTO_EVENTS on");
  assert.ok(!(await E.eventList(auto)).body.events.some((e) => e.kind === "sale"), "players don't see it yet");
  raw.exec("DELETE FROM events WHERE kind = 'sale'");
  NOW = Date.UTC(2026, 11, 8, 1) / 1000;
  assert.equal((await E.saleCheck(auto)).drafted, false, "not after it ended");

  // n20261204h owner: the 3 weeks count from the last sale an admin posted, not from June 19
  const shifted = Date.UTC(2026, 11, 11) / 1000;            // GGG moved it a week: an admin posted Dec 11
  assert.equal(E.saleNext(Date.UTC(2026, 11, 20) / 1000, shifted), Date.UTC(2027, 0, 1) / 1000, "Dec 11 + 3 weeks");
  assert.equal(E.saleNext(Date.UTC(2026, 11, 12) / 1000, shifted), shifted, "during it: this one");
  raw.prepare("INSERT INTO events (kind, name, start, end, status, source) VALUES ('sale', 'Stash Tab Sale', ?, ?, 'draft', 'sale:x')")
    .run(Date.UTC(2026, 11, 18) / 1000, Date.UTC(2026, 11, 22) / 1000);
  raw.prepare("INSERT INTO events (kind, name, start, end, status) VALUES ('sale', 'Stash Tab Sale', ?, ?, 'live')")
    .run(shifted, shifted + 4 * 86400);
  NOW = Date.UTC(2026, 11, 25, 1) / 1000;                   // the old pattern's day: nothing now
  assert.equal((await E.saleCheck(auto)).drafted, false, "the fixed date no longer counts once a sale was posted");
  NOW = Date.UTC(2027, 0, 1, 1) / 1000;
  const r = await E.saleCheck(auto);
  assert.equal(r.drafted, true, "3 weeks after the posted one");
  assert.equal(r.start, Date.UTC(2027, 0, 1) / 1000);
  raw.exec("DELETE FROM events WHERE kind = 'sale'");
  raw.prepare("INSERT INTO events (kind, name, start, status) VALUES ('sale', 'Stash Tab Sale', ?, 'live')").run(Date.UTC(2027, 5, 1) / 1000);
  NOW = Date.UTC(2026, 11, 25, 1) / 1000;
  assert.equal((await E.saleCheck(auto)).drafted, true, "a sale posted for the future is not counted from yet");
  NOW = keep;
}
console.log("events: ok");
