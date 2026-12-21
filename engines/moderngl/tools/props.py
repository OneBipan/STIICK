"""STIICK world helpers on top of the pinned ModernGL engine (unmodified). Copied into each story folder as
stiick_props.py by ae.py prepare.

house(m, o, w, h, c, shop=False, plain=(), no_transom=()) draws the engine's own house() but leaves out the side-wall
fixtures on the named sides: plain=("west",) drops the west (-x) side wall's two lit window panes and their transom
bars (side walls carry no sills), so an actor can stand close to that wall with nothing on it behind the face; no_transom=("east",) keeps the
lit windows but drops only their transom bars. Sides: "west" = -x, "east" = +x (the engine's side walls; the front
and back walls are untouched). Done with a mesh proxy that skips exactly those boxes, so the engine code runs as is.
"""
from engine.core import eye3
from engine.environments import house as engine_house

SIDES = {"west": -1, "east": 1}


class _Skip:
    def __init__(self, m, drop):
        self._m, self._drop = m, drop

    def box(self, c, s, k, v=0, R=eye3, *a, **kw):
        if self._drop(c, s, k):
            return
        return self._m.box(c, s, k, v, R, *a, **kw)

    def __getattr__(self, name):
        return getattr(self._m, name)


def house(m, o, w=8, h=7, c=0.5, shop=False, plain=(), no_transom=()):
    if not plain and not no_transom:
        return engine_house(m, o, w, h, c, shop)
    ox = float(o[0])
    win = {SIDES[s] for s in plain}
    bar = {SIDES[s] for s in plain} | {SIDES[s] for s in no_transom}

    def at(cx, side, f):
        return abs(cx - (ox + side * w * f)) < 1e-6

    def drop(cc, s, k):
        cx = float(cc[0])
        for side in win:
            if at(cx, side, 0.512) and k == 46:          # side window pane (glow)
                return True
        for side in bar:
            if at(cx, side, 0.535) and k == 44:          # its transom bar
                return True
        return False

    return engine_house(_Skip(m, drop), o, w, h, c, shop)
