"""Which sites each kind of link field takes. Data only: soe2/core/links.py reads it. board/src/linkallow.js holds the
same block, and tests/test_links.py and board/test/links.test.mjs fail when the two differ.

Per field:
  domains  a host passes when it is one of these or a subdomain of one
  hosts    a host passes only when it is exactly one of these; the value is a path rule, matched with case ignored,
           or "" for any path
  any      1: any host that passes the basic rules in links.py
  max      the longest link the field takes

The block between FIELDS and "end FIELDS" is plain JSON so both tests can read it. The two banned guide sites in
tools/check_rmt.py are never listed."""
import json

FIELDS = json.loads("""
{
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
}
""")
# end FIELDS
