"""
Độ dài cạnh tam giác theo tỉ lệ (chuột phải → "Độ dài cạnh (tỉ lệ)…").

Hộp thoại có 3 ô tỉ lệ cho 3 cạnh (vd 5 : 4 : 3) và 1 ô đơn vị độ dài
(mặc định 1 cm): độ dài cạnh = tỉ lệ × đơn vị. Áp dụng cho
• tam giác thường: 3 tỉ lệ tùy ý (thỏa bất đẳng thức tam giác);
• tam giác cân (đỉnh cân là đỉnh 1): 2 cạnh bên luôn bằng nhau;
• tam giác vuông (góc vuông ở đỉnh 1): cạnh huyền tự tính theo Pythago.
Đỉnh 1 đứng yên, hướng cạnh 1→2 và phía của tam giác giữ nguyên.
"""
import math
from PyQt6.QtCore import QPointF
from PyQt6.QtWidgets import (QDialog, QFormLayout, QDoubleSpinBox, QLabel,
                             QDialogButtonBox, QVBoxLayout, QMessageBox)

PX_PER_CM = 96 / 2.54          # trang A4 vẽ ở 96 dpi
_last_unit_cm = 1.0            # nhớ đơn vị vừa dùng trong phiên chạy


def triangle_for_sides(hits: list):
    """(hình, loại) cho tam giác thường / cân / vuông tại vị trí click, hoặc None."""
    from items.shape import shape_of, ShapeItem
    from items.polygon import PolygonItem
    for it in hits:
        shp = shape_of(it)
        if shp is None:
            for d in getattr(it, "_dependents", ()):
                if isinstance(d, ShapeItem) and it in d.points:
                    shp = d
                    break
        if shp is not None and len(shp.points) == 3 and shp.scene() is not None:
            if shp.kind in ("isosceles_triangle", "right_triangle"):
                return shp, shp.kind
            if shp.kind in ("triangle", "polygon", "triangle_altitudes"):
                return shp, "triangle"
        if isinstance(it, PolygonItem) and len(it.points) == 3:
            return it, "triangle"
    return None


def _len(v: QPointF) -> float:
    return math.hypot(v.x(), v.y())


def _unit(v: QPointF) -> QPointF:
    L = _len(v)
    return QPointF(v.x() / L, v.y() / L) if L > 1e-9 else QPointF(1, 0)


def _rotate(v: QPointF, rad: float) -> QPointF:
    c, s = math.cos(rad), math.sin(rad)
    return QPointF(v.x() * c - v.y() * s, v.x() * s + v.y() * c)


def triangle_targets(P: list, ab: float, bc: float, ca: float):
    """Vị trí mới A, B, C (px) với |AB|, |BC|, |CA| cho trước; None nếu không có."""
    if ab + bc <= ca or bc + ca <= ab or ca + ab <= bc:
        return None
    A, u = P[0], _unit(P[1] - P[0])
    side = 1.0 if (u.x() * (P[2] - A).y() - u.y() * (P[2] - A).x()) >= 0 else -1.0
    cos_a = (ab * ab + ca * ca - bc * bc) / (2 * ab * ca)
    ang = math.acos(max(-1.0, min(1.0, cos_a)))
    return [A, A + u * ab, A + _rotate(u, side * ang) * ca]


