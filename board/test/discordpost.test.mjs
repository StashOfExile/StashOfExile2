// A82, owner 22 Dec 2026: Report a Bug and Suggest a Feature or Improvement post through the board into the Discord
// forums, as B-n and S-n. The webhook addresses are Worker secrets only. Floods, over-size posts, links and mentions
// are refused; the board alone hands out the numbers, so a code never repeats.
//      node board/test/discordpost.test.mjs
import { DatabaseSync } from "node:sqlite";
import assert from "node:assert/strict";
import { sendReport, botCode, cleanLogs, claimCode, raiseFloor, CODES_TABLE, TEXT_MAX } from "../src/discordpost.js";

const raw = new DatabaseSync(":memory:");
raw.exec("CREATE TABLE limits (key TEXT PRIMARY KEY, n INTEGER NOT NULL, day TEXT NOT NULL)");
raw.exec(CODES_TABLE);
const wrap = (sql, args = []) => ({
  bind: (...a) => wrap(sql, a),
  run: async () => { raw.prepare(sql).run(...args); return {}; },
  first: async () => raw.prepare(sql).get(...args) ?? null,
});
const DB = { prepare: (sql) => wrap(sql) };

// the board's own helpers, as index.js passes them in
const limits = {};
const deps = {
  readBody: async (req) => { if (JSON.stringify(req.json).length > 24000) throw new Error("too big"); return req.json; },
  typedProblem: (t) => (/\bfuk\b/i.test(t) ? "Please keep it clean" : null),
  scrubText: (t) => String(t).replace(/([\\/](?:Users|home)[\\/])[^\\/\s"']+/gi, "$1<you>")
    .replace(/[\p{L}\p{N}_]{2,40}#\d{4}\b/gu, "<account>"),
  allowance: async (_env, what, who, max) => {
    const k = `${what}|${who}`;
    if ((limits[k] || 0) >= max) return false;
    limits[k] = (limits[k] || 0) + 1;
    return true;
  },
  ipKey: async (req) => req.ip || "ip1",
  json: (o, status = 200) => ({ status, body: o }),
  fail: (status, error) => ({ status, body: { error } }),
};
let sent = [];
let discordUp = true;
deps.fetch = async (url, opts = {}) => {
  sent.push({ url, method: opts.method || "GET", body: opts.body ? JSON.parse(opts.body) : null });
  if (!discordUp) return { ok: false, status: 500, json: async () => ({}) };
  if ((opts.method || "GET") === "GET") return { ok: true, status: 200, json: async () => ({ guild_id: "111222333444555666" }) };
  return { ok: true, status: 200, json: async () => ({ id: "900000000000000001", channel_id: "900000000000000001" }) };
};

const BUG_HOOK = "https://discord.com/api/webhooks/123/secret-bug-token";
const IDEA_HOOK = "https://discord.com/api/webhooks/456/secret-idea-token";
const env = { DB, REPORT_BUG_WEBHOOK: BUG_HOOK, REPORT_IDEA_WEBHOOK: IDEA_HOOK, BUGS_PER_DAY: "5" };
const CID = "a".repeat(32);
const req = (body, ip = "ip1", headers = {}) => ({ json: body, ip,
  headers: { get: (k) => ({ "content-type": "application/json", "x-soe2": "1", ...headers })[k.toLowerCase()] } });
const bug = (extra = {}) => ({ kind: "bug", text: "The price check key does nothing after I changed it.", cid: CID,
  v: "3.4.9", os: "Windows 11", ...extra });
const reset = () => { sent = []; for (const k of Object.keys(limits)) delete limits[k]; };

// ---- nothing posts without the secret, and the webhook comes only from env
reset();
let r = await sendReport(req(bug()), { DB, BUGS_PER_DAY: "5" }, deps);
assert.equal(r.status, 503);
assert.equal(sent.length, 0, "no secret: nothing posted");
r = await sendReport(req(bug()), { ...env, REPORT_BUG_WEBHOOK: "https://evil.example/hook" }, deps);
assert.equal(r.status, 503, "a secret that isn't a Discord webhook is refused");
assert.equal(sent.length, 0);
r = await sendReport(req(bug({ webhook: "https://discord.com/api/webhooks/9/x" })), { DB }, deps);
assert.equal(r.status, 503, "a webhook in the request is never used");
assert.equal(sent.length, 0);

// ---- a bug: posted to the bug webhook from env, a code and a link back
reset();
r = await sendReport(req(bug({ text: "Crash at C:\\Users\\Sam\\x, my account Worm#1234.\nSecond line." })), env, deps);
assert.equal(r.status, 201, JSON.stringify(r.body));
const post = sent.find((s) => s.method === "POST");
assert.equal(post.url, BUG_HOOK + "?wait=true", "the bug webhook, from env");
assert.match(r.body.code, /^B-\d+$/);
assert.equal(r.body.url, "https://discord.com/channels/111222333444555666/900000000000000001");
assert.ok(post.body.thread_name.startsWith(r.body.code + " · Crash at"), post.body.thread_name);
assert.ok(post.body.thread_name.length <= 100);
assert.deepEqual(post.body.allowed_mentions, { parse: [] }, "no mention ever rings");
assert.equal(post.body.flags & 4, 4, "no link previews");
assert.ok(!post.body.content.includes("Sam") && !post.body.content.includes("Worm#1234"), "names and folders masked");
assert.ok(post.body.content.includes(r.body.code), "the code is in the post");
assert.ok(!post.body.content.includes("App log"), "no logs sent, no log part");
assert.ok(!JSON.stringify(r.body).includes("secret-bug-token"), "the webhook never goes back to the app");

// ---- an idea: the idea webhook, an S- code
reset();
r = await sendReport(req({ ...bug(), kind: "idea", text: "Show the cost of 10 uses next to the waystone." }), env, deps);
assert.equal(r.status, 201);
assert.match(r.body.code, /^S-\d+$/);
assert.equal(sent.find((s) => s.method === "POST").url, IDEA_HOOK + "?wait=true");
r = await sendReport(req({ ...bug(), kind: "spam" }), env, deps);
assert.equal(r.status, 400, "only bug and idea");

// ---- logs: only lines shaped like code places and error types, and only when sent
reset();
const logs = ["--- 2026-12-22 10:00:01  v3.4.9  [error]  price check", "  pricecheck.py:run:120", "KeyError",
  "(detail left out)", "see https://bad.example/x", "<@123456789012345678> hi", "x".repeat(400)];
r = await sendReport(req(bug({ logs })), env, deps);
assert.equal(r.status, 201);
const withLogs = sent.find((s) => s.method === "POST").body.content;
assert.ok(withLogs.includes("pricecheck.py:run:120") && withLogs.includes("KeyError"));
assert.ok(!withLogs.includes("bad.example") && !withLogs.includes("<@1234"), "a link or mention line is dropped");
assert.ok(!withLogs.includes("x".repeat(400)), "an over-long line is dropped");
assert.ok(withLogs.length <= 2000, "fits one Discord message");
assert.deepEqual(cleanLogs(["KeyError", 5, null, "@everyone"]), ["KeyError"]);
assert.deepEqual(cleanLogs("not a list"), []);
reset();
r = await sendReport(req(bug({ logs: Array.from({ length: 300 }, (_v, i) => `  file.py:f:${i}`) })), env, deps);
assert.equal(r.status, 201);
assert.ok(sent.find((s) => s.method === "POST").body.content.length <= 2000, "many lines: cut to fit");

// ---- refused: too short, over size, links, mentions, bad words, no app header, no install id
for (const [body, status, what] of [
  [bug({ text: "short" }), 400, "too short"],
  [bug({ text: "y".repeat(TEXT_MAX + 1) }), 413, "over size"],
  [bug({ text: "Get the fix at https://evil.example/fix.exe now" }), 400, "a link"],
  [bug({ text: "Join discord.gg/abcdef for the fix, it works" }), 400, "a bare invite link"],
  [bug({ text: "Hey <@123456789012345678> look at this bug" }), 400, "a user mention"],
  [bug({ text: "Hey <@&123456789012345678> look at this bug" }), 400, "a role mention"],
  [bug({ text: "@everyone the app is broken again today" }), 400, "everyone"],
  [bug({ text: "@here the app is broken again today, see" }), 400, "here"],
  [bug({ text: "This app is fuk and broken today" }), 400, "a bad word"],
  [bug({ cid: "nope" }), 400, "no install id"],
  [bug({ logs: Array.from({ length: 5000 }, () => "  file.py:f:1") }), 413, "logs over size"],
]) {
  reset();
  r = await sendReport(req(body), env, deps);
  assert.equal(r.status, status, `${what}: ${JSON.stringify(r.body)}`);
  assert.equal(sent.length, 0, `${what}: nothing posted`);
}
reset();
r = await sendReport({ json: bug(), headers: { get: () => null } }, env, deps);
assert.equal(r.status, 400, "only the app: its header");

// ---- floods: per install, per address, and for the whole board
reset();
const ok = [];
for (let i = 0; i < 5; i++) ok.push((await sendReport(req(bug(), `ip${i}`), env, deps)).status);
assert.deepEqual(ok, [201, 201, 201, 429, 429], "3 a day per install, whatever the address");
reset();
const byIp = [];
for (let i = 0; i < 7; i++) byIp.push((await sendReport(req(bug({ cid: String(i).repeat(32) })), env, deps)).status);
assert.deepEqual(byIp, [201, 201, 201, 201, 201, 429, 429], "BUGS_PER_DAY per address, whatever the install");
reset();
const all = [];
for (let i = 0; i < 4; i++) all.push((await sendReport(req(bug({ cid: String(i).repeat(32) }), `ip${i}`),
  { ...env, REPORTS_PER_DAY_ALL: "2" }, deps)).status);
assert.deepEqual(all, [201, 201, 429, 429], "a cap for the whole board");

// ---- Discord down: an error, the number is used up and never handed out again
reset();
discordUp = false;
r = await sendReport(req(bug()), env, deps);
assert.equal(r.status, 502);
discordUp = true;

// ---- codes never repeat: one counter per letter, on the board, raised past the bot's
const seen = new Set();
for (let i = 0; i < 50; i++) {
  const c = await claimCode(env, "bug");
  assert.ok(!seen.has(c), `repeat ${c}`);
  seen.add(c);
}
const before = await claimCode(env, "idea");
await raiseFloor(env, "idea", 500);
assert.equal(await claimCode(env, "idea"), "S-501", "past the highest code the bot gave");
await raiseFloor(env, "idea", 3);
assert.equal(await claimCode(env, "idea"), "S-502", "a lower floor never goes back");
assert.notEqual(before, "S-501");

// ---- the bot: the same counter, its own key only
const BOT = "k".repeat(40);
const botReq = (body, key = BOT) => ({ json: body, headers: { get: (k) => ({ authorization: `Bearer ${key}` })[k.toLowerCase()] } });
r = await botCode(botReq({ kind: "bug" }), { DB }, deps);
assert.equal(r.status, 503, "no bot key: off");
r = await botCode(botReq({ kind: "bug" }, "wrong"), { DB, PATCH_BOT_KEY: BOT }, deps);
assert.equal(r.status, 403);
r = await botCode(botReq({ kind: "bug", floor: 3000 }), { DB, PATCH_BOT_KEY: BOT }, deps);
assert.equal(r.status, 200);
assert.equal(r.body.last, "B-3000");
r = await botCode(botReq({ kind: "bug" }), { DB, PATCH_BOT_KEY: BOT }, deps);
assert.equal(r.body.code, "B-3001", "the bot claims the next one");
reset();
r = await sendReport(req(bug()), env, deps);
assert.equal(r.body.code, "B-3002", "the app's next one follows the bot's");
r = await botCode(botReq({ kind: "nope" }), { DB, PATCH_BOT_KEY: BOT }, deps);
assert.equal(r.status, 400);

console.log("discordpost.test.mjs: ok");

// ---- a forged request: logs carry only code places and error types, no typed text, name or bad word
{
  const good = ["--- 2026-12-23 09:00:00  v3.4.13  [error]", "--- 2026-12-23 09:00:00  v3.4.13  [caught]  app.py:tick:120", "  app.py:tick:120", '  File "soe2/x.py", line 3, in run', "KeyError"];
  assert.deepEqual(cleanLogs([...good, "buy my things from bob", "Worm#1234 crashed", 'File "/home/sam smith/x.py", line 3',
"fuk", "x".repeat(161), null, 5], deps), good);
  assert.deepEqual(cleanLogs(["--- 2026-12-23 09:00:00  v3.4.13  [error]  hello all"], deps), [good[0]], "the words after it go");
  assert.deepEqual(cleanLogs(['File "/home/sam/soe2/x.py", line 3, in run'], deps), ['File "/home/<you>/soe2/x.py", line 3, in run']);
}
// ---- an emoji at the cut, hidden characters, a masked text that grew, and odd kinds
{
  const send = async (over) => { reset(); return sendReport(req(bug(over)), env, deps); };
  const of = () => sent.find((s) => s.method === "POST").body;
  assert.equal((await send({ text: "a".repeat(92) + "😀 and more words after it" })).status, 201);
  assert.ok(of().thread_name.isWellFormed() && of().thread_name.length <= 100);
  assert.equal((await send({ text: "/home/a ".repeat(187) })).status, 201);
  assert.ok(of().content.length <= 2000 && of().content.isWellFormed());
  assert.equal((await send({ text: "\u200b".repeat(12) })).status, 400);
  assert.equal((await send({ text: "look at 1https://evil.finance/x now" })).status, 400);
  assert.equal((await send({ kind: "constructor" })).status, 400);
}
console.log("discordpost, forged requests: ok");
