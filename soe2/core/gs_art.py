"""Game Search: which picture a card shows, no tkinter. tests/test_gs_art.py.

Pictures are known by name, and names are shared: the Greatsword notable and the Greatsword weapon, the Ingenuity
notable and the Ingenuity belt, the Requiem gem and the Requiem unique. So the picture is picked by the row's kind
and name together: only items, uniques and gems have pictures, and only a unique takes a unique's picture. A
passive, anoint, keyword, mod, area or any other row shows none.

  picture(row, lookup, is_unique_art) -> the picture link for the row, or None
      lookup(name)        the name's picture link or None, pricecheck_page.art_url
      is_unique_art(url)  True for a unique's own art, pricecheck_page.unique_art"""

from . import gs_merge

GEMS = tuple(gs_merge.GEM_GROUPS.values())
PICTURED = ("item", "unique") + GEMS


def picture(row, lookup, is_unique_art):
    k = gs_merge.kind(row)
    if k not in PICTURED:
        return None
    url = lookup(row.get("n"))
    if url and k != "unique" and is_unique_art(url):
        return None
    return url or None
