// One rule for every text field the board receives (owner, 9 Dec 2026): a field is a URL field or a no-links field.
// The board's copy of soe2/core/fieldrule.py. Both run the cases in board/test/link_cases.json, so keep them in step.
// No imports: board/test/fieldrule.test.mjs loads this file on its own.

export const LINK_MSG = "Links aren't allowed here.";

const words = (s) => new Set(s.split(/\s+/).filter(Boolean));
// Endings that make a bare name a site: name.com, name.gg, sub.site.tw.
const SITE_TLDS = words(
  "com net org info biz xyz top site online store shop club live app dev io ai gg tv cc ws fm ly gl co ninja " +
  "community link click win vip pro tech blog news space fun icu cyou rest bond lol wiki games gold money cash sale " +
  "deals market trade edu gov stream media social chat email page website web host cloud world today life work " +
  "monster buzz tk ml ga cf gq cx su la st nu " +
  "uk de fr ru jp kr cn br au ca nl pl se fi dk ch cz hu ro gr pt tr ua kz ph th vn sg hk tw nz za mx ar cl pe ve " +
  "ie il ae sa ir pk bd ng ke eg ma lt lv ee sk si hr bg eu es");
// Endings that are also short English words: they count with a path or a port, or for a host in KNOWN_SHORT.
const WORDLIKE_TLDS = words("it be me to at no am do is in us so my as by id");
const KNOWN_SHORT = new Set(["youtu.be", "t.me", "wa.me"]);
// File endings the app and players use; they never count.
const FILE_ENDINGS = words("md py sh rs ps txt json ini log bat exe csv png jpg gif tar zip dat cfg ico");

const SCHEME = /(?<![a-z0-9+.\-])[a-z][a-z0-9+.\-]*:\/\/\S|\b(?:javascript|vbscript|mailto):\S|\bdata:[a-z]+\/[a-z]/i;
const WWW = /(?<![\w.\-])www\.[a-z0-9\-]/i;
const IP = /(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?=:\d|\/)/;
const HOST = /(?<![\w.\-])((?:[a-z0-9\-]+\.)+)([a-z]{2,24})(?![\w\-])/gi;

function hostIsSite(labels, tld, after) {
  tld = tld.toLowerCase();
  if (FILE_ENDINGS.has(tld) || !/[a-z]/i.test(labels)) return false;
  const tail = after.slice(0, 1);
  const withPath = (tail !== "" && "/?#".includes(tail)) || (tail === ":" && /\d/.test(after.slice(1, 2)));
  if (withPath) return SITE_TLDS.has(tld) || WORDLIKE_TLDS.has(tld);
  if (SITE_TLDS.has(tld)) return true;
  return KNOWN_SHORT.has((labels + tld).toLowerCase());
}

export function looksLikeLink(text) {
  text = text === null || text === undefined ? "" : String(text);
  if (!text || (!text.includes(".") && !text.includes(":"))) return false;
  if (SCHEME.test(text) || WWW.test(text) || IP.test(text)) return true;
  for (const m of text.matchAll(HOST)) {
    const end = m.index + m[0].length;
    if (hostIsSite(m[1], m[2], text.slice(end, end + 2))) return true;
  }
  return false;
}

export function linkProblem(text) {
  return looksLikeLink(text) ? LINK_MSG : null;
}
