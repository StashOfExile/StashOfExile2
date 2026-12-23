// StashOfExile2 - Money Makers community board (2.30.0). A Cloudflare Worker with a D1 database.
//
// No logins: the first time a player posts, votes or reports, the app joins with a display name (POST /auth/join) and
// keeps the key it gets back. New accounts are limited per internet address per day (JOINS_PER_DAY) so votes can't be
// stuffed. Posts (strats and one-liners in the standard layout - checked with schema.json, written by
// tools/build_strats.py from the app's own rules) are live immediately; enough reports hide one until an admin looks.
// Admins (anyone who entered the ADMIN_KEY secret in the app) hide, delete, ban and promote - promoted posts join the
// Built-in list.
//
// 2.31.0: also the community Mod book (/mods/*): hourly anonymous price summaries and Mod book rules as votes.
//
// 2.85.0 (feedback: "protections ... to only allow author + admin to make edits", "Suggest Edits", "moderation ...
// opt-in community handled ... protections against data poisoning"): every change keeps the old version (History,
// roll back); anyone can Suggest an edit, which the author accepts or declines; changes to a Built-in post (and
// accepted suggestions to one, and suggestions to posts whose author is gone 30 days) wait for reviewers - players
// who opted in with an account at least 14 days old and some activity; APPROVALS of them (or one admin) decide, never
// on their own work. Reports from accounts younger than 7 days don't count towards hiding; a Built-in post is only
// hidden by reviewers or an admin. Every field has limits; names are unique; edits, suggestions, reports, votes and
// admin-key tries have daily limits.
//
// Secrets / vars: ADMIN_KEY, ERRORS_PER_DAY (2.137.0), REPORT_HIDE, POSTS_PER_DAY, JOINS_PER_DAY. Stored per player: a made-up id and the
// display name. Internet addresses are only kept as a hash with the day, to count new accounts.
import RULES from "./schema.json";
import GAMEWORDS from "./gamewords.json";           // 3.3.0: the game's own words the filter lets through
import { RegExpMatcher, englishDataset, englishRecommendedTransformers } from "obscenity";
import { linkCheck, linkOk, linkTextOk, scanProblem, OK as LINK_OK } from "./links.js";   // A34: one link checker
import { linkProblem } from "./fieldrule.js";   // 3.5.0 owner: no links in typed text, URL fields aside
import { groupUnmatched, unmatchedByText, unmatchedKey, unmatchedShown, unmatchedWeek, REVIEW_MIN, REVIEW_DAYS } from "./unmatched.js";   // n20261130zi: the Review list
import USAGE_NAMES from "./usage_names.json";      // Usage Statistics: the page and tool names the app sends
import { addReport as usageAdd, totals as usageTotals, isoWeek } from "./usagestats.js";
import { sendReport, botCode, CODES_TABLE } from "./discordpost.js";   // A82: reports into the Discord forums, B-n and S-n

const DAY = 86400;
const MAX_BODY = 24000;
const SESSION_DAYS = 180;
const NAME = /^[\p{L}\p{N} _.\-]{2,24}$/u;

// 2.86.1 (feedback: "deny inappropriate usernames, especially homophobic, transphobic, racist bigoted names, including
// variants with alternate spellings or misspellings"): the open-source "obscenity" filter's English list (slurs and
// profanity, with look-alike letters, number swaps and repeated letters handled), checked on the name as typed and
// with its spaces / _ . - taken out, plus our own list of hate terms it doesn't cover.
const MATCHER = new RegExpMatcher({ ...englishDataset.build(), ...englishRecommendedTransformers });
const LEET = { 0: "o", 1: "i", 2: "z", 3: "e", 4: "a", 5: "s", 6: "g", 7: "t", 8: "b", 9: "g", "@": "a", "$": "s", "|": "i", "!": "i" };
// (short or common-name words - nazi in Nazir, coon in Raccoon, spic in Spice, pedo in Torpedo, rapist in Therapist,
// Aryan, Lynch - are left out on purpose: they'd refuse real names)
const HATE = ["hitler", "heilhit", "siegheil", "1488", "kkk", "whitepower", "whitepride", "gaschamber", "holohoax",
  "jewrat", "wetback", "gook", "beaner", "raghead", "towelhead", "sandnig", "jigaboo", "porchmonk", "golliwog",
  "zipperhead", "slanteye", "niglet", "nigga", "negroid", "tranny", "trannie", "troon", "shemale", "ladyboy", "faggot",
  "fagot", "lesbo", "dyke", "homo", "paedo", "pedophil", "paedophil", "nonce", "molest", "genocide"];
export function nameProblem(name) {
  const raw = String(name || "").normalize("NFKC");
  const flat = raw.toLowerCase().replace(/[\s_.\-]+/g, "");
  if (MATCHER.hasMatch(raw) || MATCHER.hasMatch(flat)) return "That name isn't allowed - pick another.";
  const plain = [...flat].map((c) => LEET[c] ?? c).join("").replace(/(.)\1+/g, "$1");
  const plain2 = [...flat].map((c) => LEET[c] ?? c).join("");
  const hit = (w) => {                                      // as typed, with number swaps, and with repeats squeezed
    const sq = w.replace(/(.)\1+/g, "$1");
    return flat.includes(w) || plain2.includes(w) || (sq.length >= 4 && plain.includes(sq));
  };
  if (HATE.some(hit)) return "That name isn't allowed - pick another.";
  if (textProblem(raw)) return "That name isn't allowed - pick another.";   // 3.2.1: spaced letters, more words
  return null;
}
// 3.2.0 owner: "block inappropriate words in the form, like usernames" - the same list on Report a bug's and Suggest a
// Feature's title and typed words. Only what the player typed: the app log and screen setup after **App** are left
// alone, since item names and numbers in a log would trip it. A hate term counts as a whole word, or inside a word
// when it is 5 letters or more, so a short one inside an ordinary word is let through.
export const CLEAN_MSG = "Please keep it clean";
// whole words only - each is also part of an ordinary word somewhere
const RUDE_WORDS = ["phuck", "phuk", "fuq", "fuk", "cvnt", "kunt", "jizz", "kys", "spic", "spick", "nazi", "nazis", "tard",
  "wank", "wanker", "fck", "fcuk", "dik", "nigg", "niqqer", "niqqa", "niqqers", "nibba", "nibbas", "nigguh", "niggah",
  "nigor", "nignog", "kyke", "spik", "coon", "coons", "paki", "pakis", "gyppo"];
const HARM = /\b(kill|neck|hang|off)\s*(yo)?u?r\s*self\b(?!-)|\bkys\b|\bgo\s+back\s+to\s+(africa|asia|china|mexico|india|your\s+(own\s+)?country)\b/i;
// hate terms written as two or three words: looked for with the spaces between words taken out
const HATE_PHRASES = ["heilhit", "siegheil", "whitepower", "whitepride", "gaschamber", "slanteye", "porchmonk", "jewrat",
  "towelhead", "killalljews", "killallblacks", "gasthejews"];
// letters spaced out with spaces, dots or dashes: three or more single letters in a row are read as one word as well
const SPACED = /(?<![\p{L}\p{N}])(?:[\p{L}\p{N}@$!|€*][\s._\-*+~]+){2,}[\p{L}\p{N}@$!|€*](?![\p{L}\p{N}])/gu;
// 3.3.0 owner: the filter refused the game's own words - "Strongbox", "Bestial" - so a strat about them could not be
// posted. Those words, made by tools/build_cleanwords.py from the game data, are taken out before the check.
// A spaced run of digits is a number or a version, like 4.5.5.2, never a word.
const ALLOW = GAMEWORDS.allow?.length ? new RegExp("(?<![\\p{L}])(?:" + [...GAMEWORDS.allow].sort((a, b) => b.length - a.length)
  .map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")(?![\\p{L}])", "giu") : null;
export function textProblem(text) {
  let raw = String(text || "").normalize("NFKC");
  if (ALLOW) raw = raw.replace(ALLOW, "\n");
  const joined = raw.replace(SPACED, (m) => { const j = m.replace(/[\s._\-*+~]+/g, ""); return /^\d+$/.test(j) ? m : j; });
  const say = (w) => `${CLEAN_MSG}: reword "${w}" and send again.`;
  if (HARM.test(raw) || HARM.test(joined)) return say(raw.match(HARM)?.[0] || joined.match(HARM)[0]);
  for (const t of joined === raw ? [raw] : [raw, joined]) {
    const all = MATCHER.getAllMatches(t, true);
    if (all.length) return say(t.slice(all[0].startIndex, all[0].endIndex + 1));
  }
  const squashed = [...joined.toLowerCase().replace(/[^\p{L}\p{N}@$|!€]+/gu, "")].map((c) => LEET[c] ?? c).join("");
  const phrase = HATE_PHRASES.find((h) => squashed.includes(h));
  if (phrase) return say(phrase);
  for (const word of joined.toLowerCase().split(/[^\p{L}\p{N}@$|!€]+/u)) {
    if (!word) continue;
    if ((HATE.includes(word) && !/^\d+$/.test(word)) || RUDE_WORDS.includes(word)) return say(word);   // 1488 in a name only: a log or a price can say it
    const plain = [...word].map((c) => LEET[c] ?? c).join("").replace(/€/g, "e");
    const sq = plain.replace(/(.)\1+/g, "$1");
    const sqz = (h) => h.replace(/(.)\1+/g, "$1");
    const bad = HATE.find((h) => plain === h || sq === sqz(h) ||
      (h.length >= 5 && !/^\d+$/.test(h) && (plain.includes(h) || sq.includes(sqz(h))))) ||
      RUDE_WORDS.find((h) => plain === h || sq === sqz(h) || plain === h + "s" || sq === sqz(h) + "s");
    if (bad) return say(word);
  }
  return null;
}
// 3.2.1 owner: "anything that accepts text input and can leave a person's computer" - every typed text in a post.
// Left out: game text and patterns - item mods and bases, a regex, a trade query - and the fields the board sets.
// sources: the strat's URL field, checked by sourceLinkOk and sourceTextOk in validateStrat.
const NOT_TYPED = new Set(["id", "updated", "author", "regex", "query", "patch", "mods", "key_mods", "base", "rarity",
  "kind", "atlas_image", "masters", "atlas_trees", "genesis_tree", "ledger", "category", "type", "tags", "items_raw"]);
export function postProblem(data, key = "") {
  if (NOT_TYPED.has(key) || key === "sources") return null;
  if (typeof data === "string") return typedProblem(data);
  if (Array.isArray(data)) {
    for (const x of data) { const p = postProblem(x, key); if (p) return p; }
    return null;
  }
  if (data && typeof data === "object") {
    for (const [k, v] of Object.entries(data)) { const p = postProblem(v, k); if (p) return p; }
  }
  return null;
}
// 3.5.0 owner, 9 Dec: every field is a URL field or a no-links field. Typed text gets both checks; a URL field gets
// its own link check instead.
export function typedProblem(text) {
  return linkProblem(text) || textProblem(text);
}
const typedPart = (body) => String(body || "").split("\n\n**App**")[0];
const APPROVALS = 2, REVIEWER_DAYS = 14, REPORTER_DAYS = 7, AWAY_DAYS = 30;
const PER_DAY = { edit: 30, suggest: 10, report: 20, vote: 200, admin_key: 5, admin_key_ip: 20, review: 100 };
const MAX_MONEY = 100000, MAX_LINES = 60, MAX_LINE = 500;
const TEXT_MAX = { name: 80, summary: 300, patch: 20, regex: 250, author: 40, type: 60, category: 60 };
const ITEM_KINDS = ["tablet", "waystone", "fragment", "other", "item"];   // 3.4.1: fragments
const LEDGER_FIELDS = ["runs", "minutes", "cost_per_run_div", "loot_per_run_div", "profit_per_run_div", "div_per_hour"];
const TAG_OK = /^[A-Za-z0-9][A-Za-z0-9 '&+\-]{1,39}$/;     // a Content tag the shared file added after this deploy

// ------------------------------------------------------------------ the standard layout (same rules as the app)
// (cut first: the regexes never see more than 200 characters, so a long name can't slow them down)
const slug = (t) => String(t).slice(0, 200).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "strat";

function amountProblems(d) {
  if (d === undefined || d === null) return [];
  if (typeof d !== "object" || Array.isArray(d)) return ["must be an object"];
  const out = [];
  if (!RULES.units.includes(d.unit ?? "div")) out.push(`unit must be one of ${RULES.units.join(", ")}`);
  for (const k of ["low", "high", "amount"]) {
    if (k in d && d[k] !== null && typeof d[k] !== "number") out.push(`${k} must be a number`);
    else if (typeof d[k] === "number" && !(isFinite(d[k]) && Math.abs(d[k]) <= MAX_MONEY)) out.push(`${k} must be within ±${MAX_MONEY}`);
  }
  if (typeof d.low === "number" && typeof d.high === "number" && d.low > d.high) out.push("low is bigger than high");
  return out;
}

// The nodes a strat takes on each mechanic Atlas tree: the game's node ids as short digit strings, no repeats.
const ATLAS_TREES = ["ritual", "delirium", "breach", "abyss", "expedition", "temple"];
const ATLAS_TREE_MAX = 60;
export function atlasTreesOk(t) {
  return !!t && typeof t === "object" && !Array.isArray(t) && Object.entries(t).every(([k, v]) =>
    ATLAS_TREES.includes(k) && Array.isArray(v) && v.length <= ATLAS_TREE_MAX && new Set(v).size === v.length &&
    v.every((x) => typeof x === "string" && /^[0-9]{1,6}$/.test(x)));
}
// end atlasTreesOk

// The nodes a Breach strat takes on the Genesis Tree: one list of the game's node ids, checked as atlas_trees' lists.
const GENESIS_MAX = 250;
export function genesisTreeOk(v) {
  return Array.isArray(v) && v.length <= GENESIS_MAX && new Set(v).size === v.length &&
    v.every((x) => typeof x === "string" && /^[0-9]{1,6}$/.test(x));
}
// end genesisTreeOk

// A strat's source links: the "source" field's rules in links.js, one list with the app's in linkallow.js.
export const sourceLinkOk = (url) => linkOk(url, "source");
export const sourceTextOk = (text) => linkTextOk(text, "source");
// end sourceLinkOk

export function validateStrat(s) {
  if (!s || typeof s !== "object" || Array.isArray(s)) return ["a strat must be an object"];
  const out = RULES.required.filter((k) => s[k] === undefined || s[k] === null || s[k] === "" ||
    (Array.isArray(s[k]) && !s[k].length)).map((k) => `missing "${k}"`);
  if (s.id && s.id !== slug(s.id)) out.push("id: lower-case letters, digits and dashes only");
  if (s.category && !(s.category in RULES.taxonomy)) out.push(`category must be one of ${Object.keys(RULES.taxonomy).join(", ")}`);
  else if (s.type && !RULES.taxonomy[s.category].includes(s.type)) out.push(`type for ${s.category} must be one of ${RULES.taxonomy[s.category].join(", ")}`);
  const t = s.thoughts_per_click;
  if (t !== undefined && !(Number.isInteger(t) && t >= 1 && t <= 5)) out.push("thoughts_per_click must be 1-5");
  if (s.clicks_per_hour !== undefined && !RULES.clicks.includes(s.clicks_per_hour)) out.push(`clicks_per_hour must be one of ${RULES.clicks.join(", ")}`);
  if (s.updated && !/^\d{4}-\d{2}-\d{2}$/.test(String(s.updated))) out.push("updated must be YYYY-MM-DD");
  else if (s.updated && Date.parse(s.updated) > Date.now() + 2 * DAY * 1000) out.push("updated is in the future");
  for (const [k, n] of Object.entries(TEXT_MAX)) if (typeof s[k] === "string" && s[k].length > n) out.push(`${k}: ${n} characters at most`);
  for (const k of RULES.lists) {
    const v = s[k];
    if (v !== undefined && (!Array.isArray(v) || !v.every((x) => typeof x === "string"))) out.push(`${k} must be a list of text lines`);
    else if (Array.isArray(v) && (v.length > MAX_LINES || v.some((x) => x.length > MAX_LINE)))
      out.push(`${k}: ${MAX_LINES} lines of ${MAX_LINE} characters at most`);
  }
  if (Array.isArray(s.tags)) for (const x of s.tags) if (!RULES.tags.includes(x) && !TAG_OK.test(String(x))) out.push(`tags: "${x}" is not in the tag list`);
  if (s.items !== undefined) {
    const it = s.items;
    const okItem = (x) => x && typeof x === "object" && !Array.isArray(x) && typeof x.base === "string" && x.base && x.base.length <= 80 &&
      (x.name === undefined || (typeof x.name === "string" && x.name.length <= 80)) &&
      (x.kind === undefined || ITEM_KINDS.includes(x.kind)) &&
      (x.count === undefined || (Number.isInteger(x.count) && x.count >= 1 && x.count <= 1000)) &&
      (x.lasts === undefined || (Number.isInteger(x.lasts) && x.lasts >= 1 && x.lasts <= 100)) &&
      (x.key_mods === undefined || (Array.isArray(x.key_mods) && x.key_mods.length <= 12 && x.key_mods.every((m) => typeof m === "string" && m.length <= 200))) &&
      (x.mods === undefined || (Array.isArray(x.mods) && x.mods.length <= 20 && x.mods.every((m) => typeof m === "string" && m.length <= 200))) &&
      (x.rarity === undefined || (typeof x.rarity === "string" && x.rarity.length <= 20)) &&
      (x.est === undefined || amountProblems(x.est).length === 0) &&       // 3.4.1: the author's price for one
      Object.keys(x).every((k) => ["kind", "base", "name", "count", "lasts", "key_mods", "mods", "rarity", "est"].includes(k));
    if (!Array.isArray(it) || it.length > 30 || !it.every(okItem))
      out.push('items must be up to 30 of {"kind", "base", "name", "count" 1-1000, "lasts" 1-100, "key_mods", "mods", "rarity", "est"}');
  }
  // 3.0.6: the league it was made in, and its Atlas master (one, with up to RULES.master_picks of its choices)
  if (s.league !== undefined && !(typeof s.league === "string" && s.league.trim() && s.league.length <= 60))
    out.push("league: a league name, 60 characters at most");
  if (s.masters !== undefined) {
    const ms = s.masters, M = RULES.masters || {}, old = RULES.masters_old || {};
    const ok = ms && typeof ms === "object" && !Array.isArray(ms) && Object.keys(ms).length <= 1 && Object.entries(ms).every(([k, v]) =>
      k in M && Array.isArray(v) && v.length <= (RULES.master_picks || 4) && new Set(v).size === v.length &&
      v.every((x) => M[k].includes(x) || (old[k] || []).includes(x)));
    if (!ok) out.push(`masters must be one master with up to ${RULES.master_picks || 4} of its choices`);
  }
  if (s.atlas_trees !== undefined && !atlasTreesOk(s.atlas_trees))
    out.push(`atlas_trees must be {tree: [node id, ...]}, up to ${ATLAS_TREE_MAX} ids a tree, for ` + ATLAS_TREES.join(", "));
  if (s.genesis_tree !== undefined && !genesisTreeOk(s.genesis_tree))
    out.push(`genesis_tree must be [node id, ...], up to ${GENESIS_MAX} ids`);
  if (s.ledger !== undefined) {
    const lg = s.ledger;
    if (!lg || typeof lg !== "object" || Array.isArray(lg) || !Object.entries(lg).every(([k, v]) =>
      LEDGER_FIELDS.includes(k) && typeof v === "number" && isFinite(v) && Math.abs(v) <= 1e6 && (k !== "runs" || (Number.isInteger(v) && v >= 0))))
      out.push("ledger must be numbers: " + LEDGER_FIELDS.join(", "));
  }
  for (const k of ["est_profit", "est_cost"]) for (const p of amountProblems(s[k])) out.push(`${k}: ${p}`);
  const wt = s.waystone_tiers;
  if (wt !== undefined) {
    const ok = wt && Number.isInteger(wt.min) && Number.isInteger(wt.max) && wt.min >= 1 && wt.max <= 16 && wt.min <= wt.max;
    if (!ok) out.push('waystone_tiers must be {"min": 1-16, "max": 1-16} with min <= max');
  }
  if (s.sources !== undefined && (!Array.isArray(s.sources) || s.sources.length > 10 || !s.sources.every((x) => x && typeof x.url === "string" &&
    sourceLinkOk(x.url) && x.url.length <= 300 && String(x.title ?? "").length <= 120 && sourceTextOk(String(x.title ?? "")))))
    out.push("sources must be a list of {\"title\", \"url\"} with https links from known Path of Exile sites or YouTube");
  const unknown = Object.keys(s).filter((k) => !RULES.order.includes(k));
  if (unknown.length) out.push("unknown field(s): " + unknown.sort().join(", "));
  return out;
}

export function validateOne(o) {
  if (!o || typeof o !== "object" || Array.isArray(o)) return ["must be an object"];
  const out = ["text"].filter((k) => !o[k]).map((k) => `missing "${k}"`);
  if (String(o.text ?? "").length > 300) out.push("text: keep it to one line (300 characters at most)");
  for (const x of o.tags ?? []) if (!RULES.tags.includes(x)) out.push(`tags: "${x}" is not in the tag list`);
  if (o.category && !(o.category in RULES.taxonomy)) out.push("category is not in the list");
  else if (o.type && !(RULES.taxonomy[o.category] ?? []).includes(o.type)) out.push("type does not belong to that category");
  const unknown = Object.keys(o).filter((k) => !RULES.one_order.includes(k));
  if (unknown.length) out.push("unknown field(s): " + unknown.sort().join(", "));
  return out;
}

// 2.132.6: shared Regex favorites and trade-site Favorites (feedback: "allow people to publish their regex to the
// database, as well as favorites from the trade site section")
export const KINDS = ["strat", "one", "regex", "trade"];
export const REGEX_FOR = ["tablet", "waystone", "relic", "jewel", "gear"];
const REGEX_ORDER = ["id", "name", "for", "search", "state", "author", "updated", "tags"];
const TRADE_ORDER = ["id", "name", "item", "query", "sort", "author", "updated", "tags"];
const tagsOk = (o, out) => { for (const x of o.tags ?? []) if (!RULES.tags.includes(x)) out.push(`tags: "${x}" is not in the tag list`); };
const unknownOk = (o, order, out) => {
  const unknown = Object.keys(o).filter((k) => !order.includes(k));
  if (unknown.length) out.push("unknown field(s): " + unknown.sort().join(", "));
};

export function validateRegex(o) {
  if (!o || typeof o !== "object" || Array.isArray(o)) return ["must be an object"];
  const out = ["name", "for", "search"].filter((k) => !o[k]).map((k) => `missing "${k}"`);
  if (String(o.name ?? "").length > 60) out.push("name: 60 characters at most");
  if (o.for && !REGEX_FOR.includes(o.for)) out.push("for: not a kind of item");
  if (String(o.search ?? "").length > 250) out.push("search: 250 characters at most (the game's limit)");
  if (o.state !== undefined && (typeof o.state !== "object" || JSON.stringify(o.state).length > 4000)) out.push("state: too big");
  tagsOk(o, out);
  unknownOk(o, REGEX_ORDER, out);
  return out;
}

// a trade search keeps only its filters - never an account (the seller filter is dropped)
export function cleanTradeQuery(q) {
  if (!q || typeof q !== "object" || Array.isArray(q)) return null;
  const c = JSON.parse(JSON.stringify(q));
  delete c.status;
  const tf = c?.filters?.trade_filters?.filters;
  if (tf) { delete tf.account; delete tf.seller; }
  return c;
}

export function validateTrade(o) {
  if (!o || typeof o !== "object" || Array.isArray(o)) return ["must be an object"];
  const out = ["name", "query"].filter((k) => !o[k]).map((k) => `missing "${k}"`);
  if (String(o.name ?? "").length > 60) out.push("name: 60 characters at most");
  if (String(o.item ?? "").length > 80) out.push("item: 80 characters at most");
  if (o.query !== undefined && (typeof o.query !== "object" || JSON.stringify(o.query).length > 6000)) out.push("query: too big");
  if (o.sort !== undefined && (typeof o.sort !== "object" || JSON.stringify(o.sort).length > 200)) out.push("sort: too big");
  tagsOk(o, out);
  unknownOk(o, TRADE_ORDER, out);
  return out;
}

const tidy = (o, order) => Object.fromEntries(order.filter((k) => o[k] !== undefined && o[k] !== null && o[k] !== "" &&
  !(Array.isArray(o[k]) && !o[k].length)).map((k) => [k, o[k]]));

// ------------------------------------------------------------------ helpers
const now = () => Math.floor(Date.now() / 1000);
const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store",
    "x-content-type-options": "nosniff" },
});
const fail = (status, error) => json({ error }, status);
const page = (title, text) => new Response(`<!doctype html><meta charset="utf-8"><title>${title}</title>
<body style="font-family:Segoe UI,sans-serif;background:#0f1a2c;color:#e8eefc;display:grid;place-items:center;height:90vh">
<div style="text-align:center"><h2>${title}</h2><p>${text}</p></div></body>`, { headers: { "content-type": "text/html; charset=utf-8" } });

