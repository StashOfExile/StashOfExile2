// Usage Statistics, owner 14 Dec 2026: opt-in, its own switch in the app. Once a week an app sends that week's counts
// of pages opened and tools used, and its version. No ID of any kind: the board adds the counts to the week's totals
// and keeps nothing else from the report. Floods: only names the app knows, from usage_names.json made from the app's
// code, each count capped, one report per internet address per week. The address is kept only as a keyed hash, for
// 8 days, for that limit.
export const CAP = 500;               // one name's uses in a week; the app caps the same
export const MAX_ROWS = 100;          // names in one report
export const WEEKS_BACK = 2;          // a report for a week older than this is refused
export const IP_DAYS = 8;             // days a hashed address is kept
export const ADMIN_WEEKS = 12;        // weeks the admin page shows
const KINDS = ["pages", "tools"];

// seconds since 1970 -> its ISO week, like "2026-W51"
export function isoWeek(t) {
  const d = new Date(Math.floor(Number(t) / 86400) * 86400000);
  const day = (d.getUTCDay() + 6) % 7;                    // Monday 0
  d.setUTCDate(d.getUTCDate() - day + 3);                 // that week's Thursday decides the year
  const year = d.getUTCFullYear();
  const jan4 = new Date(Date.UTC(year, 0, 4));
  const week = 1 + Math.round(((d - jan4) / 86400000 - 3 + ((jan4.getUTCDay() + 6) % 7)) / 7);
  return `${year}-W${String(week).padStart(2, "0")}`;
}

// the weeks a report may be for, now's first
export function weeksOpen(t) {
  const out = [];
  for (let i = 0; i <= WEEKS_BACK; i++) out.push(isoWeek(t - i * 7 * 86400));
  return out;
}

// body: { week, v, pages: {name: n}, tools: {name: n} }; known: { pages: [...], tools: [...] }
// -> { week, v, rows: [{ kind, name, n }] } or null when nothing in it can be counted
export function cleanReport(body, known, t) {
  if (!body || typeof body !== "object") return null;
  const week = String(body.week ?? "");
  if (!weeksOpen(t).includes(week)) return null;
  const v = String(body.v ?? "");
  if (!/^[0-9][0-9A-Za-z.+-]{0,19}$/.test(v)) return null;
  const rows = [];
  for (const kind of KINDS) {
    const got = body[kind];
    if (!got || typeof got !== "object" || Array.isArray(got)) continue;
    const ok = new Set(Array.isArray(known?.[kind]) ? known[kind] : []);
    for (const [name, raw] of Object.entries(got)) {
      const n = Number(raw);
      if (!ok.has(name) || !Number.isInteger(n) || n < 1) continue;
      rows.push({ kind, name, n: Math.min(CAP, n) });
      if (rows.length >= MAX_ROWS) break;
    }
  }
  return rows.length ? { week, v, rows } : null;
}

// ipHash: the caller's address, keyed and hashed with the week. -> { ok, counted } or { ok: false, error }
export async function addReport(env, body, ipHash, t, known) {
  const r = cleanReport(body, known, t);
  if (!r) return { ok: false, error: "bad report" };
  const seen = await env.DB.prepare("INSERT OR IGNORE INTO usage_week_ips (key, at) VALUES (?1, ?2)").bind(ipHash, t).run();
  if (!(seen?.meta?.changes > 0)) return { ok: true, counted: false };
  const add = `INSERT INTO usage_totals (week, kind, name, total, installs) VALUES (?1, ?2, ?3, ?4, 1)
    ON CONFLICT(week, kind, name) DO UPDATE SET total = total + excluded.total, installs = installs + 1`;
  const stmts = r.rows.map((x) => env.DB.prepare(add).bind(r.week, x.kind, x.name, x.n));
  stmts.push(env.DB.prepare(add).bind(r.week, "reports", "reports", 1));
  await env.DB.batch(stmts);
  return { ok: true, counted: true };
}

// -> { weeks: [{ week, reports, pages: [{ name, total, installs }], tools: [...] }] }, newest week first, each list
// least used first: what to prune or improve is at the top
export async function totals(env, t) {
  const since = isoWeek(t - (ADMIN_WEEKS - 1) * 7 * 86400);
  const rows = await env.DB.prepare(`SELECT week, kind, name, total, installs FROM usage_totals WHERE week >= ?1
    ORDER BY week DESC, total ASC, name ASC LIMIT 5000`).bind(since).all();
  const by = new Map();
  for (const r of rows.results || []) {
    let w = by.get(r.week);
    if (!w) by.set(r.week, w = { week: r.week, reports: 0, pages: [], tools: [] });
    if (r.kind === "reports") w.reports = Number(r.total) || 0;
    else if (KINDS.includes(r.kind)) w[r.kind].push({ name: r.name, total: Number(r.total) || 0, installs: Number(r.installs) || 0 });
  }
  return { weeks: [...by.values()] };
}

export function sweep(env, t) {
  return env.DB.prepare("DELETE FROM usage_week_ips WHERE at < ?").bind(t - IP_DAYS * 86400);
}
