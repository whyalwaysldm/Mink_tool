"""
Kịch bản dựng hình — mỗi dòng một lệnh, giống ngôn ngữ đề bài của
AlphaGeometry ("h = orthocenter a b c") nhưng dùng từ khóa tiếng Việt không dấu.
Hình dựng ra là hình động: điểm tự do kéo được, mọi điểm dựng tự cập nhật.

  tamgiac A B C              tam giác (A, B, C tự do)
  duongtron O [A]            đường tròn tâm O (đi qua A; không có A → điểm
                             bán kính không tên, kéo để đổi bán kính)
  diemngoai M O              M nằm ngoài (O)
  tieptuyen A B M O          2 tiếp tuyến MA, MB từ M tới (O)
  cattuyen C D M O           cát tuyến MCD (D kéo được trên (O))
  giaotieptuyen P B C O      tiếp tuyến tại B và C của (O) cắt nhau tại P
  tamgiacnoitiep A B C O     tam giác ABC nội tiếp đường tròn (O)
  ngoaitiep O A B C          đường tròn ngoại tiếp tam giác ABC, tâm O
  diemtren M O [A C]         M trên (O) (nếu có A C: trên cung nhỏ AC)
  diemtrendoan M A B         M trên đoạn AB
  trungdiem M A B            trung điểm
  hinhchieu E M A B          hình chiếu vuông góc của M lên đường thẳng AB
                             (đường cao: hinhchieu D A B C)
  tructam H A B C | trongtam G A B C | tamnoitiep I A B C
  doixung I M A B            đối xứng của M qua đường thẳng AB
  doixungtam I M O           đối xứng của M qua điểm O
  duongkinh D A O            D đối tâm với A trên (O)
  giao X A B C D             giao của đường thẳng AB và CD
  giaotron K A H O           giao (khác A) của đường thẳng AH với (O)
  doan A B | duongthang A B | tia A B
Dòng bắt đầu bằng # là chú thích.
"""
import math
from PyQt6.QtCore import QPointF

COMMANDS = ("tamgiac", "duongtron", "tamgiacnoitiep", "ngoaitiep", "diemtren",
            "diemngoai", "tieptuyen", "cattuyen", "giaotieptuyen",
            "diemtrendoan", "trungdiem", "hinhchieu", "tructam", "trongtam",
            "tamnoitiep", "doixung", "doixungtam", "duongkinh", "giao",
            "giaotron", "doan", "duongthang", "tia")


class ScriptError(Exception):
    pass