async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
// 2.89.3: an internet address is never stored. What is kept (for daily limits) is a KEYED hash of it with the day and
// what it's for: HMAC-SHA256 with the IP_PEPPER secret (or, until that is set, a random key kept in the database) - a
// leaked table alone can't be turned back into addresses, and every row is gone the next day.
async function metaGet(env, k) {
  const row = await env.DB.prepare("SELECT v FROM meta WHERE k = ?").bind(k).first();
  return row ? row.v : null;
}
async function metaSet(env, k, v) {
  await env.DB.prepare("INSERT INTO meta (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, String(v)).run();
}
async function ipKey(req, env, purpose, period = today()) {
  let pepper = env.IP_PEPPER;
  if (!pepper) {
    pepper = await metaGet(env, "pepper");
    if (!pepper) { pepper = randomHex(32); await metaSet(env, "pepper", pepper); }
  }
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(String(pepper)), { name: "HMAC", hash: "SHA-256" },
    false, ["sign"]);
  const ip = req.headers.get("cf-connecting-ip") || "local";
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(`${ip}|${purpose}|${period}`));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// 2.89.3: once a day - yesterday's limits, expired sessions, and pictures no post uses any more go
// Free plan (owner 2026-11-30): the day it last ran is kept in the isolate too, so a request reads meta once a day.
let sweptDay = "";
async function housekeeping(env) {
  const day = today();
  if (sweptDay === day) return;
  if ((await metaGet(env, "swept")) === day) { sweptDay = day; return; }
  await metaSet(env, "swept", day);
  sweptDay = day;
  await env.DB.batch([
    // "day < ?" and "ok IN (0, 1)": the forms the limits_day and usage_pings_last indexes answer, so the daily delete
    // reads the rows that go, not the whole table (test/freeplan.test.mjs)
    env.DB.prepare("DELETE FROM limits WHERE day < ?").bind(day),
    env.DB.prepare("DELETE FROM joins WHERE day <> ?").bind(day),
    env.DB.prepare("DELETE FROM bug_limits WHERE day <> ?").bind(day),
    env.DB.prepare("DELETE FROM sessions WHERE expires < ?").bind(now()),
    env.DB.prepare("DELETE FROM app_error_installs WHERE last < ?").bind(now() - 30 * 86400),     // 2.137.0
    env.DB.prepare("DELETE FROM usage_pings WHERE ok IN (0, 1) AND last < ?").bind(now() - 30 * 86400),   // was on every ping
    env.DB.prepare("DELETE FROM usage_week_ips WHERE at < ?").bind(now() - 8 * 86400),   // Usage Statistics: IP_DAYS
    env.DB.prepare("DELETE FROM downloads WHERE day < date('now', ?)").bind(`-${DOWNLOAD_DAYS} days`),     // 3.3.0
    env.DB.prepare("DELETE FROM data_reports WHERE status IN ('fixed', 'dismissed') AND done_at < ?").bind(now() - REPORT_KEEP),
    // 2.137.0: a flood of made-up errors can't fill the database - the newest 5,000 kinds stay
    env.DB.prepare("DELETE FROM app_errors WHERE sig NOT IN (SELECT sig FROM app_errors ORDER BY last DESC LIMIT 5000)"),
    env.DB.prepare(`DELETE FROM images WHERE created < ? AND NOT EXISTS (SELECT 1 FROM posts p WHERE instr(p.data, '"b:' || images.key || '"') > 0)
      AND NOT EXISTS (SELECT 1 FROM revisions r WHERE instr(r.data, '"b:' || images.key || '"') > 0)`).bind(now() - 3600),
  ]);
}

