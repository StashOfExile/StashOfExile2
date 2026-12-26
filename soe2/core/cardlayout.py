"""Card C's layout: where each part of the price check card sits, worked out from the card's width alone.

No tkinter here, so the math is tested on its own. The card is a tree of nodes; layout(root, x0, x1, measure)
gives every shown node and cell a rectangle (x0, y0, x1, y1). The drawing reads those rectangles and moves its
canvas items there; nothing is made or destroyed by a layout.

Nodes:
- Box: a column of nodes, with padding.
- Row: cells side by side: left cells from the left, right cells from the right, one fill cell between them.
- Table: rows of cells in aligned columns; one column takes the room left over. A Box, Row or Rule in a Table
  spans every column.
- Rule: a line or a fixed gap of a given height.

measure(key, avail) -> (width, height) of a cell's content: its natural size when avail is None, or its size
wrapped to avail pixels."""


class Node:
    def __init__(self, key, mt=0, mb=0, hidden=False):
        self.key, self.mt, self.mb, self.hidden = key, mt, mb, hidden


class Cell:
    """One measured thing in a row. side: left, right or fill. align inside its room: w, e or center.
    wrap: its text wraps to the room it gets, at most maxw. width: a fixed width. box: a Box drawn in the cell.
    pad: (left, top, right, bottom)."""

    def __init__(self, key, side="left", align="w", wrap=False, maxw=None, width=None, box=None,
                 pad=(0, 0, 0, 0), hidden=False, optional=False, roomy=0):
        self.key, self.side, self.align, self.wrap, self.maxw = key, side, align, wrap, maxw
        self.width, self.box, self.pad, self.hidden = width, box, tuple(pad), hidden
        self.roomy = roomy               # a fill cell: optional cells leave the row before it gets narrower than this
        self.optional = optional         # left out of a row too narrow for the fill cells' longest word


class Box(Node):
    def __init__(self, key, children=(), pad=(0, 0, 0, 0), mt=0, mb=0, hidden=False):
        super().__init__(key, mt, mb, hidden)
        self.children, self.pad = list(children), tuple(pad)


class Row(Node):
    """center: the left cells sit as a group in the middle of the row."""

    def __init__(self, key, cells=(), padl=0, padr=0, mt=0, mb=0, minh=0, hidden=False, center=False, mid=False):
        super().__init__(key, mt, mb, hidden)
        self.mid = mid                   # its cells sit on one middle line, a text beside a taller box
        self.cells, self.padl, self.padr, self.minh, self.center = list(cells), padl, padr, minh, center


class Rule(Node):
    def __init__(self, key, h=1, padl=0, padr=0, mt=0, mb=0, hidden=False):
        super().__init__(key, mt, mb, hidden)
        self.h, self.padl, self.padr = h, padl, padr


class Grid(Node):
    """Rows in up to cols columns of one width, read down each column first; fewer columns on a narrow card."""

    def __init__(self, key, cells=(), cols=3, padl=0, padr=0, mt=0, mb=0, gap=2, hidden=False):
        super().__init__(key, mt, mb, hidden)
        self.cells, self.cols, self.padl, self.padr, self.gap = list(cells), cols, padl, padr, gap


class Table(Node):
    """rows: lists of Cells, one per column, None for an empty one; or a Box, Row or Rule across the table.
    expand: the column that takes the room left over. A row of cells is named by its first cell's key + ":row"."""

    def __init__(self, key, rows=(), expand=0, mt=0, mb=0, hidden=False):
        super().__init__(key, mt, mb, hidden)
        self.rows, self.expand = list(rows), expand


def _shown(cells):
    return [c for c in cells if c is not None and not c.hidden]


