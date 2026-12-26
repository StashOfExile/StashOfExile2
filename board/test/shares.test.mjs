// 3.4.1 owner (compliance): no pooled prices from trade-site searches. The board takes no prices, bases or gem
// prices, serves none, and drops the price tables; strat pictures are gone too.
//      node board/test/shares.test.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "../src/index.js"), "utf8");
const schema = readFileSync(join(here, "../schema.sql"), "utf8");
for (const t of ["mod_shares", "base_shares", "gem_shares", "mod_prices", "base_prices", "gem_prices"]) {
  assert.ok(!new RegExp(`INSERT INTO ${t}\\b`).test(src), `${t}: nothing is written`);
  assert.ok(!schema.includes(`CREATE TABLE IF NOT EXISTS ${t}`), `${t}: not in the schema`);
  assert.ok(src.includes(`"DROP TABLE IF EXISTS ${t}"`), `${t}: dropped`);
}
assert.ok(!/body\.(prices|bases|gems)\b/.test(src), "a batch's prices, bases and gem prices are ignored");
assert.ok(/stats: \[\]/.test(src) && !src.includes('"/gems"'), "nothing pooled is served");
assert.ok(!/INSERT INTO campaign_zones|FROM campaign_zones/.test(src), "campaign zones: not kept, not served (owner, 25 Dec 2026)");
const count = src.slice(src.indexOf("async function usageCountNow"), src.indexOf("async function usageWeek"));
assert.ok(/sharers\(env\)/.test(count) && /path === "\/mods\/stats"/.test(src), "how many share is in the usage count; older apps still ask /mods/stats");
assert.ok(src.includes('"DELETE FROM images"') && !/INSERT INTO images/.test(src), "no strat pictures are kept");
assert.ok(/json_remove\(data, '\$\.atlas_image'\)/.test(src) && src.includes("delete base.atlas_image"), "no post names one");
assert.ok(!/\/images\/\(\[0-9a-f\]/.test(src), "no picture is served");
assert.ok(/X-SOE2/.test(src.slice(src.indexOf("async function ninjaProxy"))), "the poe.ninja copy answers only the app");
console.log("shares (gone): ok");