// Free plan (owner 2026-11-30): answers every app asks for, kept in Cloudflare's cache for a few minutes, so a busy hour
// reads the database once per data centre instead of once per app. Only 200 answers are kept.
// Free plan (owner 2026-11-30): a shared answer is worked out at most once per `secs` and kept in one row, so each
// app's ask reads one row, not every share or vote. The first ask after it is old works it out again.
async function snapshot(env, key, secs, make) {
  const row = await env.DB.prepare("SELECT v, at FROM snapshots WHERE k = ?").bind(key).first();
  if (row && now() - row.at < secs) {
    return new Response(row.v, { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store",
      "x-content-type-options": "nosniff" } });
  }
  const res = await make();
  if (res.status !== 200) return res;
  const v = await res.clone().text();
  if (v.length < 900000) {
    await env.DB.prepare("INSERT INTO snapshots (k, v, at) VALUES (?, ?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v, at = excluded.at")
      .bind(key, v, now()).run();
  }
  return res;
}
async function uncache(key) {
  try { await caches.default.delete(new Request("https://cache.soe2-board/" + key.replace(/^\//, ""))); } catch (_e) { /* expires on its own */ }
}
// The key is the path (and league) alone, never the caller: use it only for answers that are the same for everyone.
const CACHE_SECS = 600;
async function cached(key, secs, make) {
  let cache = null;
  try { cache = caches.default; } catch (_e) { /* no cache here (tests): answer straight */ }
  const k = new Request("https://cache.soe2-board/" + key.replace(/^\//, ""));
  if (cache) {
    const hit = await cache.match(k);
    if (hit) {                                   // the app gets the headers a fresh answer has
      const out = new Response(hit.body, hit);
      out.headers.set("Cache-Control", "no-store");
      return out;
    }
  }
  const res = await make();
  if (cache && res.status === 200) {
    const keep = new Response(res.clone().body, res);
    keep.headers.set("Cache-Control", `public, max-age=${secs}`);
    try { await cache.put(k, keep); } catch (_e) { /* answer anyway */ }
  }
  return res;
}

const randomHex = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((b) => b.toString(16).padStart(2, "0")).join("");
function sameText(a, b) {                  // constant-time compare for the admin key
  a = String(a); b = String(b);
  let d = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return d === 0;
}

// 2.85.0: new columns and tables on an existing database (each statement fails harmlessly once it's done)
let migrated = false;
const MIGRATIONS = [
  // 3.3.0 owner: players report a wrong or missing line on a Codex page; admins review, and Hide reaches every app
  `CREATE TABLE IF NOT EXISTS data_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, page TEXT NOT NULL, ref TEXT NOT NULL,
    kind TEXT NOT NULL, item TEXT NOT NULL DEFAULT '', line TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    version TEXT NOT NULL DEFAULT '', n INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'open',
    at INTEGER NOT NULL, done_at INTEGER NOT NULL DEFAULT 0, UNIQUE (page, ref, kind))`,
  // 3.3.0: the Calendar's events. Posted by admins only; a draft is one the board suggested and no admin approved yet
  `CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT NOT NULL,
    start INTEGER NOT NULL, end INTEGER NOT NULL DEFAULT 0, link TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'live', source TEXT NOT NULL DEFAULT '', by_id TEXT NOT NULL DEFAULT '',
    at INTEGER NOT NULL DEFAULT 0)`,
  // 3.3.0: how often the shared data is downloaded: a count per day, kind and app version, nothing about who
  `CREATE TABLE IF NOT EXISTS downloads (day TEXT NOT NULL, what TEXT NOT NULL, v TEXT NOT NULL DEFAULT '',
    n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, what, v))`,
  // UI overhaul: the anonymous usage count - a hashed random id per install and when it was last seen, nothing else
  "CREATE TABLE IF NOT EXISTS usage_pings (pid TEXT PRIMARY KEY, last INTEGER NOT NULL)",
  // 3.3.0: only versions that ask first are counted (3.1 and newer); rows from before stay out of the counts
  "ALTER TABLE usage_pings ADD COLUMN ok INTEGER NOT NULL DEFAULT 0",
  "ALTER TABLE users ADD COLUMN reviewer INTEGER NOT NULL DEFAULT 0",     // 1 = reviews; -1 = an admin took it away
  "ALTER TABLE users ADD COLUMN last_seen INTEGER NOT NULL DEFAULT 0",
  "ALTER TABLE posts ADD COLUMN based_on INTEGER",
  "ALTER TABLE users ADD COLUMN renamed INTEGER NOT NULL DEFAULT 0",       // last name change (once every 7 days)
  "ALTER TABLE users ADD COLUMN name_reset INTEGER NOT NULL DEFAULT 0",    // 2.86.1: the filter reset the name                         // a copy of another post (credited)
  `CREATE TABLE IF NOT EXISTS revisions (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL,
    author_id TEXT NOT NULL, data TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
    created INTEGER NOT NULL, decided INTEGER, decided_by TEXT, why TEXT)`,
  "CREATE INDEX IF NOT EXISTS revisions_post ON revisions (post_id, status)",
  `CREATE TABLE IF NOT EXISTS reviews (target TEXT NOT NULL, user_id TEXT NOT NULL, vote TEXT NOT NULL,
    created INTEGER NOT NULL, PRIMARY KEY (target, user_id))`,
  "CREATE TABLE IF NOT EXISTS limits (key TEXT PRIMARY KEY, n INTEGER NOT NULL, day TEXT NOT NULL)",
  "CREATE INDEX IF NOT EXISTS limits_day ON limits (day)",                       // Free plan: the daily delete
  "CREATE INDEX IF NOT EXISTS usage_pings_last ON usage_pings (ok, last)",       // Free plan: the counts and the daily delete
  "CREATE TABLE IF NOT EXISTS snapshots (k TEXT PRIMARY KEY, v TEXT NOT NULL, at INTEGER NOT NULL)",   // Free plan: see snapshot()
  // 2.86.0: global leaderboards (3.0.6: up to 10 rows per account / board / key / league / class - its fastest runs;
  // a table made before 3.0.6 has UNIQUE (user_id, cat, key, league, cls): lbMulti() rebuilds it, see below)
  `CREATE TABLE IF NOT EXISTS lb (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, cat TEXT NOT NULL,
    key TEXT NOT NULL, league TEXT NOT NULL, cls TEXT NOT NULL DEFAULT '', secs REAL NOT NULL, level INTEGER NOT NULL DEFAULT 0,
    deaths INTEGER NOT NULL DEFAULT 0, at INTEGER NOT NULL, sent INTEGER NOT NULL, reports INTEGER NOT NULL DEFAULT 0,
    hidden INTEGER NOT NULL DEFAULT 0, UNIQUE (user_id, cat, key, league, cls, secs, at))`,
  "CREATE INDEX IF NOT EXISTS lb_board ON lb (cat, key, league, hidden, secs)",
  // 2.87.0: Simulacrum of Delusion is a pinnacle fight (2.86.0 filed it under Trials) - a time already sent moves
  // (unless the same player already has one under Bosses: then the faster stays and the Trials copy goes)
  "UPDATE OR IGNORE lb SET cat = 'boss' WHERE cat = 'trial' AND key = 'Simulacrum of Delusion'",
  "DELETE FROM lb WHERE cat = 'trial' AND key = 'Simulacrum of Delusion'",
  `CREATE TABLE IF NOT EXISTS lb_reports (lb_id INTEGER NOT NULL, user_id TEXT NOT NULL, reason TEXT, created INTEGER NOT NULL,
    PRIMARY KEY (lb_id, user_id))`,
  // 2.89.3: privacy - a key table for the server's own secrets / markers; pictures get unguessable keys; leaderboard
  // times keep only the day (not the second you played); admin rights are tied to the admin key they came from
  "CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)",
  "ALTER TABLE images ADD COLUMN key TEXT",
  "UPDATE images SET key = lower(hex(randomblob(16))) WHERE key IS NULL",
  "CREATE UNIQUE INDEX IF NOT EXISTS images_key ON images (key)",
  "UPDATE lb SET at = (at / 86400) * 86400 WHERE at % 86400 <> 0",
  "ALTER TABLE users ADD COLUMN admin_key TEXT NOT NULL DEFAULT ''",
  // 2.118.0: rep is gone - its table and the two account columns it used (rep_hidden, cid_link: an install's link to a
  // name, only there to count ratings toward rep) are deleted. (2.95.0 made them; nothing reads them any more.)
  "DROP TABLE IF EXISTS rep",
  "ALTER TABLE users DROP COLUMN rep_hidden",
  "ALTER TABLE users DROP COLUMN cid_link",
  // 2.137.0: Error reports (opt-in, its own switch) - one row per kind of error, counted; which installs saw it only
  // as a hashed install id (for "how many installs"), kept 30 days
  `CREATE TABLE IF NOT EXISTS app_errors (sig TEXT PRIMARY KEY, kind TEXT NOT NULL, place TEXT NOT NULL,
    etype TEXT NOT NULL DEFAULT '', frames TEXT NOT NULL DEFAULT '', msg TEXT NOT NULL DEFAULT '', first_v TEXT NOT NULL,
    last_v TEXT NOT NULL, os TEXT NOT NULL DEFAULT '', first INTEGER NOT NULL, last INTEGER NOT NULL, n INTEGER NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS app_error_installs (sig TEXT NOT NULL, cid TEXT NOT NULL, last INTEGER NOT NULL,
    PRIMARY KEY (sig, cid))`,
  // owner 2026-11-30: an install's own secret (hashed), so only that install can make the board forget it
  "CREATE TABLE IF NOT EXISTS install_keys (cid TEXT PRIMARY KEY, key TEXT NOT NULL, at INTEGER NOT NULL)",
  // 3.4.1 owner (compliance): no pooled prices from trade-site searches - the board would be redistributing a dataset
  // built from GGG's website (Terms of Use 7.1, 7.6). The price tables go, with everything in them.
  "DROP TABLE IF EXISTS mod_shares", "DROP TABLE IF EXISTS base_shares", "DROP TABLE IF EXISTS gem_shares",
  "DROP TABLE IF EXISTS mod_prices", "DROP TABLE IF EXISTS base_prices", "DROP TABLE IF EXISTS gem_prices",
  "DELETE FROM snapshots WHERE k LIKE '/mods/stats%' OR k LIKE '/gems%'",
  // 3.4.1 owner (compliance): no strat pictures - a screenshot can show players' names and game art. Every stored
  // picture goes, and no post or version names one any more.
  "DELETE FROM images",
  "UPDATE posts SET data = json_remove(data, '$.atlas_image') WHERE json_extract(data, '$.atlas_image') IS NOT NULL",
  "UPDATE revisions SET data = json_remove(data, '$.atlas_image') WHERE json_extract(data, '$.atlas_image') IS NOT NULL",
  "DELETE FROM snapshots WHERE k = '/official'",
  "DELETE FROM meta WHERE k = 'patch_feed'",                    // 3.4.1: the forum address nothing reads any more
  // n20261130zj, d66 A: unmatched mod lines an admin marked resolved; the line's key and when, nothing about who
  "CREATE TABLE IF NOT EXISTS unmatched_resolved (key TEXT PRIMARY KEY, at INTEGER NOT NULL)",
  // Usage Statistics, owner 14 Dec 2026: a week's totals per page and tool, no ID; and the hashed internet addresses
  // that sent a report this week, kept 8 days only, for one report per address per week
  `CREATE TABLE IF NOT EXISTS usage_totals (week TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
    total INTEGER NOT NULL, installs INTEGER NOT NULL, PRIMARY KEY (week, kind, name))`,
  "CREATE TABLE IF NOT EXISTS usage_week_ips (key TEXT PRIMARY KEY, at INTEGER NOT NULL)",
  // A82, owner 22 Dec 2026: the one counter per letter for B-n and S-n report codes
  CODES_TABLE,
];
// Free plan: a database stamped with this list's signature needs none of it again, so a cold start reads one meta row
// instead of running every statement (some scan a whole table) and the once-only checks. A statement that fails for
// any reason other than "already there" leaves the stamp unset, so the next cold start tries again.
const ALREADY = /duplicate column|already exists/i, DROPPED = /no such column/i;
const alreadyDone = (sql, e) => { const why = String(e?.message ?? e); return ALREADY.test(why) || (/DROP COLUMN/.test(sql) && DROPPED.test(why)); };
async function migrate(env) {
  if (migrated) return;
  const sig = `${MIGRATIONS.length}:${(await sha256(MIGRATIONS.join("\n"))).slice(0, 16)}`;
  try {
    if ((await metaGet(env, "schema_sig")) === sig) { migrated = true; return; }
  } catch (_e) { /* a new database: no meta table yet */ }
  let clean = true;
  for (const sql of MIGRATIONS) {
    try { await env.DB.prepare(sql).run(); } catch (e) { if (!alreadyDone(sql, e)) clean = false; }
  }
  try { await imageKeys(env); } catch (_e) { /* next time */ clean = false; }
  try { await lbMulti(env); } catch (_e) { /* next time (migrated stays false below) */ migrated = false; return; }
  migrated = true;
  if (clean) { try { await metaSet(env, "schema_sig", sig); } catch (_e) { /* next cold start */ } }
}



// 3.0.6, once: leaderboard times - up to 10 per account / board / key / league / class instead of one. SQLite can't drop a
// UNIQUE constraint, so an old table (UNIQUE ... cls) is copied into a new one (UNIQUE ... cls, secs, at) in one
// batch (D1 runs a batch as one transaction: all or nothing). Every row keeps its id - reports (lb_reports) and
// reviews still point at it. A database that already has the new table (a new one, or done before) is left alone.
async function lbMulti(env) {
  const t = await env.DB.prepare("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'lb'").first();
  if (!t || !/UNIQUE\s*\(\s*user_id\s*,\s*cat\s*,\s*key\s*,\s*league\s*,\s*cls\s*\)/i.test(t.sql)) return;
  await env.DB.batch([
    env.DB.prepare("DROP TABLE IF EXISTS lb_v2"),
    env.DB.prepare(`CREATE TABLE lb_v2 (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, cat TEXT NOT NULL,
      key TEXT NOT NULL, league TEXT NOT NULL, cls TEXT NOT NULL DEFAULT '', secs REAL NOT NULL, level INTEGER NOT NULL DEFAULT 0,
      deaths INTEGER NOT NULL DEFAULT 0, at INTEGER NOT NULL, sent INTEGER NOT NULL, reports INTEGER NOT NULL DEFAULT 0,
      hidden INTEGER NOT NULL DEFAULT 0, UNIQUE (user_id, cat, key, league, cls, secs, at))`),
    env.DB.prepare(`INSERT INTO lb_v2 (id, user_id, cat, key, league, cls, secs, level, deaths, at, sent, reports, hidden)
      SELECT id, user_id, cat, key, league, cls, secs, level, deaths, at, sent, reports, hidden FROM lb`),
    env.DB.prepare("DROP TABLE lb"),
    env.DB.prepare("ALTER TABLE lb_v2 RENAME TO lb"),
    env.DB.prepare("CREATE INDEX IF NOT EXISTS lb_board ON lb (cat, key, league, hidden, secs)"),
  ]);
}

// 2.89.3, once: posts and versions that named a picture by its old counting number ("b:12") name it by its key
async function imageKeys(env) {
  if (await metaGet(env, "image_keys")) return;
  const rows = await env.DB.prepare("SELECT id, key FROM images").all();
  for (const r of rows.results) {
    const from = `"b:${r.id}"`, to = `"b:${r.key}"`;
    await env.DB.batch([
      env.DB.prepare("UPDATE posts SET data = replace(data, ?1, ?2) WHERE instr(data, ?1) > 0").bind(from, to),
      env.DB.prepare("UPDATE revisions SET data = replace(data, ?1, ?2) WHERE instr(data, ?1) > 0").bind(from, to),
    ]);
  }
  await metaSet(env, "image_keys", "1");
}

const today = () => new Date().toISOString().slice(0, 10);
// a daily allowance: false when `who` already did `what` `max` times today
async function allowance(env, what, whoId, max, count = true) {
  // The day is part of the key, so an older row never counts toward today, whether or not housekeeping removed it yet.
  const day = today(), key = await sha256(`${what}|${whoId}|${day}`);
  const row = await env.DB.prepare("SELECT n FROM limits WHERE key = ?").bind(key).first();
  if (row && row.n >= max) return false;
  if (count) await env.DB.prepare("INSERT INTO limits (key, n, day) VALUES (?, 1, ?) ON CONFLICT(key) DO UPDATE SET n = n + 1").bind(key, day).run();
  return true;
}
const limitFor = (env, what) => Number(env[`${what.toUpperCase()}_PER_DAY`] || PER_DAY[what]);

async function who(req, env) {
  const m = /^Bearer\s+([a-f0-9]{64})$/i.exec(req.headers.get("authorization") || "");
  if (!m) return null;
  const row = await env.DB.prepare(
    `SELECT u.id, u.name, u.admin, u.admin_key, u.banned, u.reviewer, u.last_seen, u.created, u.renamed, u.name_reset
     FROM sessions s JOIN users u ON u.id = s.user_id
     WHERE s.hash = ? AND s.expires > ?`,
  ).bind(await sha256(m[1]), now()).first();
  if (!row) return null;
  if (now() - (row.last_seen || 0) > 3600) await env.DB.prepare("UPDATE users SET last_seen = ? WHERE id = ?").bind(now(), row.id).run();
  if (nameProblem(row.name)) {                                  // 2.86.1: a name from before the filter: reset it
    row.name = await resetName(env, row.id);
    row.renamed = 0;
    row.name_reset = 1;
  }
  // 2.89.3: admin only while the server's ADMIN_KEY is the one it was granted with - a new key takes it away from everyone
  const admin = !!row.admin && !!env.ADMIN_KEY && row.admin_key === (await sha256("admin|" + env.ADMIN_KEY)).slice(0, 16);
  delete row.admin_key;
  return { ...row, admin, banned: !!row.banned, reviewer: row.reviewer === 1 && !row.banned, reviewer_state: row.reviewer };
}

// can this account opt in as a reviewer? (14 days old, and a post or 10 upvotes given; not banned / taken away)
async function reviewerCheck(env, me) {
  if (me.banned) return "This account can't review.";
  if (me.reviewer_state === -1) return "An admin took reviewing away from this account.";
  const days = Number(env.REVIEWER_DAYS ?? REVIEWER_DAYS);
  if (now() - me.created < days * DAY) return `Accounts can review once they're ${days} days old.`;
  const posts = (await env.DB.prepare("SELECT COUNT(*) AS n FROM posts WHERE author_id = ? AND hidden = 0").bind(me.id).first()).n;
  const votes = (await env.DB.prepare("SELECT COUNT(*) AS n FROM votes WHERE user_id = ?").bind(me.id).first()).n;
  if (posts < 1 && votes < 10) return "Post a strat or upvote 10 first - then you can review.";
  return null;
}
const canReview = (me) => !!me && !me.banned && (me.admin || me.reviewer === true || me.reviewer === 1);
const userOut = (me) => ({ id: me.id, name: me.name, admin: !!me.admin, reviewer: me.reviewer === true || me.reviewer === 1,
  next_rename: me.renamed ? me.renamed + 7 * DAY : 0, name_reset: !!me.name_reset });

async function readBody(req) {
  const text = await req.text();
  if (text.length > MAX_BODY) throw new Error("too big");
  return text ? JSON.parse(text) : {};
}

function present(row, me) {
  return {
    id: row.id, kind: row.kind, data: { ...JSON.parse(row.data), author: row.author_name }, score: row.score, created: row.created,
    updated: row.updated, promoted: !!row.promoted, hidden: !!row.hidden,
    reports: canReview(me) ? row.reports : undefined,
    // 2.89.3: account ids only for admins (they ban); the name is always today's (a rename reaches old posts)
    author: { id: me?.admin ? row.author_id : undefined, name: row.author_name }, voted: !!row.voted,
    mine: !!me && me.id === row.author_id,
    based_on: row.based_on ? { id: row.based_on, name: row.based_name || null } : null,          // 2.85.0
    suggestions: me && me.id === row.author_id ? row.suggested ?? 0 : undefined,
    pending: row.pending ?? 0,
  };
}

const SELECT = `SELECT p.*, u.name AS author_name, %VOTED% AS voted,
  (SELECT json_extract(b.data, '$.name') FROM posts b WHERE b.id = p.based_on) AS based_name,
  (SELECT COUNT(*) FROM revisions r WHERE r.post_id = p.id AND r.status = 'suggested') AS suggested,
  (SELECT COUNT(*) FROM revisions r WHERE r.post_id = p.id AND r.status = 'pending') AS pending
  FROM posts p JOIN users u ON u.id = p.author_id`;
const selectFor = (me) => SELECT.replace("%VOTED%", me
  ? "EXISTS(SELECT 1 FROM votes v WHERE v.post_id = p.id AND v.user_id = ?1)" : "0");

// ------------------------------------------------------------------ joining (no login)
async function join(req, env) {
  const { name } = await readBody(req);
  const clean = String(name || "").trim();
  if (!NAME.test(clean)) return fail(400, "Pick a name of 2-24 letters, numbers, spaces, _ . or -.");
  if (linkProblem(clean) || nameProblem(clean)) return fail(400, linkProblem(clean) || nameProblem(clean));
  if (clean.toLowerCase() === "former member") return fail(400, "That name isn't allowed - pick another.");
  const day = today();
  const ip = await ipKey(req, env, "join");
  await env.DB.prepare("DELETE FROM joins WHERE day <> ?").bind(day).run();
  const seen = await env.DB.prepare("SELECT n FROM joins WHERE ip = ?").bind(ip).first();
  if (seen && seen.n >= Number(env.JOINS_PER_DAY || 5)) return fail(429, "Too many new board accounts from here today - try tomorrow.");
  if (await nameTaken(env, clean)) return fail(409, "Someone on the board already has that name - pick another.");
  await env.DB.prepare("INSERT INTO joins (ip, n, day) VALUES (?, 1, ?) ON CONFLICT(ip) DO UPDATE SET n = n + 1").bind(ip, day).run();
  const id = "u" + randomHex(8), token = randomHex(32);
  await env.DB.batch([
    env.DB.prepare("INSERT INTO users (id, name, created, renamed) VALUES (?, ?, ?, ?)").bind(id, clean, now(), now()),
    env.DB.prepare("INSERT INTO sessions (hash, user_id, created, expires) VALUES (?, ?, ?, ?)")
      .bind(await sha256(token), id, now(), now() + SESSION_DAYS * DAY),
  ]);
  return json({ token, user: { id, name: clean, admin: false, reviewer: false } }, 201);
}

// 2.86.1: a name the filter refuses becomes "Player-<id>"; its owner may pick a new one immediately (no 7-day wait)
async function resetName(env, id) {
  const name = "Player-" + id.slice(1, 7);
  await env.DB.prepare("UPDATE users SET name = ?, renamed = 0, name_reset = 1 WHERE id = ?").bind(name, id).run();
  return name;
}

async function sweepNames(env, me) {
  if (!me.admin) return fail(403, "admins only");
  const rows = await env.DB.prepare("SELECT id, name FROM users").all();
  const reset = [];
  for (const r of rows.results) if (nameProblem(r.name)) { await resetName(env, r.id); reset.push(r.id); }
  return json({ checked: rows.results.length, reset: reset.length });
}

async function nameTaken(env, name, exceptId = "") {
  return !!(await env.DB.prepare("SELECT 1 AS x FROM users WHERE lower(name) = lower(?) AND id <> ?").bind(name, exceptId).first());
}

async function rename(req, env, me) {
  if (me.banned) return fail(403, "This account can't post on the board.");
  const { name } = await readBody(req);
  const clean = String(name || "").trim();
  if (!NAME.test(clean)) return fail(400, "Pick a name of 2-24 letters, numbers, spaces, _ . or -.");
  if (linkProblem(clean) || nameProblem(clean)) return fail(400, linkProblem(clean) || nameProblem(clean));
  if (clean.toLowerCase() === "former member") return fail(400, "That name isn't allowed - pick another.");
  if (await nameTaken(env, clean, me.id)) return fail(409, "Someone on the board already has that name - pick another.");
  // 2.85.0 (feedback): your name is permanent - it can change once every RENAME_DAYS days
  const row = await env.DB.prepare("SELECT renamed FROM users WHERE id = ?").bind(me.id).first();
  const wait = (row?.renamed || 0) + Number(env.RENAME_DAYS ?? 7) * DAY - now();
  if (wait > 0 && !me.admin) return fail(429, `You can change your name again on ${new Date((now() + wait) * 1000).toISOString().slice(0, 10)}.`);
  await env.DB.batch([
    env.DB.prepare("UPDATE users SET name = ?, renamed = ?, name_reset = 0 WHERE id = ?").bind(clean, now(), me.id),
    // 2.89.3: the old name leaves every copy the board kept of your posts (a rename really hides the old name)
    env.DB.prepare("UPDATE posts SET data = json_set(data, '$.author', ?) WHERE author_id = ?").bind(clean, me.id),
    env.DB.prepare(`UPDATE revisions SET data = json_set(data, '$.author', ?) WHERE post_id IN
      (SELECT id FROM posts WHERE author_id = ?)`).bind(clean, me.id),
  ]);
  return json({ user: userOut({ ...me, name: clean, renamed: now(), name_reset: 0 }) });
}

async function becomeAdmin(req, env, me) {
  const ip = await ipKey(req, env, "admin");
  const max = limitFor(env, "admin_key"), maxIp = limitFor(env, "admin_key_ip");   // wrong tries a day
  if (!(await allowance(env, "admin_key", ip, maxIp, false)) || !(await allowance(env, "admin_key_user", me.id, max, false)))
    return fail(429, "Too many tries today - try tomorrow.");
  const { key } = await readBody(req);
  if (env.ADMIN_KEY && String(env.ADMIN_KEY).length < 32)                    // 2.89.3: 32+ characters, or nobody gets in
    return fail(503, "The board's admin key is too short - set a new one of 32+ random characters.");
  if (!env.ADMIN_KEY || !sameText(key, env.ADMIN_KEY)) {
    await allowance(env, "admin_key", ip, maxIp + 1);
    await allowance(env, "admin_key_user", me.id, max + 1);
    return fail(403, "That isn't the admin key.");
  }
  await env.DB.prepare("UPDATE users SET admin = 1, admin_key = ? WHERE id = ?")
    .bind((await sha256("admin|" + env.ADMIN_KEY)).slice(0, 16), me.id).run();
  return json({ user: userOut({ ...me, admin: true }) });
}

// 2.85.0: opt in / out as a reviewer
async function setReviewer(req, env, me) {
  const { on } = await readBody(req);
  if (on === false) {
    if (me.reviewer) await env.DB.prepare("UPDATE users SET reviewer = 0 WHERE id = ?").bind(me.id).run();
    return json({ user: userOut({ ...me, reviewer: 0 }) });
  }
  const why = await reviewerCheck(env, me);
  if (why) return fail(403, why);
  await env.DB.prepare("UPDATE users SET reviewer = 1 WHERE id = ?").bind(me.id).run();
  return json({ user: userOut({ ...me, reviewer: 1 }) });
}

async function adminReviewer(req, env, me, userId) {
  if (!me.admin) return fail(403, "admins only");
  const { on } = await readBody(req);
  await env.DB.prepare("UPDATE users SET reviewer = ? WHERE id = ?").bind(on === false ? -1 : 1, userId).run();
  return json({ ok: true });
}

// ------------------------------------------------------------------ posts
async function listPosts(url, env, me) {
  const p = url.searchParams;
  const kind = KINDS.includes(p.get("kind")) ? p.get("kind") : "strat";
  const where = ["p.kind = ?2"], args = [me?.id ?? null, kind];
  if (!(me?.admin && p.get("hidden") === "1")) where.push("p.hidden = 0");
  if (me?.admin && p.get("reported") === "1") where.push("p.reports > 0");
  if (p.get("mine") === "1" && me) { where.push(`p.author_id = ?${args.length + 1}`); args.push(me.id); }
  for (const [key, col] of [["category", "category"], ["type", "type"]]) {
    if (p.get(key)) { where.push(`p.${col} = ?${args.length + 1}`); args.push(p.get(key)); }
  }
  if (p.get("tag")) { where.push(`(p.tags LIKE ?${args.length + 1} OR p.type = ?${args.length + 2})`); args.push(`%|${p.get("tag")}|%`, p.get("tag")); }
  if (p.get("q")) { where.push(`p.search LIKE ?${args.length + 1}`); args.push(`%${p.get("q").toLowerCase()}%`); }
  const order = p.get("sort") === "new" ? "p.created DESC" : "p.score DESC, p.created DESC";
  const limit = Math.min(100, Math.max(1, Number(p.get("limit")) || 50)), offset = Math.max(0, Number(p.get("offset")) || 0);
  const sql = `${selectFor(me)} WHERE ${where.join(" AND ")} ORDER BY ${order} LIMIT ${limit} OFFSET ${offset}`;
  const rows = await env.DB.prepare(sql).bind(...args).all();
  const total = await env.DB.prepare(`SELECT COUNT(*) AS n FROM posts p WHERE ${where.join(" AND ")}`).bind(...args).first();
  return json({ posts: rows.results.map((r) => present(r, me)), total: total.n });
}

async function getPost(env, me, id) {
  return env.DB.prepare(`${selectFor(me)} WHERE p.id = ?2`).bind(me?.id ?? null, id).first();
}

function prepare(kind, data, user, id) {
  const dirty = postProblem(data ?? {});
  if (dirty) return { probs: [dirty], dirty };
  const base = { ...data };
  delete base.atlas_image;                        // 3.4.1 owner (compliance): a post never carries a picture
  if (kind === "strat") {
    base.author = user.name;
    base.id = `board-${id ?? "new"}`;
    if (!base.updated) base.updated = new Date().toISOString().slice(0, 10);
    const probs = validateStrat(base);
    return probs.length ? { probs } : { data: tidy(base, RULES.order) };
  }
  base.author = user.name;
  base.id = `board-${id ?? "new"}`;
  if (kind === "regex") {
    if (!base.updated) base.updated = new Date().toISOString().slice(0, 10);
    const probs = validateRegex(base);
    return probs.length ? { probs } : { data: tidy(base, REGEX_ORDER) };
  }
  if (kind === "trade") {
    if (!base.updated) base.updated = new Date().toISOString().slice(0, 10);
    base.query = cleanTradeQuery(base.query);
    const probs = validateTrade(base);
    return probs.length ? { probs } : { data: tidy(base, TRADE_ORDER) };
  }
  const probs = validateOne(base);
  return probs.length ? { probs } : { data: tidy(base, RULES.one_order) };
}

const searchText = (d) => [d.name, d.summary, d.text, d.type, d.category, d.item, d.for, ...(d.tags ?? []), ...(d.steps ?? [])]
  .filter(Boolean).join(" ").toLowerCase();

async function createPost(req, env, me) {
  const body = await readBody(req);
  const kind = KINDS.includes(body.kind) ? body.kind : "strat";
  const today = await env.DB.prepare("SELECT COUNT(*) AS n FROM posts WHERE author_id = ? AND created > ?").bind(me.id, now() - DAY).first();
  if (today.n >= Number(env.POSTS_PER_DAY || 10) && !me.admin) return fail(429, "That's enough posts for today - try again tomorrow.");
  const r = await scanned(env, prepare(kind, body.data ?? {}, me, null));
  if (r.probs) return json({ error: r.dirty || "Not in the standard layout: " + r.probs[0], problems: r.probs }, 400);
  let basedOn = Number(body.based_on) || null;                     // 2.85.0: a copy credits the post it came from
  if (basedOn && !(await env.DB.prepare("SELECT 1 AS x FROM posts WHERE id = ?").bind(basedOn).first())) basedOn = null;
  const t = now();
  const res = await env.DB.prepare(`INSERT INTO posts (kind, author_id, data, search, category, type, tags, created, updated, based_on)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).bind(kind, me.id, JSON.stringify(r.data), searchText(r.data), r.data.category ?? null,
    r.data.type ?? null, "|" + (r.data.tags ?? []).join("|") + "|", t, t, basedOn).run();
  const id = res.meta.last_row_id;
  r.data.id = `board-${id}`;
  await env.DB.batch([
    env.DB.prepare("UPDATE posts SET data = ? WHERE id = ?").bind(JSON.stringify(r.data), id),
    env.DB.prepare("INSERT INTO revisions (post_id, author_id, data, status, note, created) VALUES (?, ?, ?, 'live', 'first version', ?)")
      .bind(id, me.id, JSON.stringify(r.data), t),
  ]);
  return json({ post: present(await getPost(env, me, id), me) }, 201);
}

// ---- 2.85.0: versions. A post's live version is in posts.data; every version (old, suggested, pending ...) in revisions.
async function ensureFirstRevision(env, row) {
  const has = await env.DB.prepare("SELECT 1 AS x FROM revisions WHERE post_id = ? AND status IN ('live', 'old')").bind(row.id).first();
  if (!has) await env.DB.prepare("INSERT INTO revisions (post_id, author_id, data, status, note, created) VALUES (?, ?, ?, 'live', 'first version', ?)")
    .bind(row.id, row.author_id, row.data, row.created).run();
}

// make a version live: the one live now becomes old; the post shows the new one
async function goLive(env, row, revId, data, deciderId) {
  const t = now();
  const rv = await env.DB.prepare("SELECT author_id FROM revisions WHERE id = ?").bind(revId).first();
  await env.DB.batch([
    env.DB.prepare("UPDATE revisions SET status = 'old' WHERE post_id = ? AND status = 'live'").bind(row.id),
    env.DB.prepare("UPDATE revisions SET status = 'live', decided = ?, decided_by = ? WHERE id = ?").bind(t, deciderId, revId),
    env.DB.prepare("UPDATE posts SET data = ?, search = ?, category = ?, type = ?, tags = ?, updated = ? WHERE id = ?")
      .bind(JSON.stringify(data), searchText(data), data.category ?? null, data.type ?? null,
        "|" + (data.tags ?? []).join("|") + "|", t, row.id),
  ]);
}

async function addRevision(env, row, authorId, data, status, note) {
  const res = await env.DB.prepare("INSERT INTO revisions (post_id, author_id, data, status, note, created) VALUES (?, ?, ?, ?, ?, ?)")
    .bind(row.id, authorId, JSON.stringify(data), status, String(note || "").slice(0, 300), now()).run();
  return res.meta.last_row_id;
}

const authorName = async (env, row) => row.author_name ??
  (await env.DB.prepare("SELECT name FROM users WHERE id = ?").bind(row.author_id).first())?.name;

// the post's own author keeps the author field, whoever writes the version
async function prepareFor(env, row, data) {
  return scanned(env, prepare(row.kind, data ?? {}, { name: await authorName(env, row) }, row.id));
}

// A34: a post's links pass the link safety scan too, when LINK_SCAN is "1"
async function scanned(env, r) {
  if (!r.data || !Array.isArray(r.data.sources)) return r;
  const why = await scanProblem(env, r.data.sources.map((x) => x?.url));
  return why ? { probs: [why], dirty: why } : r;
}

async function updatePost(req, env, me, id) {
  const row = await getPost(env, me, id);
  if (!row) return fail(404, "not found");
  if (row.author_id !== me.id) return fail(403, "only its author can change it - use Suggest an edit");
  if (!(await allowance(env, "edit", me.id, limitFor(env, "edit")))) return fail(429, "That's enough edits for today.");
  const body = await readBody(req);
  if (body.note && typedProblem(String(body.note))) return fail(400, typedProblem(String(body.note)));
  const r = await prepareFor(env, row, body.data);
  if (r.probs) return json({ error: r.dirty || "Not in the standard layout: " + r.probs[0], problems: r.probs }, 400);
  const old = JSON.parse(row.data);
  await ensureFirstRevision(env, row);
  if (row.promoted && !me.admin) {                                 // a Built-in post: reviewers look first
    await env.DB.prepare("UPDATE revisions SET status = 'withdrawn', decided = ? WHERE post_id = ? AND author_id = ? AND status = 'pending'")
      .bind(now(), id, me.id).run();
    const rid = await addRevision(env, row, me.id, r.data, "pending", body.note);
    return json({ post: present(await getPost(env, me, id), me), pending: rid }, 202);
  }
  const rid = await addRevision(env, row, me.id, r.data, "new", body.note);
  await goLive(env, row, rid, r.data, me.id);
  return json({ post: present(await getPost(env, me, id), me) });
}

// anyone (not the author): a suggested version, for the author to accept or decline
async function suggest(req, env, me, id) {
  const row = await getPost(env, me, id);
  if (!row || row.hidden) return fail(404, "not found");
  if (row.author_id === me.id) return fail(400, "It's your post - just edit it.");
  if (!(await allowance(env, "suggest", me.id, limitFor(env, "suggest")))) return fail(429, "That's enough suggestions for today.");
  const open = await env.DB.prepare("SELECT COUNT(*) AS n FROM revisions WHERE post_id = ? AND author_id = ? AND status = 'suggested'").bind(id, me.id).first();
  if (open.n >= 3) return fail(429, "You have 3 suggestions waiting on this post already.");
  const body = await readBody(req);
  const note = String(body.note || "").trim();
  if (note.length < 3) return fail(400, "Say in a few words what you changed and why.");
  if (typedProblem(note)) return fail(400, typedProblem(note));
  const r = await prepareFor(env, row, body.data);
  if (r.probs) return json({ error: r.dirty || "Not in the standard layout: " + r.probs[0], problems: r.probs }, 400);
  const old = JSON.parse(row.data);
  if (JSON.stringify(r.data) === JSON.stringify(old)) return fail(400, "Nothing changed.");
  await ensureFirstRevision(env, row);
  const rid = await addRevision(env, row, me.id, r.data, "suggested", note);
  return json({ revision: rid }, 201);
}

function revOut(r, me) {
  return {
    id: r.id, post_id: r.post_id, status: r.status, note: r.note, created: r.created, decided: r.decided, why: r.why || "",
    author: { id: me?.admin ? r.author_id : undefined, name: r.author_name },
    data: JSON.parse(r.data), mine: !!me && me.id === r.author_id,
    approvals: r.approvals ?? 0, rejections: r.rejections ?? 0, my_vote: r.my_vote ?? null,
    post_name: r.post_name ?? undefined, post_author: r.post_author ?? undefined,
  };
}
const REV_SELECT = `SELECT r.*, u.name AS author_name,
  (SELECT COUNT(*) FROM reviews v WHERE v.target = 'rev:' || r.id AND v.vote = 'approve') AS approvals,
  (SELECT COUNT(*) FROM reviews v WHERE v.target = 'rev:' || r.id AND v.vote = 'reject') AS rejections,
  (SELECT v.vote FROM reviews v WHERE v.target = 'rev:' || r.id AND v.user_id = ?1) AS my_vote,
  json_extract(p.data, '$.name') AS post_name, pu.name AS post_author
  FROM revisions r JOIN users u ON u.id = r.author_id JOIN posts p ON p.id = r.post_id JOIN users pu ON pu.id = p.author_id`;

async function revisions(env, me, id) {
  const row = await getPost(env, me, id);
  if (!row || (row.hidden && !canReview(me) && row.author_id !== me?.id)) return fail(404, "not found");
  const all = me && (me.id === row.author_id || canReview(me));
  const rows = await env.DB.prepare(`${REV_SELECT} WHERE r.post_id = ?2 ORDER BY r.id DESC LIMIT 100`).bind(me?.id ?? null, id).all();
  const out = rows.results.filter((r) => all || ["live", "old"].includes(r.status) || r.author_id === me?.id).map((r) => revOut(r, me));
  return json({ revisions: out, live: present(row, me) });
}

// your inbox: suggestions waiting on your posts, and what became of your own suggestions / pending edits
async function inbox(env, me) {
  const forMe = await env.DB.prepare(`${REV_SELECT} WHERE p.author_id = ?2 AND r.status = 'suggested' ORDER BY r.id DESC LIMIT 100`)
    .bind(me.id, me.id).all();
  const mine = await env.DB.prepare(`${REV_SELECT} WHERE r.author_id = ?2 AND r.status IN ('suggested', 'pending', 'declined', 'live', 'old', 'withdrawn')
    AND r.note <> 'first version' AND (r.status IN ('suggested', 'pending') OR r.decided > ?3) ORDER BY r.id DESC LIMIT 100`)
    .bind(me.id, me.id, now() - 30 * DAY).all();
  return json({ suggestions: forMe.results.map((r) => revOut(r, me)), mine: mine.results.filter((r) => r.post_id && r.author_id === me.id)
    .map((r) => revOut(r, me)) });
}

async function getRev(env, me, rid) {
  return env.DB.prepare(`${REV_SELECT} WHERE r.id = ?2`).bind(me?.id ?? null, rid).first();
}

// the author (or an admin) answers a suggestion; the author rolls back to an old version; the writer withdraws
async function revAction(req, env, me, rid) {
  const rev = await getRev(env, me, rid);
  if (!rev) return fail(404, "not found");
  const row = await getPost(env, me, rev.post_id);
  if (!row) return fail(404, "not found");
  const { action, why } = await readBody(req);
  if (why && typedProblem(String(why))) return fail(400, typedProblem(String(why)));
  const owner = row.author_id === me.id || me.admin;
  const t = now();
  if (action === "withdraw") {
    if (rev.author_id !== me.id || !["suggested", "pending"].includes(rev.status)) return fail(400, "Only your own waiting version can be withdrawn.");
    await env.DB.prepare("UPDATE revisions SET status = 'withdrawn', decided = ? WHERE id = ?").bind(t, rid).run();
    return json({ ok: true });
  }
  if (action === "decline") {
    if (!owner || !["suggested", "pending"].includes(rev.status)) return fail(403, "Only the post's author or an admin can decline it.");
    await env.DB.prepare("UPDATE revisions SET status = 'declined', decided = ?, decided_by = ?, why = ? WHERE id = ?")
      .bind(t, me.id, String(why || "").slice(0, 200), rid).run();
    return json({ ok: true, status: "declined" });
  }
  if (action === "accept" || action === "rollback") {
    if (!owner) return fail(403, "Only the post's author or an admin can do that.");
    if (action === "accept" && rev.status !== "suggested") return fail(400, "That isn't a waiting suggestion.");
    if (action === "rollback" && rev.status !== "old") return fail(400, "Only an earlier version can be brought back.");
    let rid2 = rid;
    if (action === "rollback") rid2 = await addRevision(env, row, me.id, JSON.parse(rev.data), "new", `back to the version of ${new Date(rev.created * 1000).toISOString().slice(0, 10)}`);
    if (row.promoted && !me.admin) {                              // a Built-in post: reviewers look first
      await env.DB.prepare("UPDATE revisions SET status = 'pending', decided = NULL WHERE id = ?").bind(rid2).run();
      return json({ ok: true, status: "pending" }, 202);
    }
    await goLive(env, row, rid2, JSON.parse(rev.data), me.id);
    return json({ ok: true, status: "live" });
  }
  return fail(400, "action: accept, decline, rollback or withdraw");
}

// what reviewers can decide: Built-in edits waiting, suggestions whose author is away, reported posts
async function reviewQueue(env, me) {
  if (!canReview(me)) return fail(403, "Reviewers only - opt in from your board name's menu.");
  const away = now() - Number(env.AWAY_DAYS ?? AWAY_DAYS) * DAY;
  const revs = await env.DB.prepare(`${REV_SELECT} JOIN users au ON au.id = p.author_id WHERE (r.status = 'pending'
    OR (r.status = 'suggested' AND au.last_seen < ?2 AND p.updated < ?2)) ORDER BY r.id LIMIT 100`).bind(me.id, away).all();
  const reported = await env.DB.prepare(`${selectFor(me)} WHERE p.reports > 0 ORDER BY p.reports DESC LIMIT 100`).bind(me.id).all();
  const reasons = {};
  for (const p of reported.results) {
    const rs = await env.DB.prepare("SELECT reason, created FROM reports WHERE post_id = ? ORDER BY created DESC LIMIT 20").bind(p.id).all();
    reasons[p.id] = rs.results.map((x) => x.reason).filter(Boolean);
  }
  const votes = {};
  for (const p of reported.results) {
    const v = await env.DB.prepare("SELECT vote, COUNT(*) AS n FROM reviews WHERE target = ? GROUP BY vote").bind(`post:${p.id}`).all();
    const mine = await env.DB.prepare("SELECT vote FROM reviews WHERE target = ? AND user_id = ?").bind(`post:${p.id}`, me.id).first();
    votes[p.id] = { ...Object.fromEntries(v.results.map((x) => [x.vote, x.n])), mine: mine?.vote ?? null };
  }
  return json({
    revisions: revs.results.filter((r) => r.author_id !== me.id).map((r) => ({ ...revOut(r, me), live: null })),
    reported: reported.results.filter((p) => p.author_id !== me.id).map((p) => ({ ...present(p, me), reasons: reasons[p.id], votes: votes[p.id] })),
  });
}

// a reviewer's vote: approve / reject a version; hide / keep a reported post. APPROVALS votes (or one admin) decide.
async function review(req, env, me, target, id) {
  if (!canReview(me)) return fail(403, "Reviewers only.");
  if (!(await allowance(env, "review", me.id, limitFor(env, "review")))) return fail(429, "That's enough reviews for today.");
  const { vote: v } = await readBody(req);
  const t = now();
  if (target === "rev") {
    const rev = await getRev(env, me, id);
    if (!rev) return fail(404, "not found");
    const row = await getPost(env, me, rev.post_id);
    if (rev.author_id === me.id || row.author_id === me.id) return fail(403, "Not on your own post or your own version.");
    const away = now() - Number(env.AWAY_DAYS ?? AWAY_DAYS) * DAY;
    const authorSeen = (await env.DB.prepare("SELECT last_seen FROM users WHERE id = ?").bind(row.author_id).first())?.last_seen ?? 0;
    const open = rev.status === "pending" || (rev.status === "suggested" && authorSeen < away && row.updated < away);
    if (!open) return fail(400, "That version isn't waiting for reviewers.");
    if (!["approve", "reject"].includes(v)) return fail(400, "vote: approve or reject");
    await env.DB.prepare(`INSERT INTO reviews (target, user_id, vote, created) VALUES (?, ?, ?, ?)
      ON CONFLICT(target, user_id) DO UPDATE SET vote = excluded.vote, created = excluded.created`).bind(`rev:${id}`, me.id, v, t).run();
    const c = Object.fromEntries((await env.DB.prepare("SELECT vote, COUNT(*) AS n FROM reviews WHERE target = ? GROUP BY vote")
      .bind(`rev:${id}`).all()).results.map((x) => [x.vote, x.n]));
    if ((c.approve ?? 0) >= APPROVALS || (me.admin && v === "approve")) {
      await goLive(env, row, id, JSON.parse(rev.data), me.id);
      return json({ ok: true, status: "live" });
    }
    if ((c.reject ?? 0) >= APPROVALS || (me.admin && v === "reject")) {
      await env.DB.prepare("UPDATE revisions SET status = 'declined', decided = ?, decided_by = ?, why = 'reviewers said no' WHERE id = ?").bind(t, me.id, id).run();
      return json({ ok: true, status: "declined" });
    }
    return json({ ok: true, status: rev.status, approvals: c.approve ?? 0, rejections: c.reject ?? 0 });
  }
  const row = await getPost(env, me, id);
  if (!row) return fail(404, "not found");
  if (row.author_id === me.id) return fail(403, "Not on your own post.");
  if (!["hide", "keep"].includes(v)) return fail(400, "vote: hide or keep");
  await env.DB.prepare(`INSERT INTO reviews (target, user_id, vote, created) VALUES (?, ?, ?, ?)
    ON CONFLICT(target, user_id) DO UPDATE SET vote = excluded.vote, created = excluded.created`).bind(`post:${id}`, me.id, v, t).run();
  const c = Object.fromEntries((await env.DB.prepare("SELECT vote, COUNT(*) AS n FROM reviews WHERE target = ? GROUP BY vote")
    .bind(`post:${id}`).all()).results.map((x) => [x.vote, x.n]));
  if ((c.hide ?? 0) >= APPROVALS || (me.admin && v === "hide")) {
    await env.DB.prepare("UPDATE posts SET hidden = 1 WHERE id = ?").bind(id).run();
    return json({ ok: true, hidden: true });
  }
  if ((c.keep ?? 0) >= APPROVALS || (me.admin && v === "keep")) {
    await env.DB.batch([
      env.DB.prepare("UPDATE posts SET hidden = 0, reports = 0 WHERE id = ?").bind(id),
      env.DB.prepare("DELETE FROM reports WHERE post_id = ?").bind(id),
      env.DB.prepare("DELETE FROM reviews WHERE target = ?").bind(`post:${id}`),
    ]);
    return json({ ok: true, hidden: false });
  }
  return json({ ok: true, hide: c.hide ?? 0, keep: c.keep ?? 0 });
}

async function deletePost(env, me, id) {
  const row = await getPost(env, me, id);
  if (!row) return fail(404, "not found");
  if (row.author_id !== me.id && !me.admin) return fail(403, "only its author or an admin can delete it");
  const keys = await postImages(env, id);
  await env.DB.batch([
    env.DB.prepare("DELETE FROM posts WHERE id = ?").bind(id),
    env.DB.prepare("DELETE FROM votes WHERE post_id = ?").bind(id),
    env.DB.prepare("DELETE FROM reports WHERE post_id = ?").bind(id),
    env.DB.prepare("DELETE FROM revisions WHERE post_id = ?").bind(id),
    env.DB.prepare("DELETE FROM reviews WHERE target = ?").bind(`post:${id}`),
    ...keys.map((k) => env.DB.prepare("DELETE FROM images WHERE key = ?").bind(k)),   // 2.89.3: its pictures go too
  ]);
  return json({ ok: true });
}

// the picture keys a post and its versions name
async function postImages(env, id) {
  const rows = await env.DB.prepare(`SELECT json_extract(data, '$.atlas_image') AS ref FROM posts WHERE id = ?1
    UNION SELECT json_extract(data, '$.atlas_image') FROM revisions WHERE post_id = ?1`).bind(id).all();
  return [...new Set(rows.results.map((r) => String(r.ref || "")).filter((r) => /^b:[0-9a-f]{32}$/.test(r)).map((r) => r.slice(2)))];
}

// d11 (owner 2026-11-30): DELETE /me - leave. Your name and leaderboard times are deleted and you are signed out
// everywhere. Your strats, their pictures and your suggestions stay, shown as "Former member"; votes and reviews you
// gave stay without your name. DELETE /me?keep=1 is that; plain DELETE /me (the "Also delete everything I posted" box,
// and every app before 3.4.0, whose dialog promises it) is the 2.89.3 full delete - posts, pictures, versions,
// suggestions, votes, reports and reviews go too.
const FORMER = "Former member";
async function leaveMe(env, me, all) {
  if (all) return deleteMe(env, me);
  await env.DB.batch([
    env.DB.prepare("DELETE FROM lb_reports WHERE user_id = ? OR lb_id IN (SELECT id FROM lb WHERE user_id = ?)").bind(me.id, me.id),
    env.DB.prepare("DELETE FROM lb WHERE user_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM sessions WHERE user_id = ?").bind(me.id),
    env.DB.prepare("UPDATE users SET name = ?, admin = 0, banned = 1 WHERE id = ?").bind(FORMER, me.id),
  ]);
  return json({ ok: true, deleted: true, kept: "posts" });
}

// 2.89.3: the full delete - your name, posts (and their pictures, votes, versions), your suggestions, votes, reports,
// reviews, leaderboard times and sessions. Nothing of yours stays.
async function deleteMe(env, me) {
  const posts = (await env.DB.prepare("SELECT id FROM posts WHERE author_id = ?").bind(me.id).all()).results.map((r) => r.id);
  for (const id of posts) {
    const keys = await postImages(env, id);
    await env.DB.batch([
      env.DB.prepare("DELETE FROM votes WHERE post_id = ?").bind(id),
      env.DB.prepare("DELETE FROM reports WHERE post_id = ?").bind(id),
      env.DB.prepare("DELETE FROM reviews WHERE target = ? OR target IN (SELECT 'rev:' || id FROM revisions WHERE post_id = ?)")
        .bind(`post:${id}`, id),
      env.DB.prepare("DELETE FROM revisions WHERE post_id = ?").bind(id),
      ...keys.map((k) => env.DB.prepare("DELETE FROM images WHERE key = ?").bind(k)),
    ]);
  }
  await env.DB.batch([
    env.DB.prepare("DELETE FROM posts WHERE author_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM revisions WHERE author_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM images WHERE author_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM votes WHERE user_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM reports WHERE user_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM reviews WHERE user_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM lb_reports WHERE user_id = ? OR lb_id IN (SELECT id FROM lb WHERE user_id = ?)").bind(me.id, me.id),
    env.DB.prepare("DELETE FROM lb WHERE user_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM sessions WHERE user_id = ?").bind(me.id),
    env.DB.prepare("DELETE FROM users WHERE id = ?").bind(me.id),
  ]);
  await env.DB.prepare("UPDATE posts SET score = (SELECT COUNT(*) FROM votes v WHERE v.post_id = posts.id)").run();
  return json({ ok: true, deleted: true });
}

async function vote(req, env, me, id) {
  if (!(await allowance(env, "vote", me.id, limitFor(env, "vote")))) return fail(429, "That's enough votes for today.");
  const body = await readBody(req);
  const row = await getPost(env, me, id);
  if (!row || (row.hidden && !me.admin)) return fail(404, "not found");
  if (body.up === false) {
    await env.DB.prepare("DELETE FROM votes WHERE post_id = ? AND user_id = ?").bind(id, me.id).run();
  } else {
    await env.DB.prepare("INSERT OR IGNORE INTO votes (post_id, user_id, created) VALUES (?, ?, ?)").bind(id, me.id, now()).run();
  }
  await env.DB.prepare("UPDATE posts SET score = (SELECT COUNT(*) FROM votes WHERE post_id = ?1) WHERE id = ?1").bind(id).run();
  return json({ post: present(await getPost(env, me, id), me) });
}

async function report(req, env, me, id) {
  const body = await readBody(req);
  const row = await getPost(env, me, id);
  if (!row) return fail(404, "not found");
  if (row.author_id === me.id) return fail(400, "That's your own post.");
  if (body.reason && typedProblem(String(body.reason))) return fail(400, typedProblem(String(body.reason)));
  if (!(await allowance(env, "report", me.id, limitFor(env, "report")))) return fail(429, "That's enough reports for today.");
  await env.DB.prepare("INSERT OR IGNORE INTO reports (post_id, user_id, reason, created) VALUES (?, ?, ?, ?)")
    .bind(id, me.id, String(body.reason || "").slice(0, 200), now()).run();
  const n = (await env.DB.prepare("SELECT COUNT(*) AS n FROM reports WHERE post_id = ?").bind(id).first()).n;
  // 2.85.0: only reports from accounts at least REPORTER_DAYS old count towards hiding, and a Built-in post is only
  // hidden by reviewers or an admin (three new accounts could hide anything before)
  const counted = (await env.DB.prepare(`SELECT COUNT(*) AS n FROM reports r JOIN users u ON u.id = r.user_id
    WHERE r.post_id = ? AND u.created <= ? AND u.banned = 0`).bind(id, now() - Number(env.REPORTER_DAYS ?? REPORTER_DAYS) * DAY).first()).n;
  const hide = !row.promoted && counted >= Number(env.REPORT_HIDE || 3) ? 1 : row.hidden;
  await env.DB.prepare("UPDATE posts SET reports = ?, hidden = ? WHERE id = ?").bind(n, hide, id).run();
  return json({ ok: true, hidden: !!hide });
}

async function adminPost(req, env, me, id) {
  if (!me.admin) return fail(403, "admins only");
  const { action } = await readBody(req);
  const set = { hide: "hidden = 1", unhide: "hidden = 0, reports = 0", promote: "promoted = 1", unpromote: "promoted = 0" }[action];
  if (!set) return fail(400, "action: hide, unhide, promote or unpromote");
  if (action === "unhide") await env.DB.batch([env.DB.prepare("DELETE FROM reports WHERE post_id = ?").bind(id),
    env.DB.prepare("DELETE FROM reviews WHERE target = ?").bind(`post:${id}`)]);
  await env.DB.prepare(`UPDATE posts SET ${set} WHERE id = ?`).bind(id).run();
  const row = await getPost(env, me, id);
  return row ? json({ post: present(row, me) }) : fail(404, "not found");
}

async function ban(req, env, me, userId) {
  if (!me.admin) return fail(403, "admins only");
  const { banned } = await readBody(req);
  await env.DB.prepare("UPDATE users SET banned = ?, reviewer = CASE WHEN ? = 1 THEN 0 ELSE reviewer END WHERE id = ?")
    .bind(banned === false ? 0 : 1, banned === false ? 0 : 1, userId).run();
  if (banned !== false) {
    await env.DB.batch([
      env.DB.prepare("UPDATE posts SET hidden = 1 WHERE author_id = ?").bind(userId),
      env.DB.prepare("UPDATE revisions SET status = 'withdrawn', decided = ? WHERE author_id = ? AND status IN ('suggested', 'pending')").bind(now(), userId),
    ]);
  } else await env.DB.prepare("UPDATE posts SET hidden = 0 WHERE author_id = ? AND reports = 0").bind(userId).run();
  return json({ ok: true });
}

async function official(env) {
  const rows = await env.DB.prepare(`SELECT p.*, u.name AS author_name, 0 AS voted FROM posts p JOIN users u ON u.id = p.author_id
    WHERE p.promoted = 1 AND p.hidden = 0 ORDER BY p.score DESC`).all();
  const out = { strats: [], oneliners: [], regex: [], trade: [] };
  const into = { one: out.oneliners, regex: out.regex, trade: out.trade };
  for (const r of rows.results) (into[r.kind] ?? out.strats).push(JSON.parse(r.data));
  return json(out);
}

// ------------------------------------------------------------------ 2.86.0: global leaderboards
// POST /lb {entries: [{cat, key, secs, league, cls, level, deaths, at}]} - your fastest runs (3.0.6: the app sends up to
// 10 per board / key / league / class, fastest first; before that, only the best). Times come from the game's log, so
// they're self-reported: impossible ones are refused (LB_FLOOR / LB_CEIL); reports from accounts 7+ days old,
// reviewers and admins hide them. The board keeps each account's LB_PER fastest per (cat, key, league, cls); a run sent
// again (same secs and day - the app re-sends every 15 minutes) is the same row.
// 2.124.0: "zone" - one campaign zone, from entering it to leaving it (its name is the key)
const LB_CATS = ["campaign", "zone", "map", "boss", "trial"];
const LB_FLOOR = { campaign: 120, zone: 10, map: 30, boss: 10, trial: 60 };
const LB_CEIL = { campaign: 48 * 3600, zone: 3 * 3600, map: 3 * 3600, boss: 3600, trial: 3 * 3600 };
const LB_EVERY = 10 * 60;
const LB_PER = 10;

async function lbSend(req, env, me) {
  const body = await readBody(req);
  const last = await env.DB.prepare("SELECT MAX(sent) AS t FROM lb WHERE user_id = ?").bind(me.id).first();
  if (last?.t && now() - last.t < Number(env.LB_EVERY ?? LB_EVERY) && !me.admin) return fail(429, "too soon");
  const t = now(), stmts = [], groups = new Map();
  let ok = 0, bad = 0;
  for (const e of (Array.isArray(body.entries) ? body.entries : []).slice(0, 400)) {
    const cat = String(e?.cat), key = String(e?.key ?? "").trim(), league = String(e?.league ?? "").trim();
    const cls = String(e?.cls ?? "").trim(), secs = Number(e?.secs);
    if (!LB_CATS.includes(cat) || !key || key.length > 80 || !league || league.length > 60 || cls.length > 40 ||
        !isFinite(secs) || secs < LB_FLOOR[cat] || secs > LB_CEIL[cat] ||
        typedProblem(key) || typedProblem(league) || typedProblem(cls)) { bad++; continue; }   // 3.2.1: a private league's name
    const level = Math.max(0, Math.min(100, Math.floor(Number(e.level) || 0)));
    const deaths = Math.max(0, Math.min(999, Math.floor(Number(e.deaths) || 0)));
    // 2.89.3: only the day is kept - the exact second would show when (and in which time zone) someone plays
    const at = Math.floor(Math.min(t, Math.max(0, Math.floor(Number(e.at) || t))) / DAY) * DAY;
    // at most LB_PER runs of one (cat, key, league, cls) are taken from one send (the fastest)
    const g = JSON.stringify([cat, key, league, cls]);
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push({ cat, key, league, cls, secs, level, deaths, at });
  }
  for (const runs of groups.values()) {
    runs.sort((a, b) => a.secs - b.secs);
    for (const r of runs.slice(0, LB_PER)) {
      // the same (secs, day) again only refreshes "sent" (the 10-minute limit) - hidden / reports stay as they are
      stmts.push(env.DB.prepare(`INSERT INTO lb (user_id, cat, key, league, cls, secs, level, deaths, at, sent)
        VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10) ON CONFLICT(user_id, cat, key, league, cls, secs, at) DO UPDATE SET
        level = ?7, deaths = ?8, sent = ?10`).bind(me.id, r.cat, r.key, r.league, r.cls, r.secs, r.level, r.deaths, r.at, t));
      ok++;
    }
    const r0 = runs[0];
    // keep the fastest LB_PER of this account's (cat, key, league, cls); a slower one drops off (with its reports)
    stmts.push(env.DB.prepare(`DELETE FROM lb WHERE user_id = ?1 AND cat = ?2 AND key = ?3 AND league = ?4 AND cls = ?5
      AND id NOT IN (SELECT id FROM lb WHERE user_id = ?1 AND cat = ?2 AND key = ?3 AND league = ?4 AND cls = ?5
      ORDER BY secs, id LIMIT ${LB_PER})`).bind(me.id, r0.cat, r0.key, r0.league, r0.cls));
  }
  if (!ok) stmts.push(env.DB.prepare("UPDATE lb SET sent = ? WHERE user_id = ?").bind(t, me.id));
  else {
    stmts.push(env.DB.prepare("DELETE FROM lb_reports WHERE NOT EXISTS (SELECT 1 FROM lb WHERE lb.id = lb_reports.lb_id)"));
    stmts.push(env.DB.prepare(`DELETE FROM reviews WHERE target LIKE 'lb:%'
      AND NOT EXISTS (SELECT 1 FROM lb WHERE 'lb:' || lb.id = reviews.target)`));
  }
  for (let i = 0; i < stmts.length; i += 50) await env.DB.batch(stmts.slice(i, i + 50));
  return json({ ok: true, kept: ok, refused: bad });
}

// GET /lb?cat=&key=&league=&cls=&limit=&per= -> the board (fastest first, up to `per` (10) rows per account); without key: the keys
async function lbList(url, env, me) {
  const p = url.searchParams, cat = p.get("cat") || "map";
  if (!LB_CATS.includes(cat)) return fail(400, "cat: " + LB_CATS.join(", "));
  const where = ["l.cat = ?1", canReview(me) && p.get("hidden") === "1" ? "1 = 1" : "l.hidden = 0", "u.banned = 0"];
  const args = [cat];
  if (p.get("league")) { where.push(`l.league = ?${args.length + 1}`); args.push(p.get("league")); }
  if (p.get("cls")) { where.push(`l.cls = ?${args.length + 1}`); args.push(p.get("cls")); }
  if (!p.get("key")) {
    const rows = await env.DB.prepare(`SELECT l.key, COUNT(DISTINCT l.user_id) AS players, MIN(l.secs) AS best FROM lb l
      JOIN users u ON u.id = l.user_id WHERE ${where.join(" AND ")} GROUP BY l.key ORDER BY players DESC LIMIT 500`).bind(...args).all();
    const cls = await env.DB.prepare(`SELECT DISTINCT l.cls FROM lb l JOIN users u ON u.id = l.user_id WHERE l.cat = ?1 AND l.cls <> ''`)
      .bind(cat).all();
    const leagues = await env.DB.prepare("SELECT DISTINCT league FROM lb WHERE cat = ?").bind(cat).all();
    // 2.131.0 (feedback: other players seemed missing - they were in another league): players per league, so
    // League ▾ can say where the times are (counts only)
    const lp = await env.DB.prepare(`SELECT l.league, COUNT(DISTINCT l.user_id) AS n FROM lb l JOIN users u ON u.id = l.user_id
      WHERE l.cat = ? AND l.hidden = 0 AND u.banned = 0 GROUP BY l.league`).bind(cat).all();
    return json({ keys: rows.results, classes: cls.results.map((r) => r.cls), leagues: leagues.results.map((r) => r.league),
      league_players: Object.fromEntries(lp.results.map((r) => [r.league, r.n])) });
  }
  const limit = Math.min(200, Math.max(1, Number(p.get("limit")) || 100));
  // 3.0.6: `per` = the most rows of one account (default and most LB_PER; per=1 is the old one-row-per-account view)
  const per = Math.min(LB_PER, Math.max(1, Math.floor(Number(p.get("per"))) || LB_PER));
  // an account's rows over the chosen leagues / classes, its fastest first (rank_in_player), then all accounts' rows
  // fastest first
  const rows = await env.DB.prepare(`SELECT * FROM (SELECT l.*, u.name,
      ROW_NUMBER() OVER (PARTITION BY l.user_id ORDER BY l.secs, l.id) AS rank_in_player FROM lb l
      JOIN users u ON u.id = l.user_id WHERE ${where.join(" AND ")} AND l.key = ?${args.length + 1})
    WHERE rank_in_player <= ${per} ORDER BY secs, id LIMIT ${limit}`).bind(...args, p.get("key")).all();
  return json({ rows: rows.results.map((r) => ({ id: r.id, name: r.name, secs: r.secs, cls: r.cls, league: r.league,
    level: r.level, deaths: r.deaths, at: Math.floor(r.at / DAY) * DAY, rank_in_player: r.rank_in_player,
    mine: !!me && me.id === r.user_id, hidden: !!r.hidden, reports: canReview(me) ? r.reports : undefined })) });
}

async function lbReport(req, env, me, id) {
  const row = await env.DB.prepare("SELECT * FROM lb WHERE id = ?").bind(id).first();
  if (!row) return fail(404, "not found");
  if (row.user_id === me.id) return fail(400, "That's your own time.");
  if (!(await allowance(env, "report", me.id, limitFor(env, "report")))) return fail(429, "That's enough reports for today.");
  const { reason } = await readBody(req);
  if (reason && typedProblem(String(reason))) return fail(400, typedProblem(String(reason)));
  await env.DB.prepare("INSERT OR IGNORE INTO lb_reports (lb_id, user_id, reason, created) VALUES (?, ?, ?, ?)")
    .bind(id, me.id, String(reason || "").slice(0, 200), now()).run();
  const n = (await env.DB.prepare("SELECT COUNT(*) AS n FROM lb_reports WHERE lb_id = ?").bind(id).first()).n;
  const counted = (await env.DB.prepare(`SELECT COUNT(*) AS n FROM lb_reports r JOIN users u ON u.id = r.user_id
    WHERE r.lb_id = ? AND u.created <= ? AND u.banned = 0`).bind(id, now() - Number(env.REPORTER_DAYS ?? REPORTER_DAYS) * DAY).first()).n;
  const hide = counted >= Number(env.REPORT_HIDE || 3) ? 1 : row.hidden;
  await env.DB.prepare("UPDATE lb SET reports = ?, hidden = ? WHERE id = ?").bind(n, hide, id).run();
  return json({ ok: true, hidden: !!hide });
}

// reviewers vote hide / keep (two decide), an admin decides alone
async function lbReview(req, env, me, id) {
  if (!canReview(me)) return fail(403, "Reviewers only.");
  const row = await env.DB.prepare("SELECT * FROM lb WHERE id = ?").bind(id).first();
  if (!row) return fail(404, "not found");
  if (row.user_id === me.id) return fail(403, "Not on your own time.");
  const { vote: v } = await readBody(req);
  if (!["hide", "keep"].includes(v)) return fail(400, "vote: hide or keep");
  await env.DB.prepare(`INSERT INTO reviews (target, user_id, vote, created) VALUES (?, ?, ?, ?)
    ON CONFLICT(target, user_id) DO UPDATE SET vote = excluded.vote, created = excluded.created`).bind(`lb:${id}`, me.id, v, now()).run();
  const c = Object.fromEntries((await env.DB.prepare("SELECT vote, COUNT(*) AS n FROM reviews WHERE target = ? GROUP BY vote")
    .bind(`lb:${id}`).all()).results.map((x) => [x.vote, x.n]));
  if ((c.hide ?? 0) >= APPROVALS || (me.admin && v === "hide")) {
    await env.DB.prepare("UPDATE lb SET hidden = 1 WHERE id = ?").bind(id).run();
    return json({ ok: true, hidden: true });
  }
  if ((c.keep ?? 0) >= APPROVALS || (me.admin && v === "keep")) {
    await env.DB.batch([env.DB.prepare("UPDATE lb SET hidden = 0, reports = 0 WHERE id = ?").bind(id),
      env.DB.prepare("DELETE FROM lb_reports WHERE lb_id = ?").bind(id),
      env.DB.prepare("DELETE FROM reviews WHERE target = ?").bind(`lb:${id}`)]);
    return json({ ok: true, hidden: false });
  }
  return json({ ok: true, hide: c.hide ?? 0, keep: c.keep ?? 0 });
}

async function lbForget(env, me) {
  await env.DB.batch([env.DB.prepare("DELETE FROM lb_reports WHERE lb_id IN (SELECT id FROM lb WHERE user_id = ?)").bind(me.id),
    env.DB.prepare("DELETE FROM lb WHERE user_id = ?").bind(me.id)]);
  return json({ ok: true });
}

// ------------------------------------------------------------------ 2.31.0: the community Mod book
const BATCH_EVERY = 45 * 60;                 // one summary per install per 45 minutes at most (the app sends hourly)
const MAX_VOTES = 400;
const KEY = /^.{2,200}$/s, VOTE = ["high", "normal", "ignore"];
const MAP_RANKS = ["S", "A", "B", "C", "D", "Avoid"];
const ZONE_TEXT = /^[\p{L}\p{N} ',.\-]{1,80}$/u;
const UNMATCHED_TEXT = /^[\p{L}\p{N}_ #%+\-.,'():/]{3,100}$/u, BASE_TEXT = /^[\p{L}\p{N} ',.\-]{1,60}$/u;
const okText = (t, n = 80) => typeof t === "string" && t.length > 0 && t.length <= n;
// 2.137.0: a base name is plain words (letters, digits, ' , . - and spaces; "pool:" in front for pooled rows)

// owner 2026-11-30, Leave and delete my data, for what an install shared without an account. What it shared stays,
// cut loose from it: the install id on its shares, campaign zones and unmatched mods becomes a new random one. Its
// votes, its usage ping, its error-report rows and its key are deleted. It needs the install's secret, not only its id,
// and an internet address may leave LEAVES_PER_DAY times a day, so nobody can make the board forget installs in bulk.
const LEAVES_PER_DAY = 3;
async function installLeave(req, env) {
  const body = await readBody(req);
  const cidRaw = String(body.cid || ""), key = String(body.key || ""), uid = String(body.usage_id || "");
  if (!/^[a-f0-9]{32}$/.test(cidRaw) || !/^[a-f0-9]{64}$/.test(key) || (uid && !/^[0-9a-f]{32}$/.test(uid))) return fail(400, "bad request");
  if (!(await allowance(env, "leave_ip", await ipKey(req, env, "leave"), Number(env.LEAVES_PER_DAY || LEAVES_PER_DAY))))
    return fail(429, "too many today");
  const cid = await sha256(cidRaw), kh = await sha256(key);
  const row = await env.DB.prepare("SELECT key FROM install_keys WHERE cid = ?").bind(cid).first();
  // an install that never sent its secret (older versions) proves it with this first one
  if (row && !sameText(row.key, kh)) return fail(403, "this install can't be confirmed");
  const gone = "gone-" + randomHex(8);
  // d11 (owner 2026-11-30): what this install shared stays, with its id removed - campaign zones, unrecognized mod
  // lines, Mod Book ratings and map ranks. Its Count me ID and its error reports are deleted: an error report only
  // this install sent goes; one other installs sent too keeps their count, without this install.
  const stmts = ["campaign_zones", "unmatched_mods", "mod_votes", "map_votes"]
    .map((t) => env.DB.prepare(`UPDATE OR IGNORE ${t} SET cid = ? WHERE cid = ?`).bind(gone, cid));
  stmts.push(env.DB.prepare(`DELETE FROM app_errors WHERE sig IN (SELECT sig FROM app_error_installs WHERE cid = ?1)
    AND sig NOT IN (SELECT sig FROM app_error_installs WHERE cid <> ?1)`).bind(cid));
  stmts.push(...["contributors", "app_error_installs", "install_keys"]
    .map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE cid = ?`).bind(cid)));
  if (uid) stmts.push(env.DB.prepare("DELETE FROM usage_pings WHERE pid = ?").bind(await sha256(uid)));
  await env.DB.batch(stmts);
  return json({ ok: true });
}

async function modBatch(req, env) {
  const body = await readBody(req);
  const cidRaw = String(body.cid || "");
  if (!/^[a-f0-9]{32}$/.test(cidRaw)) return fail(400, "bad cid");
  // 2.89.3: made-up install ids can't flood it - BATCHES_PER_DAY batches and NEW_CIDS_PER_DAY new installs per address
  const ipk = await ipKey(req, env, "batch");
  if (!(await allowance(env, "batch_ip", ipk, Number(env.BATCHES_PER_DAY || 60)))) return fail(429, "too many today");
  const known = await env.DB.prepare("SELECT 1 AS x FROM contributors WHERE cid = ?").bind(await sha256(cidRaw)).first();
  if (!known && !(await allowance(env, "new_cid_ip", ipk, Number(env.NEW_CIDS_PER_DAY || 3)))) return fail(429, "too many new installs today");
  const league = String(body.league || "").slice(0, 60);
  const cid = await sha256(cidRaw), t = now();
  const seen = await env.DB.prepare("SELECT last FROM contributors WHERE cid = ?").bind(cid).first();
  if (seen && t - seen.last < BATCH_EVERY) return fail(429, "too soon");
  const stmts = [env.DB.prepare(`INSERT INTO contributors (cid, last, batches) VALUES (?1, ?2, 1)
    ON CONFLICT(cid) DO UPDATE SET last = ?2, batches = batches + 1`).bind(cid, t)];
  // the install's secret, kept hashed from its first batch on: Leave needs it (a second one never replaces it)
  if (/^[a-f0-9]{64}$/.test(String(body.key || "")))
    stmts.push(env.DB.prepare("INSERT OR IGNORE INTO install_keys (cid, key, at) VALUES (?, ?, ?)").bind(cid, await sha256(String(body.key)), t));
  // 3.4.1 owner (compliance): prices, bases and gem prices from trade-site searches are no longer taken
  for (const v of (Array.isArray(body.maps) ? body.maps : []).slice(0, MAX_VOTES)) {   // 2.32.0: map ranks
    const name = String(v?.name ?? "").trim();
    if (!name || name.length > 80) continue;
    if (v.rank === null) stmts.push(env.DB.prepare("DELETE FROM map_votes WHERE name = ? AND cid = ?").bind(name, cid));
    else if (MAP_RANKS.includes(v.rank)) stmts.push(env.DB.prepare(`INSERT INTO map_votes (name, cid, rank, updated)
      VALUES (?1, ?2, ?3, ?4) ON CONFLICT(name, cid) DO UPDATE SET rank = ?3, updated = ?4`).bind(name, cid, v.rank, t));
  }
  for (const z of (Array.isArray(body.zones) ? body.zones : []).slice(0, 100)) {   // 2.77.0: campaign zones
    const act = String(z?.act ?? ""), zone = String(z?.zone ?? "").trim(), after = String(z?.after ?? "").trim();
    const level = Math.floor(Number(z?.level) || 0);
    // 2.89.3: a zone name is letters, digits, spaces and ' , . - only (it can reach the guide pack)
    if (!/^(\d|i\d)$/.test(act) || !okText(zone) || !ZONE_TEXT.test(zone) || (after && !ZONE_TEXT.test(after)) ||
        after.length > 80 || level < 0 || level > 100) continue;
    stmts.push(env.DB.prepare(`INSERT INTO campaign_zones (act, zone, cid, after, level, updated)
      VALUES (?1, ?2, ?3, ?4, ?5, ?6) ON CONFLICT(act, zone, cid) DO UPDATE SET after = ?4, level = ?5, updated = ?6`)
      .bind(act, zone, cid, after, level, t));
  }
  for (const u of (Array.isArray(body.unmatched) ? body.unmatched : []).slice(0, 100)) {   // 2.121.1
    const text = String(u?.text ?? "").trim(), base = String(u?.base ?? "").trim();
    if (!UNMATCHED_TEXT.test(text) || (base && !BASE_TEXT.test(base))) continue;
    stmts.push(env.DB.prepare(`INSERT INTO unmatched_mods (text, cid, base, updated) VALUES (?1, ?2, ?3, ?4)
      ON CONFLICT(text, cid) DO UPDATE SET base = ?3, updated = ?4`).bind(text, cid, base, t));
  }
  let votes = 0;
  for (const v of (Array.isArray(body.votes) ? body.votes : []).slice(0, MAX_VOTES)) {
    if (!KEY.test(String(v?.key ?? ""))) continue;
    if (v.value === null) stmts.push(env.DB.prepare("DELETE FROM mod_votes WHERE key = ? AND cid = ?").bind(v.key, cid));
    else if (VOTE.includes(v.value)) stmts.push(env.DB.prepare(`INSERT INTO mod_votes (key, cid, value, updated)
      VALUES (?1, ?2, ?3, ?4) ON CONFLICT(key, cid) DO UPDATE SET value = ?3, updated = ?4`).bind(v.key, cid, v.value, t));
    else continue;
    votes++;
  }
  await env.DB.batch(stmts);
  return json({ ok: true, prices: 0, votes });
}

// 3.4.1 owner (compliance): no pooled prices any more - only how many installs share, for Settings › About
async function modStats(url, env) {
  const league = String(url.searchParams.get("league") || "").slice(0, 60);
  const active = (await env.DB.prepare("SELECT COUNT(*) AS n FROM contributors WHERE last >= ?").bind(now() - 7 * 86400).first()).n;
  return json({ league, stats: [], players: (await env.DB.prepare("SELECT COUNT(*) AS n FROM contributors").first()).n, active });
}

// UI overhaul: the usage count. The app sends a random id made on that PC (not an account, name or address);
// only its sha256 and the time it was last seen are kept; ids not seen for 30 days are dropped.
// 3.3.0: an honest count - only the app at 3.1 or newer counts: those versions ping only after you say yes.
// 3.3.0: the download count. One row per day, kind and app version; no id, no address, so it can't point at anyone.
const DOWNLOADS = { "/mods/stats": "mod prices", "/mods/ratings": "mod ratings", "/maps/ratings": "map ranks",
  "/gems": "gem prices", "/official": "official strats", "/campaign/zones": "campaign zones", "/lb": "leaderboards", "/events": "calendar events" };
const DOWNLOAD_DAYS = 90, DOWNLOAD_VERSIONS = 40;      // made-up version names can't fill the table
function appVersion(ua) {
  const m = /^StashOfExile2\/(\d{1,2}\.\d{1,3}\.\d{1,3})(?!\d)/.exec(String(ua ?? ""));
  return m ? m[1] : "other";
}
// Free plan: a (day, kind, version) row this isolate already wrote exists for the rest of the day, so the check that
// reads the day's rows runs once per version, not on every download.
let countedDay = "";
const countedRows = new Set();
async function countDownload(req, env, path) {
  const what = DOWNLOADS[path];
  if (!what || req.method !== "GET") return false;
  try {
    const day = today();
    if (countedDay !== day) { countedDay = day; countedRows.clear(); }
    let v = appVersion(req.headers.get("User-Agent"));
    const known = countedRows.has(`${what}|${v}`);
    if (v !== "other" && !known) {                 // a version not seen today counts as "other" once the day is full
      const seen = await env.DB.prepare(`SELECT (SELECT COUNT(*) FROM downloads WHERE day = ?1 AND what = ?2 AND v = ?3) AS has,
        (SELECT COUNT(*) FROM downloads WHERE day = ?1 AND what = ?2) AS n`).bind(day, what, v).first();
      if (!seen?.has && (seen?.n ?? 0) >= DOWNLOAD_VERSIONS) v = "other";
    }
    await env.DB.prepare(`INSERT INTO downloads (day, what, v, n) VALUES (?1, ?2, ?3, 1)
      ON CONFLICT(day, what, v) DO UPDATE SET n = n + 1`).bind(day, what, v).run();
    countedRows.add(`${what}|${v}`);
  } catch (_e) { return false; }                  // counting never stops a download
  return true;
}
async function downloadList(env, me) {
  if (!me?.admin) return fail(403, "not allowed");
  const rows = await env.DB.prepare("SELECT day, what, v, n FROM downloads ORDER BY day DESC, what, v LIMIT 2000").all();
  return json({ downloads: rows.results });
}

// ------------------------------------------------------------------ events, 3.3.0: the Calendar
// Leagues, Twitch Drops campaigns, events and races. Anyone may read the live ones, with no account. Only those
// canPostEvents allows may add, change or delete one: admins today. A contributor rank, if one is ever added, is
// one more line in that function and nowhere else.
const EVENT_KINDS = ["league", "drops", "event", "race", "sale"];
const EVENT_NAME_MAX = 60, EVENT_NOTE_MAX = 400, EVENT_LINK_MAX = 300, EVENT_KEEP_DAYS = 30, EVENT_LIST_MAX = 200;
const EVENT_FAR = 3 * 366 * 86400;                    // nothing is planned more than three years out
const canPostEvents = (me) => !!me && !me.banned && !!me.admin;
function eventProblem(d, nowSecs) {
  if (!d || typeof d !== "object" || Array.isArray(d)) return "bad event";
  if (!EVENT_KINDS.includes(d.kind)) return "pick a kind: league, drops, event, race or sale";
  const name = String(d.name ?? "").replace(/\s+/g, " ").trim();
  if (!name) return "it needs a name";
  if (name.length > EVENT_NAME_MAX) return `the name is over ${EVENT_NAME_MAX} letters`;
  const bad = typedProblem(name) || typedProblem(String(d.note ?? ""));
  if (bad) return bad;
  if (String(d.note ?? "").length > EVENT_NOTE_MAX) return "the note is too long";
  if (!Number.isInteger(d.start) || d.start <= 0 || Math.abs(d.start - nowSecs) > EVENT_FAR) return "that start is not a real date";
  const end = d.end ?? 0;
  if (!Number.isInteger(end) || end < 0 || (end && end < d.start) || end > d.start + EVENT_FAR) return "it ends before it starts";
  const link = String(d.link ?? "");
  const linkWhy = link ? linkCheck(link, "event") : LINK_OK;
  if (linkWhy !== LINK_OK || link.length > EVENT_LINK_MAX)
    return "the link must start with https://" + ([LINK_OK, "Use https://"].includes(linkWhy) ? "" : ". " + linkWhy);
  return null;
}
const eventClean = (d) => ({ kind: d.kind, name: String(d.name).replace(/\s+/g, " ").trim(), start: d.start,
  end: d.end ?? 0, link: String(d.link ?? ""), note: String(d.note ?? "").trim() });
const eventOut = (r) => ({ id: `b${r.id}`, kind: r.kind, name: r.name, start: r.start, end: r.end, link: r.link,
  note: r.note, by: "StashOfExile2" });
async function eventList(env) {
  const since = now() - EVENT_KEEP_DAYS * 86400;
  const rows = await env.DB.prepare(`SELECT id, kind, name, start, end, link, note FROM events
    WHERE status = 'live' AND (start >= ?1 OR end >= ?1) ORDER BY start LIMIT ${EVENT_LIST_MAX}`).bind(since).all();
  return json({ events: rows.results.map(eventOut) });
}
async function eventDrafts(env, me) {
  if (!canPostEvents(me)) return fail(403, "admins only");
  const rows = await env.DB.prepare(`SELECT id, kind, name, start, end, link, note, source FROM events
    WHERE status = 'draft' ORDER BY at DESC LIMIT ${EVENT_LIST_MAX}`).all();
  return json({ events: rows.results.map((r) => ({ ...eventOut(r), source: r.source })) });
}
async function eventSave(req, env, me, id = 0) {
  if (!canPostEvents(me)) return fail(403, "admins only");
  const d = await readBody(req);
  const why = eventProblem(d, now()) || (d.link ? await scanProblem(env, [String(d.link)]) : null);
  if (why) return fail(400, why);
  const e = eventClean(d);
  if (id) {                                           // a change, or an admin approving a draft: it goes live
    const done = await env.DB.prepare(`UPDATE events SET kind = ?1, name = ?2, start = ?3, end = ?4, link = ?5, note = ?6,
      status = 'live', by_id = ?7, at = ?8 WHERE id = ?9`)
      .bind(e.kind, e.name, e.start, e.end, e.link, e.note, me.id, now(), id).run();
    if (!done?.meta?.changes) return fail(404, "no such event");
    await uncache("/events");                         // this data centre shows it immediately; others within 10 minutes
    return json({ event: eventOut({ id, ...e }) });
  }
  const made = await env.DB.prepare(`INSERT INTO events (kind, name, start, end, link, note, status, by_id, at)
    VALUES (?1, ?2, ?3, ?4, ?5, ?6, 'live', ?7, ?8)`).bind(e.kind, e.name, e.start, e.end, e.link, e.note, me.id, now()).run();
  await uncache("/events");
  return json({ event: eventOut({ id: made?.meta?.last_row_id, ...e }) }, 201);
}
// 3.5.0 owner: Save as draft. An admin's edits to a draft stay a draft: players never see it and it stays in Drafts
async function eventKeepDraft(req, env, me, id) {
  if (!canPostEvents(me)) return fail(403, "admins only");
  const d = await readBody(req);
  const why = eventProblem(d, now()) || (d.link ? await scanProblem(env, [String(d.link)]) : null);
  if (why) return fail(400, why);
  const e = eventClean(d);
  const done = await env.DB.prepare(`UPDATE events SET kind = ?1, name = ?2, start = ?3, end = ?4, link = ?5, note = ?6,
    by_id = ?7, at = ?8 WHERE id = ?9 AND status = 'draft'`)
    .bind(e.kind, e.name, e.start, e.end, e.link, e.note, me.id, now(), id).run();
  if (!done?.meta?.changes) return fail(404, "no such draft");
  return json({ event: eventOut({ id, ...e }) });
}
async function eventDelete(env, me, id) {
  if (!canPostEvents(me)) return fail(403, "admins only");
  // a draft the board made from Steam news is kept as dismissed, so the next check does not draft it again
  const kept = await env.DB.prepare("UPDATE events SET status = 'dismissed', at = ?2 WHERE id = ?1 AND status = 'draft' AND source <> ''")
    .bind(id, now()).run();
  if (kept?.meta?.changes) return json({ ok: true });            // a draft: players never saw it
  const done = await env.DB.prepare("DELETE FROM events WHERE id = ?1 AND status <> 'dismissed'").bind(id).run();
  if (!done?.meta?.changes) return fail(404, "no such event");
  await uncache("/events"); return json({ ok: true });
}

// 3.3.0 owner: Steam's public news feed, GGG's own posts only, read by the board for Path of Exile 1 and 2.
// A post about Twitch Drops, a league's date, a race or an event becomes a DRAFT. Nothing a draft says reaches a
// user until an admin opens it, checks the day and time, and saves it. No Twitch page and no Twitch login is used.
const STEAM_APPS = [[238960, "Path of Exile"], [2694490, "Path of Exile 2"]];
const STEAM_FEED = "steam_community_announcements";       // the developer's own posts, never the press feeds
const STEAM_EVERY = 6 * 3600, STEAM_FRESH = 21 * 86400, STEAM_MAX_NEW = 10, STEAM_KEEP = 180 * 86400;
const STEAM_TOP = 600, STEAM_LONG = 6000;                 // a post's start is in its first lines; its end can be further down
const STEAM_NOT = /\b(sale|mystery box|microtransactions?|supporter packs?|soundtrack|concept art|showcase|patch notes?|vods?|statistics|stats|winners|runners-up|highlights|interview|what we.re working on|competition|skill effects|kirac.s vault|vault pass|armour sets?|pets?)\b/i;
const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
function steamKind(title) {
  const t = String(title ?? "");
  if (/twitch drops/i.test(t)) return "drops";
  if (STEAM_NOT.test(t)) return null;
  if (/\b(race|gauntlet|qualifier)\b/i.test(t) && /\b(begins?|starts?|going live|has begun|on [A-Z][a-z]+ \d)/i.test(t)) return "race";
  if (/\bevent\b/i.test(t) && /\b(play|begins?|starts?)\b/i.test(t)) return "event";
  if (/^play .+ on /i.test(t) || /\breleases? on\b/i.test(t) || /\bexpansion timeline\b/i.test(t) ||
      /\b(is|are) now (live|available)\b/i.test(t)) return "league";
  return null;
}
// "on November 13 PST", "June 25th PDT", "Tomorrow": the day a title names, at 20:00 UTC, or the post's own time.
// The hour is a guess on purpose: the admin sets it before the draft goes live.
// 3.3.0 owner: GGG names a time in its own zone, "1pm PST" or "11am NZDT". The board turns it into one moment, so
// every app shows it in that player's own time. Hours from UTC; PT, ET and NZT follow daylight saving.
const TZ_HOURS = { pst: -8, pdt: -7, mst: -7, mdt: -6, cst: -6, cdt: -5, est: -5, edt: -4, utc: 0, gmt: 0, bst: 1,
  cet: 1, cest: 2, aest: 10, aedt: 11, nzst: 12, nzdt: 13 };
function tzHours(zone, ms) {
  const z = String(zone).toLowerCase();
  if (z in TZ_HOURS) return TZ_HOURS[z];
  const d = new Date(ms), mo = d.getUTCMonth();               // March to October is summer up north
  const north = mo > 2 && mo < 10;
  if (z === "pt") return north ? -7 : -8;
  if (z === "et") return north ? -4 : -5;
  if (z === "nzt") return north ? 12 : 13;
  return null;
}
const TIME_RE = /\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\s*\(?\s*(PST|PDT|PT|MST|MDT|CST|CDT|EST|EDT|ET|UTC|GMT|BST|CET|CEST|AEST|AEDT|NZST|NZDT|NZT)\b/i;
// -> {h, m, zone, said} from a post's title or text: the first time with a zone
function steamTime(text) {
  const m = TIME_RE.exec(String(text ?? ""));
  if (!m) return null;
  let h = Number(m[1]);
  const min = Number(m[2] ?? 0), ap = (m[3] ?? "").toLowerCase().replace(/\./g, "");
  if (!ap && !m[2]) return null;                              // "13 PST" is a date's day: a time has am, pm or minutes
  if (h > 23 || min > 59 || (ap && h > 12)) return null;
  if (ap === "pm" && h < 12) h += 12;
  if (ap === "am" && h === 12) h = 0;
  return { h, m: min, zone: m[4], said: m[0].replace(/[()]/g, "").replace(/\s+/g, " ").trim() };
}
function steamStart(title, posted, body = "") {
  const t = String(title ?? "");
  const d = new Date(posted * 1000);
  const tm = steamTime(t) ?? steamTime(body);
  const at = (y, mo, day) => {                                // the day, at GGG's stated time, else 20:00 UTC
    if (!tm) return Date.UTC(y, mo, day, 20) / 1000;
    const off = tzHours(tm.zone, Date.UTC(y, mo, day));
    return off === null ? Date.UTC(y, mo, day, 20) / 1000 : Date.UTC(y, mo, day, tm.h - off, tm.m) / 1000;
  };
  if (/\btomorrow\b/i.test(t)) return Math.floor(at(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + 1));
  const m = new RegExp(`\\b(${MONTHS.join("|")})\\s+(\\d{1,2})(?:st|nd|rd|th)?\\b`, "i").exec(t) ??
    new RegExp(`\\b(${MONTHS.join("|")})\\s+(\\d{1,2})(?:st|nd|rd|th)?\\b`, "i").exec(String(body ?? ""));
  if (!m) return posted;
  const month = MONTHS.indexOf(m[1].toLowerCase()), day = Number(m[2]);
  if (day < 1 || day > 31) return posted;
  let s = at(d.getUTCFullYear(), month, day);
  if (s < posted - 300 * 86400) s = at(d.getUTCFullYear() + 1, month, day);   // a December post about January
  return Math.floor(s);
}
// owner, 23 Dec 2026: Twitch Drops last days, and GGG's post says from when until when. Their own ways to write it:
// "End Time: 3am Dec 26 PST", "8:30PM December 10th PST", "December 20th 01:59 AM PST". The first start is the
// campaign's start, the last end its end. No day, time and zone together: 0, not a guess.
const STEAM_END_MAX = 60 * 86400;
const STEAM_DAY = new RegExp(`\\b(${MONTHS.join("|")}|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?\\b`, "i");
// Every "<word> Time:" in a post as a moment, from `after` (not counted) to 60 days on
function steamTimes(body, word, after) {
  const text = String(body ?? "").replace(/\[[^\]]{0,200}\]|<[^<>]{0,200}>|\*\*/g, " ").replace(/\s+/g, " ");
  const from = new Date(after * 1000), out = [];
  for (const m of text.matchAll(new RegExp(`\\b${word} Time\\s*:\\s*(?=([^()]{1,60}))`, "gi"))) {
    const said = m[1].split(/\b(?:Start|End) Time\b/i)[0];
    const d = STEAM_DAY.exec(said), t = /\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b/i.exec(said);
    const z = new RegExp(`\\b(${Object.keys(TZ_HOURS).join("|")}|pt|et|nzt)\\b`, "i").exec(said);
    if (!d || !t || !z) continue;
    const month = MONTHS.findIndex((n) => n.startsWith(d[1].toLowerCase().slice(0, 3)));
    const date = Number(d[2]), h = Number(t[1]), min = Number(t[2] ?? 0);
    if (date < 1 || date > 31 || h < 1 || h > 12 || min > 59) continue;
    const hour = h % 12 + (t[3].toLowerCase() === "pm" ? 12 : 0);
    for (const year of [from.getUTCFullYear(), from.getUTCFullYear() + 1]) {       // December's drops end in January
      if (new Date(Date.UTC(year, month, date)).getUTCMonth() !== month) continue;    // February 31st
      const at = Date.UTC(year, month, date, hour - tzHours(z[1], Date.UTC(year, month, date)), min) / 1000;
      if (at > after && at <= after + STEAM_END_MAX) out.push(at);
    }
  }
  return out;
}
const steamEnd = (body, start) => Math.max(0, ...steamTimes(body, "End", start));
const dropsStart = (body, posted) => { const t = steamTimes(body, "Start", posted); return t.length ? Math.min(...t) : 0; };
function steamDrafts(appid, items, nowSecs) {
  const out = [];
  for (const it of Array.isArray(items) ? items.slice(0, 60) : []) {
    if (!it || it.feedname !== STEAM_FEED || typeof it.title !== "string" || !/^\d{1,24}$/.test(String(it.gid ?? ""))) continue;
    if (!Number.isInteger(it.date) || it.date > nowSecs + 86400 || it.date < nowSecs - STEAM_FRESH) continue;
    const kind = steamKind(it.title);
    const name = it.title.replace(/\s+/g, " ").trim().slice(0, EVENT_NAME_MAX).trim();
    if (!kind || !name || textProblem(name)) continue;
    const all = String(it.contents ?? ""), body = all.slice(0, STEAM_TOP);
    const tm = steamTime(it.title) ?? steamTime(body);
    const start = (kind === "drops" && dropsStart(all, it.date)) || steamStart(it.title, it.date, body);
    out.push({ kind, name, start, end: kind === "drops" ? steamEnd(all, start) : 0, source: `steam:${it.gid}`,
      link: `https://store.steampowered.com/news/app/${appid}`,
      note: tm ? `GGG's time: ${tm.said}.` : "From Steam news. The time can change: check the link." });
  }
  return out;
}
// n20261130za owner (Free plan): /patchnotes is the same for every app, so it is kept in Cloudflare's cache and one
// snapshot row. Patch day then costs requests only, not a meta read per app. New notes drop both.
const PATCH_SNAP_SECS = 3600;
async function patchUnsnap(env) {
  try { await env.DB.prepare("DELETE FROM snapshots WHERE k = '/patchnotes'").run(); } catch (_e) { /* it expires on its own */ }
  await uncache("/patchnotes");
}
async function steamCheck(env, force = false) {
  const last = Number(await metaGet(env, "steam_at")) || 0;
  if (!force && now() - last < STEAM_EVERY) return { checked: false, added: 0 };
  await metaSet(env, "steam_at", now());                // set first: two requests at the same time make one check
  let added = 0, read = 0;
  for (const [appid] of STEAM_APPS) {
    let items = [];
    try {
      const res = await fetch(`https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=${appid}&count=40&maxlength=${STEAM_LONG}&feeds=${STEAM_FEED}`,
        { headers: { "User-Agent": "StashOfExile2-board (contact: stashofexile@gmail.com)" } });
      if (!res.ok) continue;
      items = (await res.json())?.appnews?.newsitems ?? [];
      read += 1;
    } catch (_e) { continue; }                          // Steam is down: the next check tries again
    if (String(appid) === "2694490") {                  // 3.3.0 owner: big patches' notes are on Steam too
      const all = items.filter((it) => /\b(patch notes?|hotfix)\b/i.test(it?.title ?? ""))
        .map((it) => ({ title: patchText(it.title), url: patchText(it.url ?? ""), at: Number(it.date) || 0 }));
      const found = [];
      for (const f of all) if (!(await scanProblem(env, [f.url]))) found.push(f);     // A34: off unless LINK_SCAN is "1"
      if (found.length) {
        const kept = JSON.parse((await metaGet(env, "patch_notes")) || "[]");
        const m = patchMerge(kept, found, now(), await patchHidden(env));
        if (m.added) {
          await metaSet(env, "patch_notes", JSON.stringify(m.list));
          await metaSet(env, "patch_new_at", now());
          await patchUnsnap(env);                         // n20261130za: every app sees the new notes within 10 minutes
        }
        await metaSet(env, "patch_read_at", now());
      }
    }
    for (const d of steamDrafts(appid, items, now())) {
      if (added >= STEAM_MAX_NEW) break;
      const has = await env.DB.prepare("SELECT end, by_id FROM events WHERE source = ?1 LIMIT 1").bind(d.source).all();
      if (has.results.length) {                           // no end yet, and no admin has changed it: the post's end goes in
        if (d.end && !has.results[0].end && !has.results[0].by_id) {
          await env.DB.prepare("UPDATE events SET end = ?2 WHERE source = ?1 AND end = 0 AND by_id = '' AND start < ?2")
            .bind(d.source, d.end).run();
          await uncache("/events");
        }
        continue;
      }
      // 3.3.0 owner: posted on its own unless AUTO_EVENTS is "0". An admin can still change or delete it
      const status = env.AUTO_EVENTS === "0" ? "draft" : "live";
      await env.DB.prepare(`INSERT INTO events (kind, name, start, end, link, note, status, source, by_id, at)
        VALUES (?1, ?2, ?3, ?9, ?4, ?5, ?8, ?6, '', ?7)`).bind(d.kind, d.name, d.start, d.link, d.note, d.source, now(), status, d.end).run();
      added += 1;
    }
  }
  await env.DB.prepare("DELETE FROM events WHERE status IN ('draft', 'dismissed') AND at < ?1").bind(now() - STEAM_KEEP).run();
  return { checked: true, added, read };
}
// r75 owner: the Stash Tab Sale. GGG runs one every 3 weeks, Friday 00:00 UTC to Tuesday 00:00 UTC (June 19, 2026
// and every 21 days since). r77 owner: an admin can only confirm a sale he can see in the shop, so the board drafts it
// once its start time has come, while it runs; it reaches players only once an admin confirms it (always a draft,
// whatever AUTO_EVENTS says). A dismissed one is not drafted again. The game's log says nothing about sales.
const SALE_ANCHOR = Date.UTC(2026, 5, 19) / 1000, SALE_EVERY = 21 * 86400, SALE_LASTS = 4 * 86400;
const SALE_NEAR = 3 * 86400;
// n20261204h owner: the 3 weeks count from the last sale an admin posted that has started; June 19 until there is one
function saleNext(nowSecs, anchor = SALE_ANCHOR) {
  const n = Math.ceil((nowSecs - SALE_LASTS - anchor) / SALE_EVERY);
  return anchor + Math.max(0, n) * SALE_EVERY;
}
async function saleAnchor(env) {
  const row = await env.DB.prepare("SELECT MAX(start) AS s FROM events WHERE kind = 'sale' AND status = 'live' AND start <= ?1")
    .bind(now()).all();
  return Number(row.results[0]?.s) || SALE_ANCHOR;
}
async function saleCheck(env) {
  const start = saleNext(now(), await saleAnchor(env));
  if (now() < start || now() >= start + SALE_LASTS) return { drafted: false };   // only while it runs
  const near = await env.DB.prepare("SELECT 1 AS x FROM events WHERE kind = 'sale' AND ABS(start - ?1) < ?2 LIMIT 1")
    .bind(start, SALE_NEAR).all();
  if (near.results.length) return { drafted: false };
  await env.DB.prepare(`INSERT INTO events (kind, name, start, end, link, note, status, source, by_id, at)
    VALUES ('sale', 'Stash Tab Sale', ?1, ?2, '', 'Estimated from the 3-week pattern.', 'draft', ?3, '', ?4)`)
    .bind(start, start + SALE_LASTS, `sale:${start}`, now()).run();
  return { drafted: true, start };
}
async function eventCheckNow(env, me) {
  if (!canPostEvents(me)) return fail(403, "admins only");
  return json(await steamCheck(env, true));
}
// events: end

// ------------------------------------------------------------------ 3.3.0 owner: patch notes, from Steam
// 3.4.1 owner (outside audits): neither the board nor any app reads the game's website. Notes come from the game's
// Steam news feed, steamCheck, and since A91 from the SoE2 bot's posts, patchBotSend. Since the owner's OK of 21 Dec
// 2026 they also come from GGG Tracker's public RSS feed, gggCheck: the board reads that feed, never the game's
// website, and keeps only the title, link and date of GGG's own patch posts. A notes list is only added to, but for a post an
// admin hides.
// A post naming a 3.x version is Path of Exile 1 and is left out. GET /patchnotes: the list, for everyone.
// patch notes: start
const PATCH_KEEP = 60, PATCH_QUIET = 7 * 86400;
const PATCH_IS = /\b(patch notes?|hotfix(es)?|restart)\b|\b\d+\.\d+\.\d+[a-z]?\b/i;
const PATCH_POE1 = /\b3\.\d+\.\d+[a-z]?\b/;
function patchIsPoe2(title) {
  const t = String(title ?? "");
  return PATCH_IS.test(t) && !PATCH_POE1.test(t);
}
// One left-to-right pass, so even deeply nested tags cost linear time: each ">" drops everything back to its "<".
// A "<" with no ">" after it stays as text.
function stripTags(t) {
  if (!t.includes("<")) return t;                  // (most titles, links and dates: no work, nothing built)
  const out = [], open = [];
  for (const ch of t) {
    if (ch === "<") { open.push(out.length); out.push(ch); }
    else if (ch === ">" && open.length) out.length = open.pop();
    else out.push(ch);
  }
  return out.join("");
}
// Plain text for the app (shown as text, never as HTML). Tags come out until none are left, so "<scr<b>ipt>" can't
// leave a tag behind; &amp; is decoded last, so "&amp;lt;" stays "&lt;" and never turns into "<".
function patchText(s) {
  let t = String(s ?? "").replace(/<!\[CDATA\[|\]\]>/g, "");     // (no cap: a link must never be cut short)
  t = stripTags(t);
  return t.replace(/&quot;/g, "\"").replace(/&#0?39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/&amp;/g, "&").trim();
}
// The kept list plus what is new, newest first, never dropping one that was kept unless an admin hid it
// One patch posted twice is one entry: the same version in the title, or the same address
function patchKey(n) {
  const v = /\b(\d+\.\d+\.\d+[a-z]?)\b/.exec(n.title ?? "");
  const hot = /\bhotfix\s*(\d+)?/i.exec(n.title ?? "");
  return v ? `v${v[1].toLowerCase()}${hot ? " hotfix " + (hot[1] ?? "") : ""}` : n.url;
}
// Owner, 23 Dec 2026: GGG took a patch post down and the list kept it. GGG Tracker keeps a post that was taken down,
// and nothing asks GGG's website, so an admin hides it. The hidden address never comes back, nor does another copy
// of the same patch posted before it was hidden. The patch posted again later is a new post and gets in.
const PATCH_HIDE_KEEP = 40;
function patchIsHidden(n, hidden) {
  return (hidden ?? []).some((h) => h.url === n.url ||
    (patchKey(h) === patchKey(n) && Number(n.at) > 0 && Number(n.at) <= Number(h.until)));
}
async function patchHidden(env) {
  return JSON.parse((await metaGet(env, "patch_hidden")) || "[]");
}
// -> the list without that post and the hidden list with it, or null when the post isn't on the list
function patchHide(kept, hidden, url, nowSecs) {
  const row = (kept ?? []).find((n) => n.url === url);
  if (!row) return null;
  return { list: kept.filter((n) => n !== row),
    hidden: [{ url, title: row.title, until: nowSecs }, ...(hidden ?? []).filter((h) => h.url !== url)].slice(0, PATCH_HIDE_KEEP) };
}
function patchMerge(kept, found, nowSecs, hidden = []) {
  const by = new Map((kept ?? []).map((n) => [n.url, n]));
  const keys = new Set((kept ?? []).map(patchKey));
  let added = 0;
  for (const f of found ?? []) {
    if (!patchIsPoe2(f.title) || !linkOk(f.url, "news") || by.has(f.url) || keys.has(patchKey(f)) ||
        patchIsHidden(f, hidden)) continue;
    keys.add(patchKey(f));
    by.set(f.url, { title: f.title.slice(0, 160), url: f.url, at: f.at || nowSecs, seen: nowSecs });
    added++;
  }
  const list = [...by.values()].sort((a, b) => (b.at || 0) - (a.at || 0)).slice(0, PATCH_KEEP);
  return { list, added };
}
// A91, owner 17 Dec 2026: GGG's own forum posts, hotfixes included, reach the board from the SoE2 bot, which reads
// them from GGG's Discord announcements. The board still never asks GGG's website: it keeps the bot's title and link.
// Only pathofexile2.com links with a patch notes, hotfix or restart title get in; Path of Exile 1 never does.
const PATCH_BOT_TITLE = /\b(patch notes?|hotfix(es)?|restart)\b/i;
function patchBotPost(d) {
  if (!d || typeof d !== "object" || Array.isArray(d)) return { why: "bad post" };
  const title = patchText(d.title).slice(0, 160), url = patchText(d.url);
  if (!title || !PATCH_BOT_TITLE.test(title) || !patchIsPoe2(title)) return { why: "not a Path of Exile 2 patch post" };
  if (!/^https:\/\/(www\.)?pathofexile2\.com\//i.test(url) || !linkOk(url, "news")) return { why: "not a pathofexile2.com link" };
  const at = Math.floor(Number(d.at) || 0);
  return { note: { title, url, at: at > 0 ? at : 0 } };
}
// patch notes: end
async function patchBotSend(req, env) {
  const key = env.PATCH_BOT_KEY;
  if (!key || String(key).length < 32) return fail(503, "Patch posts aren't set up on the board yet.");
  const t = /^Bearer\s+(\S+)$/i.exec(req.headers.get("authorization") || "");
  if (!t || !sameText(t[1], key)) return fail(403, "not allowed");
  if (!(await allowance(env, "patch_bot", "bot", 200))) return fail(429, "too many patch posts today");
  let d;
  try { d = await readBody(req); } catch (_e) { return fail(400, "bad post"); }
  const { note, why } = patchBotPost(d);
  if (!note) return json({ added: 0, skipped: why });
  const kept = JSON.parse((await metaGet(env, "patch_notes")) || "[]");
  const m = patchMerge(kept, [note], now(), await patchHidden(env));
  if (m.added) {
    await metaSet(env, "patch_notes", JSON.stringify(m.list));
    await metaSet(env, "patch_new_at", now());
    await patchUnsnap(env);
  }
  return json({ added: m.added });
}
async function patchHideSend(req, env, me) {
  if (!me?.admin || me.banned) return fail(403, "admins only");
  let d;
  try { d = await readBody(req); } catch (_e) { return fail(400, "bad post"); }
  const kept = JSON.parse((await metaGet(env, "patch_notes")) || "[]");
  const h = patchHide(kept, await patchHidden(env), String(d?.url ?? ""), now());
  if (!h) return fail(404, "That post isn't on the list.");
  await metaSet(env, "patch_hidden", JSON.stringify(h.hidden));     // first: a read in between can't bring it back
  await metaSet(env, "patch_notes", JSON.stringify(h.list));
  await patchUnsnap(env);
  return json({ hidden: 1 });
}
async function patchList(env, me) {
  const notes = JSON.parse((await metaGet(env, "patch_notes")) || "[]");
  const out = { notes };
  if (me?.admin) {                                        // admins: is the Steam feed still bringing notes?
    const read = Number(await metaGet(env, "patch_read_at")) || 0;
    out.quiet = now() - read > PATCH_QUIET;
  }
  return json(out);
}
// Owner, 21 Dec 2026: GGG Tracker by ccbrown, MIT, credited on About and in CREDITS.md. Once an hour the board reads
// the one feed that site offers and keeps GGG's own patch posts: title, link and date. Every field is untrusted, so
// each is plain text with a cap, and a link only from GGG's two sites. A refused, slow or broken read keeps the list
// as it was and waits for the next hour; nothing is tried again in between.
// ggg tracker: start
const GGG_RSS = "https://gggtracker.com/rss";
const GGG_EVERY = 55 * 60, GGG_MAX_BYTES = 1024 * 1024, GGG_MAX_ITEMS = 200, GGG_WAIT_MS = 10000;
const GGG_LINK = /^https:\/\/(?:pathofexile2\.com\/community\/|www\.pathofexile\.com\/forum\/view-(?:thread|post)\/)/;
const GGG_LINK_CHARS = /^[\x21-\x7e]{1,300}$/;
const GGG_FORUM_POE2 = /\b[0-2]\.\d+\.\d+[a-z]?\b/;   // that forum serves both games: a Path of Exile 2 version only
const GGG_BY = /^[A-Za-z0-9_]{2,40} - /;               // each title starts with the staff member's name
function gggTag(block, tag) {
  const open = block.indexOf(`<${tag}>`);
  if (open < 0) return "";
  const from = open + tag.length + 2, end = block.indexOf(`</${tag}>`, from);
  return end < 0 ? "" : block.slice(from, end);
}
// The feed's items, or null when it isn't a whole RSS feed. indexOf only, so any input costs linear time.
function gggItems(xml) {
  const t = typeof xml === "string" ? xml : "";
  if (!t || t.length > GGG_MAX_BYTES || !/<rss[\s>]/.test(t.slice(0, 2000)) || !t.includes("</channel>")) return null;
  const out = [];
  let pos = 0;
  while (out.length < GGG_MAX_ITEMS) {
    const s = t.indexOf("<item>", pos);
    if (s < 0) break;
    const e = t.indexOf("</item>", s);
    if (e < 0) return null;
    const b = t.slice(s + 6, e);
    pos = e + 7;
    out.push({ title: gggTag(b, "title").slice(0, 400), link: gggTag(b, "link").slice(0, 400),
      date: gggTag(b, "pubDate").slice(0, 60) });
  }
  return out;
}
// Only GGG's own Path of Exile 2 patch notes, hotfix and restart posts, as notes patchMerge takes
function gggKeep(items, nowSecs) {
  const found = [];
  for (const it of items ?? []) {
    const url = patchText(it?.link);
    if (!GGG_LINK_CHARS.test(url) || !GGG_LINK.test(url) || !linkOk(url, "news")) continue;
    const title = patchText(it?.title).replace(GGG_BY, "").slice(0, 160);
    if (!title || !PATCH_BOT_TITLE.test(title) || !patchIsPoe2(title)) continue;
    let host = "";
    try { host = new URL(url).hostname; } catch { continue; }
    if (host === "www.pathofexile.com" && !GGG_FORUM_POE2.test(title)) continue;   // the forum serves both games
    const ms = Date.parse(patchText(it?.date));
    const at = Number.isFinite(ms) ? Math.floor(ms / 1000) : 0;
    found.push({ title, url, at: at > 0 && at <= nowSecs + 86400 ? at : 0 });
  }
  return found;
}
async function gggCheck(env, force = false) {
  const last = Number(await metaGet(env, "ggg_at")) || 0;
  if (!force && now() - last < GGG_EVERY) return { checked: false, added: 0 };
  await metaSet(env, "ggg_at", now());                  // set first: one read an hour, whatever the answer
  let xml;
  try {
    const res = await fetch(GGG_RSS, { headers: { "User-Agent": "StashOfExile2-board (contact: stashofexile@gmail.com)",
      Accept: "application/rss+xml, application/xml" }, signal: AbortSignal.timeout(GGG_WAIT_MS) });
    if (res.status !== 200) return { checked: true, added: 0, status: res.status };     // a 4xx or 429 waits an hour
    if (Number(res.headers.get("content-length")) > GGG_MAX_BYTES) return { checked: true, added: 0, status: 200 };
    xml = await res.text();
  } catch (_e) { return { checked: true, added: 0, status: 0 }; }                       // down or slow: the next hour
  const items = gggItems(xml);
  if (!items) return { checked: true, added: 0, status: 200, broken: true };
  const found = [];
  for (const f of gggKeep(items, now())) if (!(await scanProblem(env, [f.url]))) found.push(f);
  await metaSet(env, "ggg_read_at", now());
  if (!found.length) return { checked: true, added: 0, status: 200 };
  const kept = JSON.parse((await metaGet(env, "patch_notes")) || "[]");
  const m = patchMerge(kept, found, now(), await patchHidden(env));
  if (m.added) {
    await metaSet(env, "patch_notes", JSON.stringify(m.list));
    await metaSet(env, "patch_new_at", now());
    await patchUnsnap(env);
  }
  return { checked: true, added: m.added, status: 200 };
}
// ggg tracker: end

// ------------------------------------------------------------------ 3.3.0 owner: data reports from Codex pages
// POST /reports, no account: a page, the row's ref, what is wrong, a note. The same row and kind again adds one to
// its count. GET /reports and POST /reports/:id are for admins: hide, fixed, dismiss, reopen. GET /reports/hidden is
// for every app: the rows an admin hid, which the app leaves out immediately.
const REPORT_PAGES = ["search", "ratemods", "maps", "library"];
const REPORT_KINDS = ["wrong", "missing", "removed", "other"];
const REPORT_ACTIONS = { hide: "hidden", fixed: "fixed", dismiss: "dismissed", reopen: "open" };
const REPORTS_PER_DAY = 30, REPORT_KEEP = 180 * 86400;
function reportProblem(d) {
  if (!d || typeof d !== "object" || Array.isArray(d)) return "bad report";
  if (!REPORT_PAGES.includes(d.page)) return "that page cannot be reported from";
  if (!REPORT_KINDS.includes(d.kind)) return "pick what is wrong";
  const ref = String(d.ref ?? "");
  if (!ref.trim() || ref.length > 300 || /[\u0000-\u001f]/.test(ref)) return "nothing to report";
  for (const [k, max] of [["item", 120], ["line", 300], ["note", 500], ["version", 30]]) {
    const v = d[k] ?? "";
    if (typeof v !== "string" || v.length > max || /[\u0000-\u0009\u000b-\u001f]/.test(v)) return `the ${k} is too long`;
  }
  return typedProblem(String(d.note ?? "")) || typedProblem(String(d.item ?? ""));
}
async function reportSend(req, env) {
  if (!/^application\/json/i.test(req.headers.get("content-type") || "") || req.headers.get("x-soe2") !== "1")
    return fail(400, "bad request");
  const d = await readBody(req);
  const why = reportProblem(d);
  if (why) return fail(400, why);
  if (!(await allowance(env, "report_ip", await ipKey(req, env, "report"), REPORTS_PER_DAY)))
    return fail(429, "That's a lot of reports today - try tomorrow.");
  await env.DB.prepare(`INSERT INTO data_reports (page, ref, kind, item, line, note, version, at)
    VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8) ON CONFLICT(page, ref, kind) DO UPDATE SET n = n + 1, at = ?8,
    note = CASE WHEN ?6 <> '' THEN ?6 ELSE note END, status = CASE WHEN status IN ('fixed', 'dismissed') THEN 'open'
    ELSE status END`).bind(d.page, String(d.ref).trim(), d.kind, String(d.item ?? "").trim(), String(d.line ?? "").trim(),
    String(d.note ?? "").trim(), String(d.version ?? ""), now()).run();
  return json({ ok: true }, 201);
}
async function reportList(env, me) {
  if (!canPostEvents(me)) return fail(403, "admins only");
  const rows = await env.DB.prepare(`SELECT id, page, ref, kind, item, line, note, version, n, status, at FROM data_reports
    WHERE status IN ('open', 'hidden') ORDER BY status = 'hidden', n DESC, at DESC LIMIT 500`).all();
  return json({ reports: rows.results });
}
async function reportAct(req, env, me, id) {
  if (!canPostEvents(me)) return fail(403, "admins only");
  const { action } = await readBody(req);
  const status = REPORT_ACTIONS[action];
  if (!status) return fail(400, "pick hide, fixed, dismiss or reopen");
  const done = await env.DB.prepare("UPDATE data_reports SET status = ?1, done_at = ?2 WHERE id = ?3")
    .bind(status, now(), id).run();
  if (!done?.meta?.changes) return fail(404, "no such report");
  return json({ ok: true, status });
}
async function reportHidden(env) {
  const rows = await env.DB.prepare("SELECT DISTINCT page, ref FROM data_reports WHERE status = 'hidden' LIMIT 5000").all();
  return json({ hidden: rows.results.map((r) => [r.page, r.ref]) });
}
// reports: end

function countedVersion(ua) {
  const m = /^StashOfExile2\/(\d+)\.(\d+)/.exec(String(ua ?? ""));
  return !!m && (Number(m[1]) > 3 || (Number(m[1]) === 3 && Number(m[2]) >= 1));
}

async function usagePing(req, env) {
  let body = {};
  try { body = await req.json(); } catch (_e) { return json({ error: "bad body" }, 400); }
  const raw = String(body?.id ?? "");
  if (!/^[0-9a-f]{32}$/.test(raw)) return json({ error: "bad id" }, 400);
  if (!countedVersion(req.headers.get("User-Agent"))) return usageCount(env);       // an older app: not counted
  const t = now(), pid = await sha256(raw);
  // a flood of made-up ids can't pad the count: 300 new ids a day per internet address (kept hashed). An id the board
  // already has only moves its own time, so it costs no rate-limit write (Free plan, owner 2026-11-30).
  const seen = await env.DB.prepare("SELECT 1 AS x FROM usage_pings WHERE pid = ?").bind(pid).first();
  if (!seen && !(await allowance(env, "usage", await ipKey(req, env, "usage"), 300))) return usageCount(env);   // keyed, like every limit
  await env.DB.prepare(`INSERT INTO usage_pings (pid, last, ok) VALUES (?1, ?2, 1)
                        ON CONFLICT(pid) DO UPDATE SET last = excluded.last, ok = 1`).bind(pid, t).run();
  return usageCount(env);
}

async function usageCount(env) {
  return cached("/usage/count", CACHE_SECS, () => snapshot(env, "/usage/count", CACHE_SECS, () => usageCountNow(env)));
}
async function usageCountNow(env) {
  const t = now();
  const online = (await env.DB.prepare("SELECT COUNT(*) AS n FROM usage_pings WHERE ok = 1 AND last >= ?").bind(t - 15 * 60).first()).n;
  const week = (await env.DB.prepare("SELECT COUNT(*) AS n FROM usage_pings WHERE ok = 1 AND last >= ?").bind(t - 7 * 86400).first()).n;
  return json({ online, week });
}

// Usage Statistics, owner 14 Dec 2026: one week's counts, no ID. See usagestats.js.
async function usageWeek(req, env) {
  let body = {};
  try { body = await req.json(); } catch (_e) { return json({ error: "bad body" }, 400); }
  const t = now();
  const week = typeof body?.week === "string" ? body.week.slice(0, 10) : isoWeek(t);
  const got = await usageAdd(env, body, await ipKey(req, env, "usage_week", week), t, USAGE_NAMES);
  return got.ok ? json({ ok: true }) : json({ error: got.error }, 400);
}

async function usageAdmin(env, me) {
  if (!me?.admin) return fail(403, "admins only");
  return json(await usageTotals(env, now()));
}

const MAP_MIN_VOTERS = 2;                     // 3.3.0 owner: a map's rank shows once 2 or more players voted
async function mapRatings(env) {
  const rows = await env.DB.prepare("SELECT name, rank, COUNT(*) AS n FROM map_votes GROUP BY name, rank").all();
  const by = {};
  for (const r of rows.results) (by[r.name] ??= {})[r.rank] = r.n;
  const enough = (ranks) => Object.values(ranks).reduce((a, b) => a + b, 0) >= MAP_MIN_VOTERS;
  return json({ maps: Object.entries(by).filter(([, ranks]) => enough(ranks)) });
}

// 2.77.0: zones players' logs showed that their guide pack didn't have - pooled for tools/build_guide.py
async function campaignZones(env) {
  const rows = await env.DB.prepare(`SELECT act, zone, COUNT(*) AS n, ROUND(AVG(level)) AS level FROM campaign_zones
    GROUP BY act, zone HAVING COUNT(*) >= 3`).all();
  const after = await env.DB.prepare(`SELECT act, zone, after, COUNT(*) AS n FROM campaign_zones GROUP BY act, zone, after
    ORDER BY n DESC`).all();
  const best = {};
  for (const a of after.results) best[a.act + "|" + a.zone] ??= a.after;
  return json({ zones: rows.results.map((r) => ({ act: r.act, zone: r.zone, n: r.n, level: r.level,
    after: best[r.act + "|" + r.zone] || "" })) });
}

// 2.121.1: the mod lines installs couldn't match, pooled (2 or more installs, last 90 days). No workflow reads it; admins
// see the Review list at /admin/unmatched. Wording and base type only. Owner, 13 Dec 2026: each line lists every base
// type it was sent on, most installs first; base stays, the most-seen one, for readers older than bases.
async function unmatchedMods(env) {
  const rows = await env.DB.prepare(`SELECT text, base, COUNT(*) AS n, MAX(updated) AS last
    FROM unmatched_mods WHERE updated > ?1 GROUP BY text, base LIMIT 20000`).bind(now() - 90 * 86400).all();
  return json({ unmatched: unmatchedByText(rows.results) });
}

// ------------------------------------------------------------------ unmatched review
// n20261130zi, d63 owner 9 Dec: a Review list only, nothing is matched. Once a day, the first hourly run
// after 05:00 UTC groups the lines 3 or more installs sent in the last 30 days and keeps the list in one meta row.
// It reads unmatched_mods and changes nothing in it. It downloads nothing. Admins read the list; it holds counts
// only, never an install id. Owner, 13 Dec 2026: each line names the base types it was sent on, with install counts.
async function unmatchedReviewJob(env) {
  const t = now(), day = new Date(t * 1000).toISOString().slice(0, 10);
  if (new Date(t * 1000).getUTCHours() < 5) return false;
  if ((await metaGet(env, "unmatched_review_day")) === day) return false;
  await metaSet(env, "unmatched_review_day", day);       // set first: two runs at the same time make one list
  const rows = await env.DB.prepare("SELECT text, cid, base, updated FROM unmatched_mods WHERE updated > ?1 LIMIT 20000")
    .bind(t - REVIEW_DAYS * 86400).all();
  await metaSet(env, "unmatched_review", JSON.stringify({ at: t, groups: groupUnmatched(rows.results, REVIEW_MIN) }));
  return true;
}

async function unmatchedReview(env, me) {
  if (!me?.admin) return fail(403, "admins only");
  let kept = {};
  try { kept = JSON.parse((await metaGet(env, "unmatched_review")) || "{}"); } catch (_e) { kept = {}; }
  const all = Array.isArray(kept.groups) ? kept.groups : [];
  const rows = await env.DB.prepare("SELECT key, at FROM unmatched_resolved LIMIT 20000").all();
  const done = new Map(rows.results.map((r) => [r.key, Number(r.at) || 0]));
  return json({ at: Number(kept.at) || 0, days: REVIEW_DAYS, min: REVIEW_MIN,
    groups: all.filter((g) => !done.has(unmatchedKey(g?.text))), week: unmatchedWeek(all, done, now()) });
}

// d66 A, owner 10 Dec: an admin marks a line resolved and it leaves the Review list; undo puts it back. Any roll of
// the line resolves it. Only the line's key and the time are kept, never who resolved it.
async function unmatchedResolve(req, env, me) {
  if (!me?.admin) return fail(403, "admins only");
  const { text, undo } = await readBody(req);
  const key = unmatchedKey(text);
  if (!key || key.length > 200) return fail(400, "no mod line");
  if (undo === true) await env.DB.prepare("DELETE FROM unmatched_resolved WHERE key = ?1").bind(key).run();
  else await env.DB.prepare("INSERT INTO unmatched_resolved (key, at) VALUES (?1, ?2) ON CONFLICT(key) DO NOTHING")
    .bind(key, now()).run();
  return json({ ok: true, text: unmatchedShown(text), resolved: undo !== true });
}
// unmatched review: end

async function modRatings(env) {
  const rows = await env.DB.prepare(`SELECT key, SUM(value = 'high') AS high, SUM(value = 'normal') AS normal,
    SUM(value = 'ignore') AS ignore FROM mod_votes GROUP BY key HAVING COUNT(*) >= 2`).all();
  return json({ ratings: rows.results.map((r) => [r.key, r.high, r.normal, r.ignore]) });
}

// ------------------------------------------------------------------ bug reports (2.48.0)
// The app's "Report a bug" posts here; the Worker opens a GitHub issue with its own token (the GITHUB_TOKEN secret -
// the app never holds one) and, with a DISCORD_WEBHOOK secret, tells Discord. No sign-in; BUGS_PER_DAY per address.
// 2.89.3: a public issue - an account name (Name#1234) or a Windows / Linux home path is masked here too
const scrubText = (t) => String(t).replace(/([\\/](?:Users|home)[\\/])[^\\/\s"']+/gi, "$1<you>")
  .replace(/[\p{L}\p{N}_]{2,40}#\d{4}\b/gu, "<account>").replace(/@(everyone|here)/gi, "@\u200b$1");
// ------------------------------------------------------------------ 2.137.0: Error reports (opt-in)
// POST /errors {cid, v, os, items: [{kind, place, etype, frames, msg, n}]} - what went wrong in the app: where in the
// code, the error's type, and (trade site errors) the site's short answer. No names, items, files or free text: every
// field must match a narrow pattern or the item is dropped. GET /errors: board admins only (signed in with the admin
// key) - never public, no other key; the developer's app keeps a copy on their own PC.
const ERR_KINDS = ["error", "crash", "freeze", "slow", "net", "caught", "debug"];
const ERR_PLACE = /^[A-Za-z0-9 _.:()\/'#,-]{1,80}$/;
const ERR_TYPE = /^[A-Za-z_][A-Za-z0-9_.]{0,60}$/;
const ERR_FRAME = /^[A-Za-z0-9_.-]{1,40}:[A-Za-z0-9_<>.-]{1,60}:\d{1,6}$/;
const ERR_MSG = /^[A-Za-z0-9 _.:,'()#/-]{0,120}$/;
async function errorBatch(req, env) {
  if (!/^application\/json/i.test(req.headers.get("content-type") || "") || req.headers.get("x-soe2") !== "1")
    return fail(400, "bad request");
  const body = await readBody(req);
  const cidRaw = String(body.cid || "");
  if (!/^[a-f0-9]{32}$/.test(cidRaw)) return fail(400, "bad cid");
  const ipk = await ipKey(req, env, "errors");
  if (!(await allowance(env, "errors_ip", ipk, Number(env.ERRORS_PER_DAY || 30)))) return fail(429, "too many today");
  if (!(await allowance(env, "errors_cid", cidRaw, 30))) return fail(429, "too many today");
  const v = /^[0-9][0-9.]{0,14}$/.test(String(body.v || "")) ? String(body.v) : "?";
  const os = /^(win|linux|mac)[0-9._-]{0,20}$/.test(String(body.os || "")) ? String(body.os) : "";
  const cid = await sha256(cidRaw), t = now();
  const stmts = [];
  let used = 0;
  for (const it of (Array.isArray(body.items) ? body.items : []).slice(0, 50)) {
    const kind = String(it?.kind || ""), place = String(it?.place || "").trim();
    const etype = String(it?.etype || ""), msg = String(it?.msg || "").trim();
    const frames = (Array.isArray(it?.frames) ? it.frames : []).slice(0, 6).map(String);
    const n = Math.min(Math.max(Math.floor(Number(it?.n) || 1), 1), 1000);
    if (!ERR_KINDS.includes(kind) || !ERR_PLACE.test(place) || (etype && !ERR_TYPE.test(etype)) ||
        !frames.every((f) => ERR_FRAME.test(f)) || !ERR_MSG.test(msg)) continue;
    const fr = frames.join(" < ");
    const sig = (await sha256(`${kind}|${place}|${etype}|${fr}|${msg}`)).slice(0, 32);
    stmts.push(env.DB.prepare(`INSERT INTO app_errors (sig, kind, place, etype, frames, msg, first_v, last_v, os, first, last, n)
      VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?7, ?8, ?9, ?9, ?10) ON CONFLICT(sig) DO UPDATE SET last_v = ?7, os = ?8,
      last = ?9, n = n + ?10`).bind(sig, kind, place, etype, fr, msg, v, os, t, n));
    stmts.push(env.DB.prepare(`INSERT INTO app_error_installs (sig, cid, last) VALUES (?1, ?2, ?3)
      ON CONFLICT(sig, cid) DO UPDATE SET last = ?3`).bind(sig, cid, t));
    used++;
  }
  if (stmts.length) await env.DB.batch(stmts);
  return json({ ok: true, used });
}

async function errorList(env, me, url) {
  if (!me?.admin) return fail(403, "not allowed");
  const since = Math.max(0, Number(url.searchParams.get("since")) || 0);
  const rows = await env.DB.prepare(`SELECT e.*, (SELECT COUNT(*) FROM app_error_installs i WHERE i.sig = e.sig) AS installs
    FROM app_errors e WHERE e.last > ?1 ORDER BY installs DESC, e.n DESC LIMIT 500`).bind(since).all();
  return json({ errors: rows.results.map((r) => ({ kind: r.kind, place: r.place, type: r.etype, frames: r.frames,
    msg: r.msg, first_v: r.first_v, last_v: r.last_v, os: r.os, first: r.first, last: r.last, n: r.n, installs: r.installs })) });
}

// 3.2.0 (owner): Suggest a Feature posts here too, with kind "idea" - the same checks and the same daily limit, an
// [Idea] issue labelled enhancement, and "💡 New idea" on Discord. A name to credit is only there if the player typed one.
async function bugReport(req, env) {
  // Owner, 13 Dec 2026: the same words as the app's bug report screen, NO_COMMANDS in soe2/feedback_page.py.
  const NO_COMMANDS = "We will never ask you to run commands. Don't run code from comments.";
  // 2.89.3: only the app sends these - a web page can't (a JSON body and the app's own header force a check first)
  if (!/^application\/json/i.test(req.headers.get("content-type") || "") || req.headers.get("x-soe2") !== "1")
    return fail(400, "bad request");
  if (!env.GITHUB_TOKEN) return fail(503, "Bug reports aren't set up on the board yet.");
  const b = await readBody(req);
  const idea = b.kind === "idea";
  const title = scrubText(String(b.title || "").trim().slice(0, 120));
  const text = scrubText(String(b.body || "").trim().slice(0, 20000));
  const version = String(b.version || "?").slice(0, 30);
  if (title.length < 4 || text.length < 10)
    return fail(400, idea ? "Say what you'd like: a title and a few words." : "Say what happened: a title and a few words.");
  const dirty = typedProblem(title) || typedProblem(typedPart(text));
  if (dirty) return fail(400, dirty);
  const day = today();
  const ip = await ipKey(req, env, "bug");
  await env.DB.prepare("DELETE FROM bug_limits WHERE day <> ?").bind(day).run();
  const seen = await env.DB.prepare("SELECT n FROM bug_limits WHERE ip = ?").bind(ip).first();
  if (seen && seen.n >= Number(env.BUGS_PER_DAY || 5))
    return fail(429, `That's a lot of ${idea ? "ideas" : "reports"} today - try tomorrow.`);
  await env.DB.prepare("INSERT INTO bug_limits (ip, n, day) VALUES (?, 1, ?) ON CONFLICT(ip) DO UPDATE SET n = n + 1").bind(ip, day).run();
  const repo = env.GITHUB_REPO || "StashOfExile/StashOfExile2";
  const r = await fetch(`https://api.github.com/repos/${repo}/issues`, {
    method: "POST",
    headers: { authorization: `Bearer ${env.GITHUB_TOKEN}`, accept: "application/vnd.github+json",
      "user-agent": "soe2-board", "content-type": "application/json" },
    body: JSON.stringify({ title: `${idea ? "[Idea]" : "[Bug]"} ${title}`,
      labels: [idea ? "enhancement" : "bug", "from the app"],
      body: `${text}\n\n---\nSent from StashOfExile2 ${version} (${idea ? "Suggest a Feature" : "Report a bug"}).\n\n${NO_COMMANDS}` }),
  });
  if (!r.ok) return fail(502, `GitHub said ${r.status}.`);
  const issue = await r.json();
  // Owner, 13 Dec 2026: bots posted fake fixes with a PowerShell download line on app issues within a minute.
  // Lock each new app issue right away, so only collaborators can comment. A failed lock still returns the issue.
  await fetch(`https://api.github.com/repos/${repo}/issues/${issue.number}/lock`, {
    method: "PUT",
    headers: { authorization: `Bearer ${env.GITHUB_TOKEN}`, accept: "application/vnd.github+json",
      "user-agent": "soe2-board", "content-type": "application/json" },
    body: "{}",
  }).catch(() => {});
  if (env.DISCORD_WEBHOOK) {
    await fetch(env.DISCORD_WEBHOOK, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ content: `${idea ? "💡 New idea" : "🐞 New bug report"} #${issue.number} (v${version}): ${title}\n${issue.html_url}`,
        allowed_mentions: { parse: [] } }) })
      .catch(() => {});
  }
  return json({ number: issue.number, url: issue.html_url }, 201);
}

// A82, owner 22 Dec 2026: the app's Report a Bug and Suggest a Feature or Improvement post into the Discord forums
// through discordpost.js, with the board's own guards. Old versions keep the /bugs route above.
const REPORT_DEPS = { readBody, typedProblem, scrubText, allowance, ipKey, json, fail, fetch: (...a) => fetch(...a) };

// ------------------------------------------------------------------ 2.78.0: atlas screenshots for strats
// ------------------------------------------------------------------ 3.3.0 poe.ninja economy, through the board
// poe.ninja's API page asks desktop apps to call it through their own server, with a User-Agent that names them,
// and to keep to its cache headers. Every app asks here; the board asks poe.ninja at most once per NINJA_TTL per
// league and type, and everyone shares that copy. Economy endpoints only - nothing else is passed on.
const NINJA_TTL = 300;                                   // seconds: poe.ninja's own cache is about 5 minutes
const NINJA_PATHS = /^\/ninja\/(poe1|poe2)\/api\/economy\/(leagues|exchange\/current\/overview|stash\/current\/item\/overview|stash\/current\/currency\/overview)$/;
const NINJA_UA = "StashOfExile2-board (contact: stashofexile@gmail.com)";

function ninjaUpstream(url) {
  const m = NINJA_PATHS.exec(url.pathname.replace(/\/+$/, ""));
  if (!m) return null;
  const q = new URLSearchParams();
  for (const k of ["league", "type"]) {                 // (only what the endpoints use: one cache entry per pair)
    const v = url.searchParams.get(k);
    if (v) q.set(k, v.slice(0, 80));
  }
  const s = q.toString();
  return "https://poe.ninja" + url.pathname.replace(/^\/ninja/, "").replace(/\/+$/, "") + (s ? "?" + s : "");
}

async function ninjaProxy(req, url, ctx) {
  // 3.4.1 owner (compliance): only the app's own requests - poe.ninja asks apps not to replicate its site, so the
  // board is never a public copy. The app sends X-SOE2; apps before 3.4.1 are known by their User-Agent.
  if (req.headers.get("X-SOE2") !== "1" && !/^StashOfExile2\//.test(req.headers.get("User-Agent") || ""))
    return fail(403, "for StashOfExile2 only");
  const up = ninjaUpstream(url);
  if (!up) return fail(404, "not found");
  const cache = caches.default;
  const key = new Request(up, { method: "GET" });
  let res = await cache.match(key);
  if (!res) {
    let got;
    try {
      got = await fetch(up, { headers: { "User-Agent": NINJA_UA, "Accept": "application/json" } });
    } catch (_e) {
      return fail(502, "poe.ninja did not answer");
    }
    if (!got.ok) return fail(got.status === 404 ? 404 : 502, "poe.ninja said " + got.status);
    const body = await got.arrayBuffer();
    const etag = got.headers.get("ETag") || ('"' + (await sha256(new TextDecoder().decode(body))).slice(0, 32) + '"');
    res = new Response(body, { headers: { "content-type": "application/json", "ETag": etag,
      "cache-control": `public, max-age=${NINJA_TTL}` } });
    try { ctx?.waitUntil?.(cache.put(key, res.clone())); } catch (_e) { /* served without caching */ }
  }
  const tag = res.headers.get("ETag");
  if (tag && req.headers.get("If-None-Match") === tag) return new Response(null, { status: 304, headers: { "ETag": tag } });
  return res;
}

// Owner, 8 Dec 2026: one switch for every install. TRADE_OFF = "1" in the board's settings makes each app stop its
// trade site requests; any other value lets them run. The word rides on answers the app already asks for.
function tradeWord(env) { return String(env?.TRADE_OFF || "") === "1" ? "off" : "on"; }
function tradeStamp(res, env) {
  try {
    const h = new Headers(res.headers);
    h.set("X-SOE2-Trade", tradeWord(env));
    return new Response(res.body, { status: res.status, headers: h });
  } catch (_e) { return res; }
}

// ------------------------------------------------------------------ routing
export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";
    const m = /^\/posts\/(\d+)(?:\/(vote|report|admin|suggest|revisions|review))?$/.exec(path);
    const rv = /^\/revisions\/(\d+)(?:\/(review))?$/.exec(path);
    try {
      // 3.3.0: poe.ninja's prices for every app, cached here - no database work on this path
      if (path.startsWith("/ninja/") && req.method === "GET") return tradeStamp(await ninjaProxy(req, url, ctx), env);
      await migrate(env);
      // n20261130h (Free plan): the day's sweep and Steam news are the hourly job's alone, so a cold start reads one
      // meta row, the schema stamp, and a warm request reads none
      if (path === "/" || path === "/health") return json({ ok: true, schema: RULES.schema });
      await countDownload(req, env, path);                                                  // 3.3.0
      if (path === "/auth/join" && req.method === "POST") return join(req, env);
      if (path === "/official") return cached("/official", CACHE_SECS, () => snapshot(env, "/official", 3600, () => official(env)));
      if (path === "/usage/ping" && req.method === "POST") return usagePing(req, env);      // UI overhaul
      if (path === "/usage/week" && req.method === "POST") return usageWeek(req, env);      // Usage Statistics
      if (path === "/usage/count" && req.method === "GET") return usageCount(env);
      if (path === "/mods/batch" && req.method === "POST") return modBatch(req, env);
      if (path === "/install/leave" && req.method === "POST") return installLeave(req, env);   // owner 2026-11-30
      if (path === "/mods/stats") { const k = `/mods/stats?league=${String(url.searchParams.get("league") || "").slice(0, 60)}`;
        return cached(k, CACHE_SECS, () => snapshot(env, k, 3600, () => modStats(url, env))); }
      if (path === "/gems") return json({ league: String(url.searchParams.get("league") || "").slice(0, 60), gems: [] });   // 3.4.1
      if (path === "/mods/ratings") return cached("/mods/ratings", CACHE_SECS, () => snapshot(env, "/mods/ratings", 3600, () => modRatings(env)));
      if (path === "/mods/unmatched") return unmatchedMods(env);
      if (path === "/maps/ratings") return cached("/maps/ratings", CACHE_SECS, () => snapshot(env, "/maps/ratings", 3600, () => mapRatings(env)));
      if (path === "/campaign/zones") return campaignZones(env);
      if (path === "/events" && req.method === "GET") return tradeStamp(await cached("/events", CACHE_SECS, () => eventList(env)), env);   // 3.3.0: no account needed
      if (path === "/patchnotes" && req.method === "GET" && !req.headers.get("Authorization"))
        return tradeStamp(await cached("/patchnotes", CACHE_SECS, () => snapshot(env, "/patchnotes", PATCH_SNAP_SECS, () => patchList(env, null))), env);
      if (path === "/reports" && req.method === "POST") return reportSend(req, env);          // 3.3.0: no account needed
      if (path === "/reports/hidden" && req.method === "GET") return reportHidden(env);
      if (path === "/bugs" && req.method === "POST") return bugReport(req, env);
      if (path === "/bugs/post" && req.method === "POST") return sendReport(req, env, REPORT_DEPS);   // A82
      if (path === "/bugs/code" && req.method === "POST") return botCode(req, env, REPORT_DEPS);      // A82: the SoE2 bot only
      if (path === "/patchnotes/bot" && req.method === "POST") return patchBotSend(req, env);   // A91: the SoE2 bot only
      if (path === "/errors" && req.method === "POST") return errorBatch(req, env);       // 2.137.0

      const me = await who(req, env);
      if (path === "/me" && req.method === "GET") {
        if (!me) return fail(401, "sign in first");
        const why = canReview(me) ? null : await reviewerCheck(env, me);
        return json({ user: { ...userOut(me), can_review: !why, why_not: why } });
      }
      if (m && m[2] === "revisions" && req.method === "GET") return revisions(env, me, Number(m[1]));
      if (path === "/lb" && req.method === "GET") return lbList(url, env, me);
      if (path === "/auth/logout" && req.method === "POST") {
        const t = /^Bearer\s+(\S+)$/i.exec(req.headers.get("authorization") || "");
        if (t) await env.DB.prepare("DELETE FROM sessions WHERE hash = ?").bind(await sha256(t[1])).run();
        return json({ ok: true });
      }
      if (path === "/posts" && req.method === "GET") return listPosts(url, env, me);
      if (m && req.method === "GET" && !m[2]) {
        const row = await getPost(env, me, Number(m[1]));
        return row && (!row.hidden || me?.admin || row.author_id === me?.id) ? json({ post: present(row, me) }) : fail(404, "not found");
      }
      if (!me) return fail(401, "Join the board first.");
      if (path === "/auth/rename" && req.method === "POST") return rename(req, env, me);
      if (path === "/me" && req.method === "DELETE") return leaveMe(env, me, url.searchParams.get("keep") !== "1");   // (3.3.x apps: no keep - the full delete they promise)
      if (path === "/auth/admin" && req.method === "POST") return becomeAdmin(req, env, me);
      if (path === "/me/inbox" && req.method === "GET") return inbox(env, me);
      if (path === "/errors" && req.method === "GET") return errorList(env, me, url);          // 2.137.0: admins
      if (path === "/downloads" && req.method === "GET") return downloadList(env, me);         // 3.3.0: admins
      if (path === "/admin/usage" && req.method === "GET") return usageAdmin(env, me);   // Usage Statistics: admins
      if (path === "/admin/unmatched" && req.method === "GET") return unmatchedReview(env, me);   // n20261130zi: admins
      if (path === "/admin/unmatched/resolve" && req.method === "POST") return unmatchedResolve(req, env, me);   // d66 A
      const ev = /^\/events\/(\d+)$/.exec(path);
      const evd = /^\/events\/(\d+)\/draft$/.exec(path);
      if (path === "/events/drafts" && req.method === "GET") return eventDrafts(env, me);
      if (path === "/reports" && req.method === "GET") return reportList(env, me);
      const rp = /^\/reports\/(\d+)$/.exec(path);
      if (rp && req.method === "POST") return reportAct(req, env, me, Number(rp[1]));
      if (path === "/events/check" && req.method === "POST") return eventCheckNow(env, me);
      if (path === "/patchnotes" && req.method === "GET") return patchList(env, me);
      if (path === "/patchnotes/hide" && req.method === "POST") return patchHideSend(req, env, me);
      if (path === "/events" && req.method === "POST") return eventSave(req, env, me);
      if (ev && req.method === "PUT") return eventSave(req, env, me, Number(ev[1]));
      if (evd && req.method === "PUT") return eventKeepDraft(req, env, me, Number(evd[1]));
      if (ev && req.method === "DELETE") return eventDelete(env, me, Number(ev[1]));
      if (path === "/admin/names/sweep" && req.method === "POST") return sweepNames(env, me);
      if (path === "/review" && req.method === "GET") return reviewQueue(env, me);
      if (me.banned) return fail(403, "This account can't post on the board.");
      if (path === "/posts" && req.method === "POST") return createPost(req, env, me);
      // 3.4.1 owner (compliance): strat pictures are no longer posted or shown
      if (path === "/images" && req.method === "POST") return fail(410, "Strat pictures can't be posted any more. Post the strat without its screenshot.");
      if (m && !m[2] && req.method === "PUT") return updatePost(req, env, me, Number(m[1]));
      if (m && !m[2] && req.method === "DELETE") return deletePost(env, me, Number(m[1]));
      if (m && m[2] === "vote" && req.method === "POST") return vote(req, env, me, Number(m[1]));
      if (m && m[2] === "report" && req.method === "POST") return report(req, env, me, Number(m[1]));
      if (m && m[2] === "admin" && req.method === "POST") return adminPost(req, env, me, Number(m[1]));
      if (m && m[2] === "suggest" && req.method === "POST") return suggest(req, env, me, Number(m[1]));
      if (m && m[2] === "review" && req.method === "POST") return review(req, env, me, "post", Number(m[1]));
      if (rv && rv[2] === "review" && req.method === "POST") return review(req, env, me, "rev", Number(rv[1]));
      if (rv && !rv[2] && req.method === "POST") return revAction(req, env, me, Number(rv[1]));
      if (path === "/auth/reviewer" && req.method === "POST") return setReviewer(req, env, me);
      if (path === "/lb" && req.method === "POST") return lbSend(req, env, me);
      if (path === "/lb/mine" && req.method === "DELETE") return lbForget(env, me);
      const lbm = /^\/lb\/(\d+)\/(report|review)$/.exec(path);
      if (lbm && lbm[2] === "report" && req.method === "POST") return lbReport(req, env, me, Number(lbm[1]));
      if (lbm && lbm[2] === "review" && req.method === "POST") return lbReview(req, env, me, Number(lbm[1]));
      const b = /^\/users\/([a-z0-9]{1,40})\/(ban|reviewer)$/.exec(path);
      if (b && b[2] === "ban" && req.method === "POST") return ban(req, env, me, b[1]);
      if (b && b[2] === "reviewer" && req.method === "POST") return adminReviewer(req, env, me, b[1]);
      return fail(404, "not found");
    } catch (e) {
      if (e instanceof SyntaxError || e.message === "too big") return fail(400, "bad request");
      return fail(500, "server error");
    }
  },
  // 3.3.0 owner: once an hour, on Cloudflare's schedule - housekeeping, and Steam news (with patch notes) when due
  async scheduled(_event, env, ctx) {
    ctx.waitUntil((async () => {
      await migrate(env);
      // d11 (owner 2026-11-30): the day's scrambled IP copies go within the hour after the day ends, even with no requests
      await housekeeping(env).catch(() => null);
      await steamCheck(env).catch(() => null);
      await gggCheck(env).catch(() => null);                // owner, 21 Dec 2026: GGG Tracker's patch posts
      await saleCheck(env).catch(() => null);
      await unmatchedReviewJob(env).catch(() => null);      // n20261130zi: the admins' Review list, once a day
    })());
  },
};