class _SidesDialog(QDialog):
    def __init__(self, parent, kind: str, names: list, ratios: tuple, unit: float):
        super().__init__(parent)
        A, B, C = names
        self._kind = kind
        self.setWindowTitle({"triangle": "Độ dài cạnh — tam giác",
                             "isosceles_triangle": "Độ dài cạnh — tam giác cân",
                             "right_triangle": "Độ dài cạnh — tam giác vuông"}[kind])
        form = QFormLayout()

        def spin(val, lo=0.01):
            s = QDoubleSpinBox()
            s.setDecimals(2)
            s.setRange(lo, 1000.0)
            s.setValue(round(val, 2))
            return s

        self._ab, self._bc, self._ca = (spin(r) for r in ratios)
        if kind == "triangle":
            rows = [(f"Tỉ lệ cạnh {A}{B}:", self._ab), (f"Tỉ lệ cạnh {B}{C}:", self._bc),
                    (f"Tỉ lệ cạnh {C}{A}:", self._ca)]
        elif kind == "isosceles_triangle":
            rows = [(f"Tỉ lệ cạnh bên {A}{B}:", self._ab),
                    (f"Tỉ lệ cạnh bên {A}{C}:", self._ca),
                    (f"Tỉ lệ cạnh đáy {B}{C}:", self._bc)]
            # 2 cạnh bên luôn bằng nhau
            self._ab.valueChanged.connect(lambda v: self._sync(self._ca, v))
            self._ca.valueChanged.connect(lambda v: self._sync(self._ab, v))
        else:
            rows = [(f"Tỉ lệ cạnh huyền {B}{C}:", self._bc),
                    (f"Tỉ lệ cạnh góc vuông {A}{B}:", self._ab),
                    (f"Tỉ lệ cạnh góc vuông {A}{C}:", self._ca)]
            # Pythago: đổi cạnh góc vuông → tính cạnh huyền; đổi cạnh huyền
            # → tính lại cạnh A–C (giữ A–B)
            self._ab.valueChanged.connect(self._legs_changed)
            self._ca.valueChanged.connect(self._legs_changed)
            self._bc.valueChanged.connect(self._hyp_changed)
        for text, s in rows:
            form.addRow(text, s)
        self._unit = QDoubleSpinBox()
        self._unit.setDecimals(2)
        self._unit.setRange(0.05, 100.0)
        self._unit.setSuffix(" cm")
        self._unit.setValue(unit)
        form.addRow("Đơn vị độ dài:", self._unit)
        self._info = QLabel()
        form.addRow("", self._info)
        self._busy = False
        for s in (self._ab, self._bc, self._ca, self._unit):
            s.valueChanged.connect(self._update_info)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self._buttons)
        self._update_info()

    def _sync(self, other, v):
        if self._busy:
            return
        self._busy = True
        other.setValue(v)
        self._busy = False

    def _legs_changed(self, *_):
        self._sync(self._bc, math.hypot(self._ab.value(), self._ca.value()))

    def _hyp_changed(self, v):
        if self._busy:
            return
        ab = self._ab.value()
        if v > ab:
            self._sync(self._ca, math.sqrt(v * v - ab * ab))

    def _update_info(self, *_):
        ab, bc, ca = self.values()[:3]
        ok = ab + bc > ca and bc + ca > ab and ca + ab > bc
        unit = self._unit.value()
        self._info.setText(
            f"Độ dài: {ab * unit:.2f} cm, {bc * unit:.2f} cm, {ca * unit:.2f} cm"
            if ok else "3 tỉ lệ này không tạo thành tam giác")
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)

    def values(self) -> tuple:
        """(AB, BC, CA, đơn vị cm)"""
        return (self._ab.value(), self._bc.value(), self._ca.value(),
                self._unit.value())


def edit_triangle_sides(tri, kind: str, scene, history) -> bool:
    global _last_unit_cm
    from items.point_label import vertex_names
    items = tri.points
    P = [p.scenePos() for p in items]
    unit = _last_unit_cm
    cur = [_len(P[1] - P[0]), _len(P[2] - P[1]), _len(P[0] - P[2])]
    ratios = tuple(x / (PX_PER_CM * unit) for x in cur)
    if kind == "isosceles_triangle":
        leg = (ratios[0] + ratios[2]) / 2
        ratios = (leg, ratios[1], leg)
    views = scene.views()
    parent = views[0] if views else None
    dlg = _SidesDialog(parent, kind, vertex_names(items), ratios, unit)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return False
    ab, bc, ca, unit = dlg.values()
    _last_unit_cm = unit
    k = PX_PER_CM * unit
    if kind == "right_triangle":
        # Góc vuông ở đỉnh 1: dựng thẳng từ 2 cạnh góc vuông
        A, u = P[0], _unit(P[1] - P[0])
        n = QPointF(-u.y(), u.x())
        if n.x() * (P[2] - A).x() + n.y() * (P[2] - A).y() < 0:
            n = QPointF(-n.x(), -n.y())
        out = [A, A + u * (ab * k), A + n * (ca * k)]
    else:
        out = triangle_targets(P, ab * k, bc * k, ca * k)
    if out is None:
        QMessageBox.information(parent, "Độ dài cạnh",
                                "3 tỉ lệ này không tạo thành tam giác.")
        return False
    moves = [(it, QPointF(it.pos()), it.pos() + (out[i] - P[i]))
             for i, it in enumerate(items)
             if (out[i] - P[i]).manhattanLength() > 1e-9]
    names = vertex_names(items)
    stuck = [names[items.index(m[0])] for m in moves
             if getattr(m[0], "is_constrained", False)]
    if stuck:
        QMessageBox.information(parent, "Độ dài cạnh",
                                f"Không đổi được: {', '.join(stuck)} là điểm "
                                "dựng hình, không di chuyển tự do được.")
        return False
    if moves:
        history.push_move_group(moves)
    return True
