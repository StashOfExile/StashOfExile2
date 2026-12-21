// One count for the Roadmap: the top bar and every Map branch call these functions over the same items, so their
// numbers can't differ. Loaded by index.html and tree.html.
{
const STATUSES = ["New", "Backlog", "Up Next", "In Progress", "Testing", "Built, after 1.0", "Needs You", "Recently Completed", "Shipped", "Parked", "Won't Do", "Duplicates"];
// the Map's ids for the statuses; a status not in the list gets an id from its own name
const IDS = {"New": "rm-new", "Backlog": "rm-backlog", "Up Next": "rm-upnext", "In Progress": "rm-inprogress", "Testing": "rm-testing",
  "Built, after 1.0": "rm-built", "Needs You": "rm-needsyou", "Recently Completed": "rm-recent", "Shipped": "rm-shipped", "Parked": "rm-parked",
  "Won't Do": "rm-wontdo", "Duplicates": "rm-duplicates"};
const branchId = s => IDS[s] || "rm-x-" + String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-");
const statusOf = it => String(it && it.status != null ? it.status : "");
// every status the top bar shows, in order: the known ones, then any other status an item carries, by its own name
function branches(items) {
  const by = new Map(STATUSES.map(s => [s, []]));
  for (const it of items) { const s = statusOf(it); if (!by.has(s)) by.set(s, []); by.get(s).push(it); }
  const order = [...STATUSES, ...[...by.keys()].filter(s => !STATUSES.includes(s)).sort()];
  return {order, by, total: items.length};
}
const counts = items => { const b = branches(items), o = {}; b.order.forEach(s => o[s] = b.by.get(s).length); return o; };
// bars: built = Shipped, Testing, Built after 1.0 and Recently Completed; tested = passed a checklist, or shipped.
// Won't Do and Duplicates are no work, so they count in neither part.
const BUILT = new Set(["Shipped", "Testing", "Built, after 1.0", "Recently Completed"]);
const DONE = new Set(["Shipped", "Recently Completed"]), NOWORK = new Set(["Won't Do", "Duplicates"]);
function bars(items, tested) {
  const l = items.filter(it => !NOWORK.has(statusOf(it))), n = l.length;
  const b = l.filter(it => BUILT.has(statusOf(it))).length, t = l.filter(it => DONE.has(statusOf(it)) || tested.has(it.id)).length;
  return {n, built: b, tested: t, bp: n ? Math.round(100 * b / n) : 0, tp: n ? Math.round(100 * t / n) : 0};
}
// every feature key in the code's map, with its page
function featureIndex(fm) {
  const out = new Map();
  for (const p of (fm && fm.pages) || []) {
    if (p.self) out.set(p.self, {t: p.t, page: p.key, self: true});
    for (const f of p.features || []) out.set(f.key, {t: f.t, page: p.key, self: false});
  }
  // other keys items carry for a key on the map, and the keys for work on the whole project, with no page
  for (const [a, k] of Object.entries((fm && fm.aliases) || {})) if (out.has(k) && !out.has(a)) out.set(a, Object.assign({}, out.get(k), {alias: k}));
  for (const k of (fm && fm.no_page) || []) if (!out.has(k)) out.set(k, {t: k, page: "", self: false});
  return out;
}
const canon = (fi, k) => { const v = fi.get(k); return (v && v.alias) || k; };
// A63, owner 13 Dec: the Map groups items by the app's own sidebar groups, then pages, read from feature_map.json, and
// never by hand. An item's page comes from its feature key; an item with none is placed by its old hand group, then
// by a page or feature name in its title. Work on the whole project, and anything nothing places, goes to Project.
const PROJECT = "Project";
const GROUP_PAGE = {"Map Boss & Boss Ledger": "Boss Ledger", "Overlay": "Overlay", "Ritual": "Overlay", "Price check card": "Price Checks",
  "Farming Strategies": "Farming Strategies", "Forge": "The Forge", "The Forge": "The Forge", "Patch notes": "Dashboard",
  "App look": "Settings", "Per-league data": "My Stats"};
const PROJECT_GROUPS = new Set(["Privacy & Terms", "Hardening", "Upkeep"]);
// words in a title that name a page the page names don't: checked after the page and feature names
const WORD_PAGE = [["ctrl+d", "Price Checks"], ["price check", "Price Checks"], ["strat", "Farming Strategies"], ["runeshape", "Overlay"],
  ["click-through", "Overlay"], ["helper", "Overlay"], ["boss", "Boss Ledger"], ["tablet", "Mod Lab"], ["bug report", "Settings"],
  ["tray", "Settings"], ["theme", "Settings"], ["keybind", "Settings"], ["stash tab", "Wealth"]];
function placer(fm) {
  const pages = (fm && fm.pages) || [], fi = featureIndex(fm), byKey = new Map(pages.map(p => [p.key, p])), byTitle = new Map(pages.map(p => [p.t, p]));
  const words = [];
  pages.forEach(p => { words.push([p.t.toLowerCase(), p]); (p.features || []).forEach(f => { const t = String(f.t || "").split(" › ").pop();
    if (t.length >= 6) words.push([t.toLowerCase(), p]); }); });
  words.sort((a, b) => b[0].length - a[0].length);
  const at = (p, how) => ({g: p.g, page: p.t, how}), project = how => ({g: PROJECT, page: PROJECT, how});
  return it => {
    const v = fi.get(String((it && it.feature) || ""));
    if (v) return v.page && byKey.has(v.page) ? at(byKey.get(v.page), "feature") : project("feature");
    const gp = GROUP_PAGE[it && it.group];
    if (gp && byTitle.has(gp)) return at(byTitle.get(gp), "group");
    if (PROJECT_GROUPS.has(it && it.group)) return project("group");
    const title = String((it && it.text) || "").split("\n")[0].toLowerCase();
    for (const [w, p] of words) if (title.includes(w)) return at(p, "words");
    for (const [w, t] of WORD_PAGE) if (title.includes(w) && byTitle.has(t)) return at(byTitle.get(t), "words");
    return project("none");
  };
}
// {order: the sidebar groups then Project, by: group -> [{it, page, how}] in page order, total}
function places(items, fm) {
  const where = placer(fm), pages = (fm && fm.pages) || [], order = [];
  pages.forEach(p => { if (p.g && !order.includes(p.g)) order.push(p.g); });
  order.push(PROJECT);
  const pi = new Map(pages.map((p, i) => [p.t, i])), by = new Map(order.map(g => [g, []]));
  for (const it of items) { const w = where(it); if (!by.has(w.g)) { by.set(w.g, []); order.push(w.g); } by.get(w.g).push({it, page: w.page, how: w.how}); }
  by.forEach(l => l.sort((a, b) => (pi.has(a.page) ? pi.get(a.page) : 999) - (pi.has(b.page) ? pi.get(b.page) : 999)));
  return {order, by, total: items.length};
}
const placeCounts = (items, fm) => { const p = places(items, fm), o = {}; p.order.forEach(g => o[g] = p.by.get(g).length); return o; };
// what must hold: the Map's branches equal the top bar, the Roadmap node equals All, every item sits in exactly one
// branch, every feature key an item carries is on the map, and every page has features. map: {branch: count} as drawn.
function selfTest(items, fm, map) {
  const bad = [], b = branches(items), seen = new Set(); let sum = 0;
  b.order.forEach(s => { const l = b.by.get(s); sum += l.length; l.forEach(it => { if (seen.has(it.id)) bad.push(`twice: ${it.id}`); seen.add(it.id); }); });
  if (sum !== items.length) bad.push(`branches ${sum} of ${items.length}`);
  if (fm) {
    const fi = featureIndex(fm), pl = places(items, fm), groups = new Set([...((fm.pages || []).map(p => p.g)), PROJECT]), placed = new Set();
    pl.order.forEach(g => { if (!groups.has(g)) bad.push(`group not in the app: ${g}`);
      pl.by.get(g).forEach(x => { if (placed.has(x.it.id)) bad.push(`placed twice: ${x.it.id}`); placed.add(x.it.id); }); });
    if (placed.size !== items.length) bad.push(`placed ${placed.size} of ${items.length}`);
    items.forEach(it => { if (it.feature && !fi.has(it.feature)) bad.push(`no home: ${it.id} feature ${it.feature}`); });
    (fm.pages || []).forEach(p => { if (!(p.features || []).length) bad.push(`no features: ${p.t}`); });
  }
  if (map && fm) {
    const c = placeCounts(items, fm), names = new Set([...Object.keys(c), ...Object.keys(map.branches || {})]);
    names.forEach(s => { if ((map.branches || {})[s] !== c[s]) bad.push(`${s}: Map ${(map.branches || {})[s]}, list ${c[s]}`); });
    if (map.total !== items.length) bad.push(`Roadmap node ${map.total}, All ${items.length}`);
  }
  return bad;
}
// The list's live subscription, used by the Roadmap page and by the tree opened on its own: one query per part of the
// list, each under the store's 1000 a query: Shipped, the other known statuses, and any status the list doesn't
// know. next(docs, first) runs once all three have answered, then on every change.
function subscribe(db, next, fail) {
  const col = db.collection("roadmap"), parts = new Map(), offs = [];
  const qs = {shipped: col.where("status", "==", "Shipped"), open: col.where("status", "in", STATUSES.filter(s => s !== "Shipped")),
    other: col.where("status", "not-in", STATUSES)};
  let first = true;
  for (const [k, qy] of Object.entries(qs)) offs.push(qy.limit(1000).onSnapshot(snap => {
    parts.set(k, snap.docs.map(d => Object.assign({id: d.id}, d.data())));
    if (snap.size >= 1000) console.error("Roadmap: a part of the list is at the store's 1000 a query", k);
    if (parts.size < Object.keys(qs).length) return;
    const all = new Map(); parts.forEach(l => l.forEach(d => all.set(d.id, d)));
    next([...all.values()], first); first = false;
  }, err => fail && fail(k, err)));
  return () => offs.forEach(f => f());
}
// Every field an item keeps. A save writes these and no others, so a field missing here is lost on the next save.
const FIELDS = ["text", "type", "status", "feature", "tos", "reason", "revisit", "added", "changed", "version", "beta",
  "private", "source", "hp", "hp_at", "hp_why", "edited", "history", "dup_of", "fl", "group", "origin",
  "rv", "rv_at", "rv_why", "dn", "dn_at", "dn_why", "dup_ask", "dup_ask_at"];
// A45 flags: like the High Priority star, a flag and never a status; not counted. Each keeps when it was set and an
// optional one-line note. rv: Claude reviews it and answers in its note. dn: Claude checks if it is already done.
const FLAGS = {
  rv: {mark: "🔎", on: "Flag for Claude review", off: "Remove Claude review flag", ask: "What should Claude look at?"},
  dn: {mark: "❓✓", on: "This may already be done", off: "Remove may-be-done flag", ask: "A note for Claude, or leave empty"},
};
const flagStamp = () => new Date().toISOString().slice(0, 19).replace("T", " ");
function setFlag(it, k, on, why) { it[k] = !!on; it[k + "_at"] = on ? flagStamp() : ""; it[k + "_why"] = on ? String(why || "").trim().slice(0, 200) : ""; }
function marks(it) { return Object.keys(FLAGS).filter(k => it[k]).map(k => FLAGS[k].mark).join(" "); }
// a dated line under the title, the same way an edit is kept: the wording before goes to history
function addNote(it, line) {
  line = String(line || "").trim(); if (!line) return false;
  const day = new Date().toISOString().slice(0, 10);
  it.history = [...(Array.isArray(it.history) ? it.history : []), {at: flagStamp(), text: it.text, status: it.status, type: it.type}].slice(-20);
  it.text = String(it.text || "") + "\n" + day + ": " + line; it.edited = day; return true; }
window.SOE2C = Object.freeze({STATUSES, FIELDS, FLAGS, setFlag, marks, addNote, branchId, statusOf, branches, counts, bars,
  featureIndex, canon, selfTest, subscribe, PROJECT, placer, places, placeCounts});
}
