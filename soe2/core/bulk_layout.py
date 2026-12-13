"""Bulk Pricing: where the picked item's side goes for a page size. No tkinter here."""

SHORT_PX = 700      # a page body shorter than this has no room for the item under the list
SIDE_MIN = 780      # the narrowest page with room for the list and the item side by side


def layout_for(width, height, wide_px):
    """"side": the picked item beside the list; "stack": under it. A wide page always has it beside the list. A
    short page that is wide enough has it beside the list too: under the list it would get no room at all.
    height of 1 or less: not laid out yet, so only the width counts."""
    if width >= wide_px:
        return "side"
    if 1 < height < SHORT_PX and width >= SIDE_MIN:
        return "side"
    return "stack"
