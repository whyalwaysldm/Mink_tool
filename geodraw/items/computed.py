"""
ComputedPointItem — điểm tính bằng công thức từ một nhóm điểm (trực tâm,
trọng tâm, tâm nội tiếp…). Tự cập nhật khi các điểm đó di chuyển; không kéo
trực tiếp được.
"""
import math
from PyQt6.QtWidgets import QGraphicsItem
from PyQt6.QtCore import QPointF
from .point import PointItem


class ComputedPointItem(PointItem):
    is_constrained = True

    def __init__(self, anchors: list, fn, color=None):
        self._updating = False
        self._anchors = list(anchors)
        self._fn = fn
        super().__init__(QPointF(0, 0), color)
        for p in self._anchors:
            p.add_dependent(self)
        self.update_position()

    def update_position(self):
        pos = self._fn(*[p.scenePos() for p in self._anchors])
        if pos is None:
            return
        self._updating = True
        self.setPos(pos)
        self._updating = False

    def itemChange(self, change, value):
        if (change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
                and not self._updating):
            return self.pos()
        if change == QGraphicsItem.GraphicsItemChange.ItemSceneHasChanged \
                and self.scene() is not None:
            for p in self._anchors:
                p.add_dependent(self)     # khôi phục sau undo xóa
        return super().itemChange(change, value)

    def remove_from_scene(self):
        for p in self._anchors:
            p.remove_dependent(self)


# ── Công thức ────────────────────────────────────────────────────────────────

def orthocenter(a: QPointF, b: QPointF, c: QPointF):
    d = 2 * (a.x() * (b.y() - c.y()) + b.x() * (c.y() - a.y()) + c.x() * (a.y() - b.y()))
    if abs(d) < 1e-9:
        return None
    # H = A + B + C − 2·O  (O tâm ngoại tiếp)
    ax2, bx2, cx2 = a.x() ** 2 + a.y() ** 2, b.x() ** 2 + b.y() ** 2, c.x() ** 2 + c.y() ** 2
    ox = (ax2 * (b.y() - c.y()) + bx2 * (c.y() - a.y()) + cx2 * (a.y() - b.y())) / d
    oy = (ax2 * (c.x() - b.x()) + bx2 * (a.x() - c.x()) + cx2 * (b.x() - a.x())) / d
    return QPointF(a.x() + b.x() + c.x() - 2 * ox, a.y() + b.y() + c.y() - 2 * oy)


def centroid(a: QPointF, b: QPointF, c: QPointF):
    return QPointF((a.x() + b.x() + c.x()) / 3, (a.y() + b.y() + c.y()) / 3)


def incenter(a: QPointF, b: QPointF, c: QPointF):
    la = math.hypot(b.x() - c.x(), b.y() - c.y())
    lb = math.hypot(a.x() - c.x(), a.y() - c.y())
    lc = math.hypot(a.x() - b.x(), a.y() - b.y())
    s = la + lb + lc
    if s < 1e-9:
        return None
    return QPointF((la * a.x() + lb * b.x() + lc * c.x()) / s,
                   (la * a.y() + lb * b.y() + lc * c.y()) / s)


def tangents_meet(o: QPointF, b: QPointF, c: QPointF):
    """Giao 2 tiếp tuyến tại B, C của đường tròn tâm O (qua B, C)."""
    mx, my = (b.x() + c.x()) / 2, (b.y() + c.y()) / 2
    d2 = (mx - o.x()) ** 2 + (my - o.y()) ** 2
    if d2 < 1e-6:
        return None                    # BC là đường kính: 2 tiếp tuyến song song
    r2 = (b.x() - o.x()) ** 2 + (b.y() - o.y()) ** 2
    k = r2 / d2
    return QPointF(o.x() + (mx - o.x()) * k, o.y() + (my - o.y()) * k)