def natural_width(node, measure):
    """How wide a node wants to be when nothing wraps."""
    if node is None or getattr(node, "hidden", False):
        return 0
    if isinstance(node, Cell):
        l_, _t, r_, _b = node.pad
        if node.width is not None:
            w = node.width
        elif node.box is not None:
            w = natural_width(node.box, measure)
        else:
            w = measure(node.key, None)[0]
            if node.maxw:
                w = min(w, node.maxw)
        return w + l_ + r_
    if isinstance(node, Row):
        return node.padl + node.padr + sum(natural_width(c, measure) for c in _shown(node.cells))
    if isinstance(node, Box):
        l_, _t, r_, _b = node.pad
        return l_ + r_ + max([natural_width(c, measure) for c in node.children] or [0])
    if isinstance(node, Rule):
        return node.padl + node.padr
    if isinstance(node, Table):
        return sum(_col_widths(node, measure))
    return 0


def _cell_size(c, avail, measure, out, x, y):
    """(w, h) of a cell given avail px of room; a box cell is laid out at (x, y) as it goes."""
    l_, t_, r_, b_ = c.pad
    room = max(0, avail - l_ - r_)
    if c.box is not None:
        w = room if c.side == "fill" else min(room, natural_width(c.box, measure))
        h = _lay(c.box, x + l_, x + l_ + w, y + t_, measure, out) - (y + t_)
        return w, h
    if c.width is not None:
        return c.width, measure(c.key, None)[1]
    if c.wrap:
        cap = min(room, c.maxw) if c.maxw else room
        w, h = measure(c.key, max(1, cap))
        return min(w, cap), h
    return measure(c.key, None)


def _place(c, x0, x1, y, w, h, out):
    l_, t_, r_, _b = c.pad
    if c.side == "fill" or c.box is not None:
        out[c.key] = (x0 + l_, y + t_, x1 - r_, y + t_ + h)
        return
    if c.align == "e":
        ax = x1 - r_ - w
    elif c.align == "center":
        ax = x0 + l_ + (x1 - r_ - x0 - l_ - w) // 2
    else:
        ax = x0 + l_
    out[c.key] = (ax, y + t_, ax + w, y + t_ + h)


def min_width(node, measure):
    """The least width a node can take: a wrapped text its longest word, a fixed cell its width."""
    if node is None or getattr(node, "hidden", False):
        return 0
    if isinstance(node, Cell):
        l_, _t, r_, _b = node.pad
        if node.box is not None:
            inner = min_width(node.box, measure)
        elif node.width is not None:
            inner = node.width
        elif node.wrap:
            inner = measure(node.key, 1)[0]
        else:
            inner = measure(node.key, None)[0]
        return l_ + r_ + inner
    if isinstance(node, Row):
        return node.padl + node.padr + sum(min_width(c, measure) for c in _shown(node.cells))
    if isinstance(node, Box):
        l_, _t, r_, _b = node.pad
        return l_ + r_ + max([min_width(c, measure) for c in node.children] or [0])
    return natural_width(node, measure)


