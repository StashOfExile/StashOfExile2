// A82, owner 22 Dec 2026: Report a Bug and Suggest a Feature or Improvement post from the app, through the board, into
// the Discord forums bug-reports and feature-or-improvement, as B-n and S-n. The board alone hands out the numbers, so
// a code never repeats: the SoE2 bot claims its codes here too, through botCode.
// Each forum's webhook address is a Worker secret, REPORT_BUG_WEBHOOK and REPORT_IDEA_WEBHOOK, never in the app or
// the repo. Without it nothing is posted. Guards: only the app's own requests; a typed text of TEXT_MIN to TEXT_MAX
// characters with no link, no mention and no bad words; log lines only in the shape of code places and error types;
// a daily cap per install, per internet address and for the whole board; no mention rings and no link previews.
// No imports but the link rule, so board/test/discordpost.test.mjs runs it on its own; index.js passes its helpers.
import { looksLikeLink, LINK_MSG } from "./fieldrule.js";

export const TEXT_MIN = 10, TEXT_MAX = 1500;
export const LOG_LINES_IN = 400, LOG_LINE_MAX = 160;
export const PER_INSTALL = 3, PER_ADDRESS = 5, ALL_PER_DAY = 200;
const DISCORD_MAX = 2000, THREAD_MAX = 100;
const KINDS = {
  bug: { letter: "B", secret: "REPORT_BUG_WEBHOOK", head: "Bug report" },
  idea: { letter: "S", secret: "REPORT_IDEA_WEBHOOK", head: "Suggestion" },
};
const HOOK = /^https:\/\/(?:discord\.com|discordapp\.com)\/api\/webhooks\/\d{1,25}\/[A-Za-z0-9_-]{10,100}$/;
const MENTION = /<@[!&]?\d+>|<#\d+>|<\/[^>\s]{1,40}:\d+>|@(?:everyone|here)\b/i;
// the shapes soe2/core/reportpost.py's log_lines sends: an entry's header, a code place, an error type. Nothing else.
const LOG_HEAD = /^(--- \d{4}-\d\d-\d\d \d\d:\d\d:\d\d {2}v[\w.?]{1,14} {2}\[\w{1,10}\])(.*)$/;
const LOG_PLACE = /^ {2}[\w.<>-]{1,40}:[\w<>.-]{1,60}:\d{1,6}$/;
const LOG_LINE = [LOG_HEAD,
  /^\s*(?:[\w.<>-]{1,40}:[\w<>.-]{1,60}:\d{1,6}|File "[^"\s]{1,120}", line \d{1,6},? in [\w<>.]{1,60})$/,
  /^\s*[A-Za-z_][\w.]{0,60}$/];
const VERSION = /^[0-9][0-9.]{0,14}$/, OS = /^[A-Za-z0-9 ().·_-]{1,60}$/, CID = /^[a-f0-9]{32}$/;
const SNOWFLAKE = /^\d{5,25}$/;
export const MENTION_MSG = "Mentions aren't allowed here.";

export const CODES_TABLE = "CREATE TABLE IF NOT EXISTS report_codes (letter TEXT PRIMARY KEY, n INTEGER NOT NULL)";

// the next number for kind's letter, used up even when the post then fails: never handed out twice
export async function claimCode(env, kind) {
  const letter = KINDS[kind].letter;
  const row = await env.DB.prepare(`INSERT INTO report_codes (letter, n) VALUES (?1, 1)
    ON CONFLICT(letter) DO UPDATE SET n = n + 1 RETURNING n`).bind(letter).first();
  return `${letter}-${row.n}`;
}

// the counter for kind's letter is at least n: the highest code given before the board took over. Never goes down.
export async function raiseFloor(env, kind, n) {
  const letter = KINDS[kind].letter;
  const row = await env.DB.prepare(`INSERT INTO report_codes (letter, n) VALUES (?1, ?2)
    ON CONFLICT(letter) DO UPDATE SET n = MAX(n, ?2) RETURNING n`).bind(letter, n).first();
  return `${letter}-${row.n}`;
}

// the log lines that may go out: code places and error types only, no name, link, mention or bad word
export function cleanLogs(lines, deps = {}) {
  if (!Array.isArray(lines)) return [];
  const scrub = deps.scrubText || ((l) => l), problem = deps.typedProblem || (() => null);
  return lines.filter((l) => typeof l === "string" && l.length <= LOG_LINE_MAX)
    .map((l) => scrub(l.replace(/\s+$/, "").replace(LOG_HEAD, (_l, head, rest) => head + (LOG_PLACE.test(rest) ? rest : ""))))
    .filter((l) => LOG_LINE.some((re) => re.test(l)) && !looksLikeLink(l) && !MENTION.test(l) && !problem(l));
}

// at most n UTF-16 units, never half an emoji
function cut(s, n) {
  if (s.length <= n) return s;
  let out = "";
  for (const c of s) { if (out.length + c.length > n - 1) break; out += c; }
  return out + "…";
}

const oneLine = (s) => String(s).split("\n")[0].replace(/\s+/g, " ").trim();

// the forum post: thread_name and content, within Discord's limits; log lines kept from the top while they fit
export function message(code, kind, text, logs, v, os) {
  const head = `**${code}** · ${KINDS[kind].head} from the app · ${v}${os ? " · " + os : ""}`;
  let content = cut(`${head}\n\n${text}`, DISCORD_MAX);
  if (logs.length) {
    const open = "\n\n**App log**, code places and error types only\n```\n", close = "\n```";
    const room = DISCORD_MAX - content.length - open.length - close.length;
    const keep = [];
    let used = 0;
    for (const l of logs) {
      if (used + l.length + 1 > room) break;
      keep.push(l);
      used += l.length + 1;
    }
    if (keep.length) content += open + keep.join("\n") + close;
  }
  const thread = `${code} · ${oneLine(text)}`;
  return { thread_name: cut(thread, THREAD_MAX), content };
}