class Builder:
    """Dựng hình từ kịch bản vào một scene (1 bước hoàn tác)."""

    def __init__(self, scene):
        self.scene = scene
        pr = scene.page_rect(0) if hasattr(scene, "page_rect") else None
        self.cx = pr.center().x() if pr else 0.0
        self.cy = (pr.top() + 420) if pr else 400.0
        self.R = 210.0
        self.points: dict = {}       # tên → PointItem
        self.circles: dict = {}      # tên tâm → đường tròn
        self.items: list = []        # mọi item mới, theo thứ tự thêm
        self._segs: set = set()
        self._free_k = 0
        self.warnings: list = []

    # ── Tiện ích ──────────────────────────────────────────────────────
    def _add(self, it):
        self.scene.addItem(it)
        self.items.append(it)
        return it

    def _name(self, name, pt):
        if name in self.points:
            raise ScriptError(f"Điểm {name} đã có")
        self.points[name] = pt
        return self._add(pt)

    def pt(self, name):
        """Điểm đã có; chưa có → tạo điểm tự do (và ghi cảnh báo)."""
        if name not in self.points:
            from items.point import PointItem
            a = 2.4 + 1.1 * self._free_k
            self._free_k += 1
            self._name(name, PointItem(QPointF(self.cx + 0.8 * self.R * math.cos(a),
                                               self.cy + 0.8 * self.R * math.sin(a))))
            self.warnings.append(f"{name} chưa được dựng → đặt là điểm tự do")
        return self.points[name]

    def circle(self, name):
        if name not in self.circles:
            raise ScriptError(f"Chưa có đường tròn ({name})")
        return self.circles[name]

    def seg(self, a, b):
        from items.segment import SegmentItem
        key = frozenset((a, b))
        if a is b or key in self._segs:
            return
        self._segs.add(key)
        self._add(SegmentItem(a, b))

    @staticmethod
    def _circle_curve(c):
        from utils.snap_engine import curves_of
        return curves_of(c)[0]

    @staticmethod
    def _anchors(host):
        if hasattr(host, "center_pt"):
            return [host.center_pt, host.radius_pt]
        if hasattr(host, "_p1") and hasattr(host, "_p3"):
            return [host._p1, host._p2, host._p3]
        return [host.p1, host.p2]

    def _on_circle(self, name, circ, angle_deg):
        from items.on_curve import PointOnCurveItem
        c, r = self._circle_curve(circ)[1:3]
        t = math.radians(angle_deg)
        pos = QPointF(c.x() + r * math.cos(t), c.y() + r * math.sin(t))
        return self._name(name, PointOnCurveItem(circ, 0, pos, self._anchors(circ)))

    # ── Lệnh ──────────────────────────────────────────────────────────
    def run(self, text: str):
        for n, raw in enumerate(text.splitlines(), 1):
            line = raw.split("#", 1)[0].replace("(", " ").replace(")", " ").strip()
            if not line:
                continue
            cmd, *args = line.split()
            cmd = cmd.lower()
            if cmd not in COMMANDS:
                raise ScriptError(f"Dòng {n}: không hiểu lệnh '{cmd}'")
            try:
                getattr(self, "c_" + cmd)(*args)
            except TypeError:
                raise ScriptError(f"Dòng {n}: sai số tham số cho '{cmd}'")
            except ScriptError as e:
                raise ScriptError(f"Dòng {n}: {e}")

    def c_tamgiac(self, a, b, c):
        from items.point import PointItem
        from items.shape import ShapeItem
        from items.segment import SegmentItem
        cx, cy, R = self.cx, self.cy, self.R
        P = []
        for name, (dx, dy) in zip((a, b, c), ((-0.15, -1.0), (-1.0, 0.55), (1.05, 0.55))):
            P.append(self.points.get(name) or
                     self._name(name, PointItem(QPointF(cx + dx * R, cy + dy * R))))
        self._triangle(P)

    def _triangle(self, P):
        from items.shape import ShapeItem
        from items.segment import SegmentItem
        edges = []
        for k in range(3):
            key = frozenset((P[k], P[(k + 1) % 3]))
            self._segs.add(key)
            edges.append(SegmentItem(P[k], P[(k + 1) % 3]))
        for e in edges:
            self._add(e)
        self._add(ShapeItem(P, "tam giác", kind="triangle", edges=edges))

    def c_duongtron(self, o, a=None):
        from items.point import PointItem
        from items.circle import CircleItem
        # Đường tròn đứng riêng (không có tam giác nội tiếp) lệch trái để chừa
        # chỗ cho điểm nằm ngoài
        ox = self.cx if a else self.cx - 0.45 * self.R
        O = self.points.get(o) or self._name(o, PointItem(QPointF(ox, self.cy)))
        ang = math.radians(-110 if a else -90)
        pos = QPointF(O.scenePos().x() + self.R * math.cos(ang),
                      O.scenePos().y() + self.R * math.sin(ang))
        if a:
            A = self.points.get(a) or self._name(a, PointItem(pos))
        else:
            A = self._add(PointItem(pos))          # điểm bán kính, không tên
        self.circles[o] = self._add(CircleItem(O, A))

    def c_diemngoai(self, m, o):
        from items.point import PointItem
        c = self._circle_curve(self.circle(o))[1]
        self._name(m, PointItem(QPointF(c.x() + 1.85 * self.R, c.y() + 0.1 * self.R)))

    def c_tieptuyen(self, a, b, m, o):
        from items.tangent_point import TangentPointItem, tangent_point
        M, circ = self.pt(m), self.circle(o)
        if tangent_point(M.scenePos(), self._circle_curve(circ), 1) is None:
            raise ScriptError(f"{m} không nằm ngoài ({o})")
        anchors = self._anchors(circ) + [M]
        for name, side in ((a, -1), (b, 1)):          # A phía trên, B phía dưới
            T = self._name(name, TangentPointItem(M, circ, side, anchors))
            self.seg(M, T)

    def c_cattuyen(self, c, d, m, o):
        from items.on_curve import IntersectionPointItem
        from utils.snap_engine import curves_of, intersect_curves
        M, circ = self.pt(m), self.circle(o)
        cen = self._circle_curve(circ)[1]
        pm = M.scenePos()
        base = math.degrees(math.atan2(pm.y() - cen.y(), pm.x() - cen.x()))
        D = self._on_circle(d, circ, base + 180 - 32)  # đầu xa, kéo được
        ln = self._helper_line(M, D)
        pts = intersect_curves(curves_of(ln)[0], self._circle_curve(circ), extend=True)
        if len(pts) < 2:
            raise ScriptError(f"Cát tuyến từ {m} không cắt ({o})")
        pos = min(pts, key=lambda q: (q.x() - pm.x()) ** 2 + (q.y() - pm.y()) ** 2)
        anchors = [M, D] + [p for p in self._anchors(circ) if p not in (M, D)]
        C = self._name(c, IntersectionPointItem(ln, 0, circ, 0, pos, anchors))
        self.seg(M, D)

    def c_giaotieptuyen(self, p, b, c, o):
        from items.computed import ComputedPointItem, tangents_meet
        B, C, O = self.pt(b), self.pt(c), self.pt(o)
        if o not in self.circles:
            raise ScriptError(f"Chưa có đường tròn ({o})")
        P = self._name(p, ComputedPointItem([O, B, C], tangents_meet))
        self.seg(P, B)
        self.seg(P, C)

    def c_tamgiacnoitiep(self, a, b, c, o):
        if o not in self.circles:
            self.c_duongtron(o, a)
        circ = self.circle(o)
        P = []
        for name, ang in ((a, -95), (b, 145), (c, 30)):    # nhọn, không cân, AB < AC
            P.append(self.points.get(name) or self._on_circle(name, circ, ang))
        self._triangle(P)

    def c_ngoaitiep(self, o, a, b, c):
        from items.circumcircle import CircumcircleItem, CircumcenterItem
        A, B, C = self.pt(a), self.pt(b), self.pt(c)
        self.circles[o] = self._add(CircumcircleItem(A, B, C))
        self._name(o, CircumcenterItem(A, B, C))

    def c_diemtren(self, m, o, a=None, c=None):
        circ = self.circle(o)
        cen = self._circle_curve(circ)[1]
        if a and c:
            # Điểm trên cung nhỏ AC (lệch khỏi điểm giữa để hình không suy biến)
            A, C = self.pt(a).scenePos(), self.pt(c).scenePos()
            ta = math.atan2(A.y() - cen.y(), A.x() - cen.x())
            tc = math.atan2(C.y() - cen.y(), C.x() - cen.x())
            d = (tc - ta + math.pi) % (2 * math.pi) - math.pi
            ang = math.degrees(ta + d * 0.4)
        else:
            ang = -40 + 70 * len([1 for p in self.points.values()
                                  if getattr(p, "host", None) is circ])
        self._on_circle(m, circ, ang)

    def c_diemtrendoan(self, m, a, b):
        from items.on_curve import PointOnCurveItem
        A, B = self.pt(a), self.pt(b)
        self.seg(A, B)
        host = next(it for it in self.items if getattr(it, "p1", None) in (A, B)
                    and getattr(it, "p2", None) in (A, B))
        pa, pb = A.scenePos(), B.scenePos()
        pos = QPointF(pa.x() * 0.6 + pb.x() * 0.4, pa.y() * 0.6 + pb.y() * 0.4)
        self._name(m, PointOnCurveItem(host, 0, pos, [A, B]))

    def c_trungdiem(self, m, a, b):
        from items.midpoint import MidpointItem
        A, B = self.pt(a), self.pt(b)
        self.seg(A, B)
        self._name(m, MidpointItem(A, B))

    def c_hinhchieu(self, e, m, a, b):
        from items.constructed import FootPointItem
        M, A, B = self.pt(m), self.pt(a), self.pt(b)
        E = self._name(e, FootPointItem(M, A, B))
        self.seg(M, E)
        self.seg(E, A)             # kéo dài cạnh tới chân (trùng cạnh nếu ở trong)
        self.seg(E, B)

    def _computed(self, name, fn, *names):
        from items.computed import ComputedPointItem
        self._name(name, ComputedPointItem([self.pt(n) for n in names], fn))

    def c_tructam(self, h, a, b, c):
        from items.computed import orthocenter
        self._computed(h, orthocenter, a, b, c)

    def c_trongtam(self, g, a, b, c):
        from items.computed import centroid
        self._computed(g, centroid, a, b, c)

    def c_tamnoitiep(self, i, a, b, c):
        from items.computed import incenter
        self._computed(i, incenter, a, b, c)

    def c_doixung(self, i, m, a, b):
        from items.transform import Transform, TransformedPointItem, AXIS_REFLECT
        self._name(i, TransformedPointItem(
            self.pt(m), Transform(AXIS_REFLECT, axis=(self.pt(a), self.pt(b)))))

    def c_doixungtam(self, i, m, o):
        from items.transform import Transform, TransformedPointItem, POINT_REFLECT
        self._name(i, TransformedPointItem(
            self.pt(m), Transform(POINT_REFLECT, center=self.pt(o))))

    def c_duongkinh(self, d, a, o):
        self.c_doixungtam(d, a, o)
        self.seg(self.pt(a), self.pt(d))

    def c_giao(self, x, a, b, c, d):
        from items.on_curve import IntersectionPointItem
        from utils.snap_engine import curves_of, intersect_curves
        A, B, C, D = (self.pt(n) for n in (a, b, c, d))
        l1, l2 = self._helper_line(A, B), self._helper_line(C, D)
        ip = intersect_curves(curves_of(l1)[0], curves_of(l2)[0])
        if not ip:
            raise ScriptError(f"{a}{b} và {c}{d} không cắt nhau")
        X = self._name(x, IntersectionPointItem(l1, 0, l2, 0, ip[0], [A, B, C, D]))
        for p in (A, B, C, D):             # 2 đường, kéo dài tới giao điểm
            self.seg(X, p)

    def c_giaotron(self, k, a, h, o):
        from items.on_curve import IntersectionPointItem
        from utils.snap_engine import curves_of, intersect_curves
        A, H, circ = self.pt(a), self.pt(h), self.circle(o)
        ln = self._helper_line(A, H)
        pts = intersect_curves(curves_of(ln)[0], self._circle_curve(circ), extend=True)
        if not pts:
            raise ScriptError(f"Đường thẳng {a}{h} không cắt ({o})")
        pa = A.scenePos()
        pos = max(pts, key=lambda q: (q.x() - pa.x()) ** 2 + (q.y() - pa.y()) ** 2)
        anchors = [A, H] + [p for p in self._anchors(circ) if p not in (A, H)]
        K = self._name(k, IntersectionPointItem(ln, 0, circ, 0, pos, anchors))
        self.seg(A, K)

    def _helper_line(self, a, b):
        """Đường phụ ẩn (không vẽ, không bắt dính) — chỉ để tính giao điểm."""
        from items.line import LineItem
        ln = LineItem(a, b)
        ln.setVisible(False)
        ln.setFlag(ln.GraphicsItemFlag.ItemIsSelectable, False)
        return self._add(ln)

    def c_doan(self, a, b):
        self.seg(self.pt(a), self.pt(b))

    def c_duongthang(self, a, b):
        from items.line import LineItem
        self._add(LineItem(self.pt(a), self.pt(b)))

    def c_tia(self, a, b):
        from items.line import RayItem
        self._add(RayItem(self.pt(a), self.pt(b)))


def _farther(p, q, x) -> bool:
    """p xa x hơn q?"""
    a, b, c = p.scenePos(), q.scenePos(), x.scenePos()
    return (a.x() - c.x()) ** 2 + (a.y() - c.y()) ** 2 > \
        (b.x() - c.x()) ** 2 + (b.y() - c.y()) ** 2


def build(scene, history, text: str) -> Builder:
    """Chạy kịch bản; thêm hình + tên điểm vào scene thành 1 bước hoàn tác."""
    from items.point_label import PointLabelItem
    b = Builder(scene)
    try:
        b.run(text)
    except Exception:
        for it in reversed(b.items):          # lỗi → gỡ phần đã dựng
            if it.scene() is not None:
                scene.removeItem(it)
            if hasattr(it, "remove_from_scene"):
                it.remove_from_scene()
        raise
    labels = []
    for name, p in b.points.items():
        p.label = name
        lbl = PointLabelItem(p, name)
        scene.addItem(lbl)
        labels.append(lbl)
    history.push_add_batch(scene, b.items + labels)
    return b
