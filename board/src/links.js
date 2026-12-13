// One link checker for the board, the same rules as soe2/core/links.py: https only, no user name, IP address, port or
// non-ASCII host, the field's length cap, and the field's allow list in linkallow.js. tests/test_links.py checks that
// the reasons and the cap below match the app's.
//
// The link safety scan asks Cloudflare's malware-blocking DNS about the site name only, never the full link. It runs
// only when the Worker's LINK_SCAN variable is "1"; until then the board takes links with the basic check alone.
import { FIELDS } from "./linkallow.js";

export const OK = "ok";
export const R_BAD = "Not a link";
export const R_HTTPS = "Use https://";
export const R_USER = "No user name in a link";
export const R_IP = "No IP address";
export const R_PORT = "No port number";
export const R_HOST = "Plain letters only in the site name";
export const R_LONG = "Link too long";
export const R_SITE = "Site not allowed here";
export const MAX_LEN = 8000;

const LABEL = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
const LINKLIKE = /\b[a-z][a-z0-9+.-]*:\/\/\S*|\b(?:javascript|data|vbscript|file):\S+|\bwww\.\S+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}\/\S*/gi;
const PATHS = new Map();

function split(url) {
  const rest = url.slice(8);
  const cut = rest.search(/[/?#]/);
  const net = cut < 0 ? rest : rest.slice(0, cut);
  const tail = cut < 0 ? "" : rest.slice(cut);
  return { net, path: tail.split(/[?#]/)[0] };
}

export function hostOf(url) {
  if (typeof url !== "string" || !/^https:\/\//i.test(url)) return "";
  const net = split(url).net.toLowerCase();
  return net.endsWith(".") ? net.slice(0, -1) : net;
}

function siteOk(host, path, rule) {
  if (rule.any) return true;
  if ((rule.domains ?? []).some((d) => host === d || host.endsWith("." + d))) return true;
  const hosts = rule.hosts ?? {};
  if (!Object.prototype.hasOwnProperty.call(hosts, host)) return false;
  const pat = hosts[host];
  if (!pat) return true;
  if (!PATHS.has(pat)) PATHS.set(pat, new RegExp(pat, "i"));
  return PATHS.get(pat).test(path || "/");
}

export function linkCheck(url, field) {
  if (typeof url !== "string" || !url) return R_BAD;
  if (!/^https:\/\//i.test(url)) return R_HTTPS;
  if (/[\s\\\x00-\x1f]/.test(url)) return R_BAD;
  const rule = Object.prototype.hasOwnProperty.call(FIELDS, field) ? FIELDS[field] : null;
  if (!rule) return R_SITE;
  if (url.length > Math.min(MAX_LEN, Number(rule.max) || MAX_LEN)) return R_LONG;
  const { net, path } = split(url);
  if (net.includes("@")) return R_USER;
  if (net.startsWith("[")) return R_IP;
  if (net.includes(":")) return R_PORT;
  let host = net.toLowerCase();
  if (host.endsWith(".")) host = host.slice(0, -1);
  if (!host) return R_BAD;
  if (!/^[\x21-\x7e]+$/.test(host) || host.includes("%")) return R_HOST;
  const last = host.split(".").pop();
  if (/^[0-9]+$/.test(last) || last.startsWith("0x")) return R_IP;
  const labels = host.split(".");
  if (labels.length < 2 || !labels.every((x) => LABEL.test(x)) || labels.some((x) => x.startsWith("xn--"))) return R_HOST;
  if (!/^[\x21-\x7e]+$/.test(url)) return R_BAD;
  return siteOk(host, path, rule) ? OK : R_SITE;
}

export const linkOk = (url, field) => linkCheck(url, field) === OK;

// A sentence's closing marks after a link are not part of it. A loop, not a regex: it stays linear on any input.
export function trimTail(s) {
  let end = s.length;
  while (end > 0 && ".,;)".includes(s[end - 1])) end--;
  return s.slice(0, end);
}

export function linkTextOk(text, field) {
  for (const m of String(text ?? "").matchAll(LINKLIKE))
    if (!linkOk(trimTail(m[0]), field)) return false;
  return true;
}

// ---- the link safety scan
export const SCAN_URL = "https://security.cloudflare-dns.com/dns-query";
export const SAFE = "safe", BLOCKED = "blocked", UNKNOWN = "unknown";
const SCAN_DAY_MS = 86400 * 1000;
const scanKept = new Map();

// Cloudflare answers 0.0.0.0 for a site it blocks as malware; a filtered or blocked marker in the answer's comments
// counts the same.
export function scanAnswer(data) {
  if (!data || typeof data !== "object" || data.Status !== 0) return UNKNOWN;
  const notes = Array.isArray(data.Comment) ? data.Comment.join(" ") : String(data.Comment ?? "");
  if (/EDE\((?:15|16|17)\)/.test(notes)) return BLOCKED;
  const ans = Array.isArray(data.Answer) ? data.Answer : [];
  if (ans.some((a) => (a?.type === 1 && a.data === "0.0.0.0") || (a?.type === 28 && a.data === "::"))) return BLOCKED;
  return ans.some((a) => a?.type === 1) ? SAFE : UNKNOWN;
}

export async function scanHost(host, fetchFn = fetch, nowMs = Date.now()) {
  const kept = scanKept.get(host);
  if (kept && nowMs - kept.at < SCAN_DAY_MS) return kept.v;
  let v = UNKNOWN;
  try {
    const res = await fetchFn(`${SCAN_URL}?name=${encodeURIComponent(host)}&type=A`,
      { headers: { accept: "application/dns-json" } });
    if (res.ok) v = scanAnswer(await res.json());
  } catch (_e) { v = UNKNOWN; }                       // no answer: the link is refused, the next post asks again
  if (v !== UNKNOWN) scanKept.set(host, { v, at: nowMs });
  return v;
}

// null when every link may stay, else a short reason. Off unless LINK_SCAN is "1".
export async function scanProblem(env, urls, fetchFn = fetch) {
  if (String(env?.LINK_SCAN ?? "") !== "1") return null;
  const hosts = [...new Set((urls ?? []).map(hostOf).filter(Boolean))];
  for (const h of hosts) {
    const v = await scanHost(h, fetchFn);
    if (v === BLOCKED) return "That site is blocked as unsafe";
    if (v !== SAFE) return "Couldn't check that link. Try again later";
  }
  return null;
}

export function scanForget() { scanKept.clear(); }