def _row(node, x0, x1, y, measure, out):
    a, b = x0 + node.padl, x1 - node.padr
    cells = _shown(node.cells)
    fixed = sum(natural_width(c, measure) for c in cells if c.side != "fill")
    need = sum(max(min_width(c, measure), c.roomy) for c in cells if c.side == "fill")
    for c in [c for c in cells if c.optional]:       # r215 owner: text never runs under the range on a narrow card
        if b - a - fixed >= need:
            break
        cells = [x for x in cells if x is not c]
        fixed -= natural_width(c, measure)
    left = [c for c in cells if c.side == "left"]
    right = [c for c in cells if c.side == "right"]
    fill = [c for c in cells if c.side == "fill"]
    spans, hmax = [], 0
    if node.center:
        a += max(0, (b - a - sum(natural_width(c, measure) for c in left)) // 2)
    for c in left:
        w = natural_width(c, measure)
        spans.append((c, a, a + w))
        a += w
    for c in right:
        w = natural_width(c, measure)
        spans.append((c, b - w, b))
        b -= w
    for c in fill:
        spans.append((c, a, max(a, b)))
    top = y + node.mt
    sizes = {}
    for c, s0, s1 in spans:
        if c.box is not None:
            continue
        w, h = _cell_size(c, s1 - s0, measure, out, s0, top)
        sizes[id(c)] = (w, h)
        hmax = max(hmax, h + c.pad[1] + c.pad[3])
    for c, s0, s1 in spans:
        if c.box is not None:
            w, h = _cell_size(c, s1 - s0, measure, out, s0, top)
            sizes[id(c)] = (w, h)
            hmax = max(hmax, h + c.pad[1] + c.pad[3])
    for c, s0, s1 in spans:
        w, h = sizes[id(c)]
        _place(c, s0, s1, top + ((hmax - h - c.pad[1] - c.pad[3]) // 2 if node.mid else 0), w, h, out)
    h = max(hmax, node.minh)
    out[node.key] = (x0, top, x1, top + h)
    return top + h + node.mb


def _table_rows(node):
    return [r for r in node.rows if isinstance(r, list) and _shown(r)]


def _col_widths(node, measure):
    rows = _table_rows(node)
    n = max([len(r) for r in rows] or [0])
    cols = [0] * n
    for r in rows:
        for i, c in enumerate(r):
            if c is not None and not c.hidden:
                cols[i] = max(cols[i], natural_width(c, measure))
    return cols


def _table(node, x0, x1, y, measure, out):
    cols = _col_widths(node, measure)
    if cols and 0 <= node.expand < len(cols):
        cols[node.expand] = max(cols[node.expand], (x1 - x0) - sum(w for i, w in enumerate(cols) if i != node.expand))
    edges, x = [], x0
    for w in cols:
        edges.append((x, x + w))
        x += w
    top = y + node.mt
    yy = top
    for r in node.rows:
        if not isinstance(r, list):
            if not r.hidden:
                yy = _lay(r, x0, x1, yy, measure, out)
            continue
        cells = [(i, c) for i, c in enumerate(r) if c is not None and not c.hidden]
        if not cells:
            continue
        hmax, sizes = 0, {}
        for i, c in cells:
            w, h = _cell_size(c, edges[i][1] - edges[i][0], measure, out, edges[i][0], yy)
            sizes[i] = (w, h)
            hmax = max(hmax, h + c.pad[1] + c.pad[3])
        for i, c in cells:
            w, h = sizes[i]
            _place(c, edges[i][0], edges[i][1], yy, w, h, out)
        out[cells[0][1].key + ":row"] = (x0, yy, x1, yy + hmax)
        yy += hmax
    out[node.key] = (x0, top, x1, yy)
    return yy + node.mb


def _grid(node, x0, x1, y, measure, out):
    a, b = x0 + node.padl, x1 - node.padr
    top = yy = y + node.mt
    if node.cells:
        widest = max(natural_width(c, measure) for c in node.cells)
        n = max(1, min(node.cols, (b - a) // max(1, widest)))
        rows = -(-len(node.cells) // n)
        for r in range(rows):
            low = yy
            for i, c in enumerate(node.cells[r::rows]):
                low = max(low, _lay(c, a + i * (b - a) // n, a + (i + 1) * (b - a) // n, yy, measure, out))
            yy = low + node.gap
    out[node.key] = (x0, top, x1, yy)
    return yy + node.mb


def _lay(node, x0, x1, y, measure, out):
    """Lays node out between x0 and x1 from y down; -> the y under it."""
    if node.hidden:
        return y
    if isinstance(node, Row):
        return _row(node, x0, x1, y, measure, out)
    if isinstance(node, Grid):
        return _grid(node, x0, x1, y, measure, out)
    if isinstance(node, Table):
        return _table(node, x0, x1, y, measure, out)
    if isinstance(node, Rule):
        top = y + node.mt
        out[node.key] = (x0 + node.padl, top, x1 - node.padr, top + node.h)
        return top + node.h + node.mb
    l_, t_, r_, b_ = node.pad
    top = y + node.mt
    yy = top + t_
    for ch in node.children:
        yy = _lay(ch, x0 + l_, x1 - r_, yy, measure, out)
    out[node.key] = (x0, top, x1, yy + b_)
    return yy + b_ + node.mb


def layout(root, x0, x1, measure):
    """{key: (x0, y0, x1, y1)} for every shown node and cell, and the height it all takes."""
    out = {}
    end = _lay(root, x0, x1, 0, measure, out)
    return out, end
