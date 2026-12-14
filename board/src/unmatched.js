// n20261130zi, d63 owner 9 Dec: the admins' Review list of unmatched mods. A list only: nothing is matched or
// resolved here, and the trade site's stat list is never downloaded.
// The same mod line comes from different items with different rolls, a roll range or a role marker. unmatchedKey
// gives all of those one key, so the list counts installs per mod, not per roll.
// No imports: board/test/unmatched.test.mjs loads this file on its own.

export const REVIEW_MIN = 3;          // installs that sent a line before it is listed
export const REVIEW_DAYS = 30;        // only lines sent in this many days count
export const REVIEW_MAX = 500;        // lines on the list, most installs first
export const BASES_MAX = 10;          // base types kept per line, most installs first

// Owner, 13 Dec 2026: which bases a line shows up on points at the item or mod reading problem behind it.
// counts: Map of base type to the Set of installs that sent the line on it. -> [{ base, installs }], most first.
export function topBases(counts, max = BASES_MAX) {
  return [...(counts instanceof Map ? counts : new Map())]
    .filter(([b]) => b)
    .map(([base, cids]) => ({ base, installs: cids.size }))
    .sort((a, b) => b.installs - a.installs || (a.base < b.base ? -1 : a.base > b.base ? 1 : 0))
    .slice(0, max);
}

const NUMBER = /\d+(?:[.,]\d+)*/g;
// a roll range in brackets right after a number, once numbers are #: 9 with 5-10 in brackets becomes #
const RANGE = /#\s*\(\s*[+-]?#\s*[-–—]\s*[+-]?#\s*\)/g;
// the item copy's role marker at the end of a line; the wording is the same mod
const ROLE = /\s*\((?:implicit|enchant|enchanted|crafted|fractured|desecrated|rune|augmented)\)\s*$/i;
const LETTER = /\p{L}/u;

// The line as the Review list shows it: every number as #, no roll range, no role marker, single spaces.
// Empty for anything that is not a mod line: headers in braces, separators, numbers alone.
export function unmatchedShown(text) {
  if (typeof text !== "string") return "";
  let t = text.replace(/\s+/g, " ").trim();
  if (!t || /^[{｛]/.test(t)) return "";
  t = t.replace(NUMBER, "#").replace(RANGE, "#").replace(ROLE, "").replace(/\s+/g, " ").trim();
  return LETTER.test(t) ? t : "";
}

export function unmatchedKey(text) {
  return unmatchedShown(text).toLowerCase();
}

// rows: { text, cid, base, updated } from unmatched_mods. Gives the groups that min or more installs sent, each with
// counts only: { text, installs, variants, first, last, bases }. Install ids are counted here and never returned.
export function groupUnmatched(rows, min = REVIEW_MIN) {
  const groups = new Map();
  for (const r of rows || []) {
    const key = unmatchedKey(r?.text);
    if (!key) continue;
    let g = groups.get(key);
    if (!g) groups.set(key, g = { cids: new Set(), raws: new Set(), shown: new Map(), bases: new Map(), first: Infinity, last: 0 });
    g.cids.add(String(r.cid));
    const base = typeof r.base === "string" ? r.base.trim() : "";
    if (base) (g.bases.get(base) || g.bases.set(base, new Set()).get(base)).add(String(r.cid));
    g.raws.add(r.text);
    const s = unmatchedShown(r.text);
    g.shown.set(s, (g.shown.get(s) || 0) + 1);
    const t = Number(r.updated) || 0;
    if (t < g.first) g.first = t;
    if (t > g.last) g.last = t;
  }
  const out = [];
  for (const g of groups.values()) {
    if (g.cids.size < min) continue;
    const text = [...g.shown].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))[0][0];
    out.push({ text, installs: g.cids.size, variants: g.raws.size, first: g.first, last: g.last, bases: topBases(g.bases) });
  }
  out.sort((a, b) => b.installs - a.installs || b.last - a.last || (a.text < b.text ? -1 : a.text > b.text ? 1 : 0));
  return out.slice(0, REVIEW_MAX);
}

// d66 A, owner 10 Dec: resolved means an admin marked the line resolved, and it left the Review list.
// The weekly count, in the owner's words: "This week: N unmatched mods, N resolved, N to review".
// groups: the kept list. resolved: Map of line key to the time it was resolved. t: now, in seconds.
// A line resolved before this week is not counted as reported this week: older apps still send it.
export const WEEK_DAYS = 7;

export function unmatchedWeek(groups, resolved, t, days = WEEK_DAYS) {
  const since = t - days * 86400;
  const done = resolved instanceof Map ? resolved : new Map();
  let unmatched = 0, review = 0, closed = 0;
  for (const g of Array.isArray(groups) ? groups : []) {
    const at = done.get(unmatchedKey(g?.text));
    if (at === undefined) review++;
    if (Number(g?.last) >= since && (at === undefined || at >= since)) unmatched++;
  }
  for (const at of done.values()) if (Number(at) >= since) closed++;
  return { since, unmatched, resolved: closed, review,
    line: `This week: ${unmatched} unmatched mods, ${closed} resolved, ${review} to review` };
}

// rows: { text, base, n, last } from unmatched_mods grouped by text and base (n installs each). -> the board's public
// list: lines 2 or more installs sent, most first, at most max, each { text, n, base, bases, last }. Counts only.
export const PUBLIC_MIN = 2, PUBLIC_MAX = 1000;

export function unmatchedByText(rows, min = PUBLIC_MIN, max = PUBLIC_MAX) {
  const by = new Map();
  for (const r of rows || []) {
    if (typeof r?.text !== "string" || !r.text) continue;
    let g = by.get(r.text);
    if (!g) by.set(r.text, g = { text: r.text, n: 0, last: 0, bases: [] });
    const n = Number(r.n) || 0;
    g.n += n;
    g.last = Math.max(g.last, Number(r.last) || 0);
    const base = typeof r.base === "string" ? r.base.trim() : "";
    if (base) g.bases.push({ base, installs: n });
  }
  const out = [];
  for (const g of by.values()) {
    if (g.n < min) continue;
    g.bases.sort((a, b) => b.installs - a.installs || (a.base < b.base ? -1 : a.base > b.base ? 1 : 0));
    g.bases = g.bases.slice(0, BASES_MAX);
    out.push({ text: g.text, n: g.n, base: g.bases[0]?.base || "", bases: g.bases, last: g.last });
  }
  out.sort((a, b) => b.n - a.n || b.last - a.last || (a.text < b.text ? -1 : a.text > b.text ? 1 : 0));
  return out.slice(0, max);
}