// what the app sent -> { post } or { status, why }
export function check(b, deps) {
  if (!b || typeof b !== "object" || Array.isArray(b)) return { status: 400, why: "bad request" };
  const kind = String(b.kind || "");
  if (!Object.hasOwn(KINDS, kind)) return { status: 400, why: "bad request" };
  if (!CID.test(String(b.cid || ""))) return { status: 400, why: "bad request" };
  const raw = String(b.text || "").toWellFormed().replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, " ")
    .replace(/[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g, "").trim();
  if (raw.length > TEXT_MAX) return { status: 413, why: `Keep it under ${TEXT_MAX} characters.` };
  if (raw.length < TEXT_MIN) return { status: 400, why: "Say what happened in a few words." };
  if (looksLikeLink(raw) || raw.includes("://")) return { status: 400, why: LINK_MSG };
  if (MENTION.test(raw)) return { status: 400, why: MENTION_MSG };
  const dirty = deps.typedProblem(raw);
  if (dirty) return { status: 400, why: dirty };
  if (b.logs !== undefined && (!Array.isArray(b.logs) || b.logs.length > LOG_LINES_IN))
    return { status: 413, why: "The logs are too long." };
  const v = VERSION.test(String(b.v || "")) ? String(b.v) : "?";
  const os = OS.test(String(b.os || "")) ? String(b.os) : "";
  const text = deps.scrubText(raw).replace(/@(everyone|here)/gi, "@\u200b$1");
  return { post: { kind, cid: String(b.cid), text, v, os, logs: kind === "bug" ? cleanLogs(b.logs || [], deps) : [] } };
}

async function threadLink(hook, msg, deps) {
  const thread = String(msg?.channel_id || "");
  let guild = String(msg?.guild_id || "");
  if (!SNOWFLAKE.test(guild)) {
    try {
      const w = await deps.fetch(hook, { method: "GET" });
      guild = w.ok ? String((await w.json())?.guild_id || "") : "";
    } catch (_e) { guild = ""; }
  }
  return SNOWFLAKE.test(guild) && SNOWFLAKE.test(thread) ? `https://discord.com/channels/${guild}/${thread}` : "";
}

// POST /bugs/post {kind: "bug" | "idea", text, cid, v, os, logs?} -> 201 {code, url}
export async function sendReport(req, env, deps) {
  if (!/^application\/json/i.test(req.headers.get("content-type") || "") || req.headers.get("x-soe2") !== "1")
    return deps.fail(400, "bad request");
  let b;
  try { b = await deps.readBody(req); } catch (_e) { return deps.fail(413, "The report is too long."); }
  const kind = Object.hasOwn(KINDS, String(b?.kind || "")) ? String(b.kind) : "";
  const hook = kind ? String(env[KINDS[kind].secret] || "") : "";
  if (kind && !HOOK.test(hook)) return deps.fail(503, "Reports aren't set up on the board yet.");
  const { post, status, why } = check(b, deps);
  if (!post) return deps.fail(status, why);
  const busy = "That's a lot of reports today. Try again tomorrow.";
  if (!(await deps.allowance(env, "report_cid", post.cid, PER_INSTALL))) return deps.fail(429, busy);
  const ip = await deps.ipKey(req, env, "report");
  if (!(await deps.allowance(env, "report_ip", ip, Number(env.BUGS_PER_DAY || PER_ADDRESS)))) return deps.fail(429, busy);
  if (!(await deps.allowance(env, "report_all", "all", Number(env.REPORTS_PER_DAY_ALL || ALL_PER_DAY))))
    return deps.fail(429, busy);
  const code = await claimCode(env, post.kind);
  const m = message(code, post.kind, post.text, post.logs, post.v, post.os);
  let r;
  try {
    r = await deps.fetch(`${hook}?wait=true`, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ ...m, allowed_mentions: { parse: [] }, flags: 4 }) });
  } catch (_e) { r = null; }
  if (!r || !r.ok) return deps.fail(502, "Discord didn't take the report. Try again later.");
  let msg = null;
  try { msg = await r.json(); } catch (_e) { msg = null; }
  return deps.json({ code, url: await threadLink(hook, msg, deps) }, 201);
}

function same(a, b) {
  a = String(a); b = String(b);
  let d = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return d === 0;
}

// POST /bugs/code, the SoE2 bot only, with its PATCH_BOT_KEY: {kind} claims the next code for a post made in Discord;
// {kind, floor} raises the counter to the highest code the bot gave before, and claims nothing.
export async function botCode(req, env, deps) {
  const key = env.PATCH_BOT_KEY;
  if (!key || String(key).length < 32) return deps.fail(503, "Report codes aren't set up on the board yet.");
  const t = /^Bearer\s+(\S+)$/i.exec(req.headers.get("authorization") || "");
  if (!t || !same(t[1], key)) return deps.fail(403, "not allowed");
  let b;
  try { b = await deps.readBody(req); } catch (_e) { return deps.fail(400, "bad request"); }
  const kind = String(b?.kind || "");
  if (!Object.hasOwn(KINDS, kind)) return deps.fail(400, "bad request");
  if (!(await deps.allowance(env, "report_bot", "bot", 500))) return deps.fail(429, "too many codes today");
  if (b.floor !== undefined) {
    const n = Math.floor(Number(b.floor));
    if (!(n >= 0 && n < 1e7)) return deps.fail(400, "bad floor");
    return deps.json({ last: await raiseFloor(env, kind, n) });
  }
  return deps.json({ code: await claimCode(env, kind) });
}
