// Which sites each kind of link field takes. Data only: links.js reads it. soe2/core/linkallow.py holds the same
// block, and tests/test_links.py and board/test/links.test.mjs fail when the two differ. Field keys: domains, a host
// or a subdomain of one; hosts, exact hosts with a path rule matched with case ignored, or "" for any path; any, 1 for
// any host that passes the basic rules; max, the longest link the field takes. The block is plain JSON.
export const FIELDS = {
  "source": {
    "domains": ["mobalytics.gg", "maxroll.gg", "youtube.com", "youtu.be", "pathofexile.com", "pathofexile2.com",
                "poe2db.tw", "poe.ninja", "pathofbuilding.community", "twitch.tv"],
    "hosts": {"reddit.com": "^/r/(?:pathofexile2|pathof[a-z]*)(?:/|$)",
              "www.reddit.com": "^/r/(?:pathofexile2|pathof[a-z]*)(?:/|$)",
              "old.reddit.com": "^/r/(?:pathofexile2|pathof[a-z]*)(?:/|$)"},
    "any": 0,
    "max": 300
  },
  "trade": {
    "domains": [],
    "hosts": {"pathofexile.com": "^/trade2?/search/poe2/", "www.pathofexile.com": "^/trade2?/search/poe2/"},
    "any": 0,
    "max": 8000
  },
  "news": {
    "domains": ["steampowered.com", "steamcommunity.com", "pathofexile.com", "pathofexile2.com"],
    "hosts": {"steamstore-a.akamaihd.net": "^/news/"},
    "any": 0,
    "max": 500
  },
  "event": {
    "domains": [],
    "hosts": {},
    "any": 1,
    "max": 300
  }
};
// end FIELDS
