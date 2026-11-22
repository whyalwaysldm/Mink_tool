"""
Nhật ký phiên chạy (session_log.txt, cạnh error_log.txt) — để kiểm tra lỗi.

• Mỗi lần mở chương trình → xóa trắng và ghi lại từ đầu.
• Ghi: hình được vẽ / xóa, di chuyển, hoàn tác / làm lại, đổi công cụ,
  mở / đóng tab phiên làm việc, cảnh báo Qt và lỗi (kèm traceback).
• Mỗi dòng ghi xong là flush ngay → chương trình có văng thì log vẫn còn.
"""
import os
import sys
import datetime

LOG_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "session_log.txt"))

_file = None


def start():
    """Gọi 1 lần khi mở chương trình: reset file log."""
    global _file
    try:
        _file = open(LOG_PATH, "w", encoding="utf-8")
    except OSError:
        _file = None
        return
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        from PyQt6.QtCore import QT_VERSION_STR, PYQT_VERSION_STR
        qt = f"Qt {QT_VERSION_STR}, PyQt {PYQT_VERSION_STR}"
    except Exception:
        qt = "Qt ?"
    _write(f"=== GeoDraw mở lúc {now} — Python {sys.version.split()[0]}, {qt} ===")
    _install_qt_handler()


def log(msg: str):
    _write(f"{datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]}  {msg}")


def _write(line: str):
    if _file is None:
        return
    try:
        _file.write(line + "\n")
        _file.flush()
    except Exception:
        pass


def _install_qt_handler():
    """Cảnh báo / lỗi của Qt (vd. 'QGraphicsScene::addItem…') cũng vào log."""
    try:
        from PyQt6.QtCore import qInstallMessageHandler, QtMsgType
    except Exception:
        return
    names = {QtMsgType.QtWarningMsg: "Qt cảnh báo",
             QtMsgType.QtCriticalMsg: "Qt lỗi",
             QtMsgType.QtFatalMsg: "Qt lỗi nặng"}

    def handler(kind, context, message):
        if kind in names:
            log(f"[{names[kind]}] {message}")
        print(message, file=sys.__stderr__)

    qInstallMessageHandler(handler)


# ── Mô tả đối tượng ──────────────────────────────────────────────────────────

_NAMES = {
    "PointItem": "Điểm", "SegmentItem": "Đoạn", "LineItem": "Đường thẳng",
    "RayItem": "Tia", "CircleItem": "Đường tròn", "ArcItem": "Cung",
    "PolygonItem": "Đa giác", "ShapeItem": "Hình", "LabelItem": "Nhãn",
    "PointLabelItem": "Tên", "CircumcircleItem": "Đường tròn ngoại tiếp",
    "BisectorRayItem": "Phân giác", "InkStrokeItem": "Nét bút",
}
# Thuộc tính chứa điểm xác định đối tượng (theo các loại item trong items/)
_POINT_ATTRS = ("p1", "p2", "center_pt", "radius_pt", "p_start", "p_mid",
                "p_end", "_p1", "_vertex", "_p2", "_p3", "_point")


def _pt(p) -> str:
    try:
        sp = p.scenePos()
        name = getattr(p, "label", "") or ""
        return f"{name}({sp.x():.1f}, {sp.y():.1f})"
    except Exception:
        return "?"


def describe(item) -> str:
    """Tên loại + tên / tọa độ các điểm của item, vd. 'Đoạn A(0.0, 0.0)–B(…)'."""
    try:
        from items.point import PointItem
        cls = type(item).__name__
        kind = _NAMES.get(cls, cls)
        if cls == "ShapeItem":
            kind = getattr(item, "shape_label", "") or kind
        elif cls != "PointItem" and isinstance(item, PointItem):
            kind = f"Điểm ({cls})"
        if isinstance(item, PointItem):
            return f"{kind} {_pt(item)}"
        pts = list(getattr(item, "points", []) or [])
        if not pts:
            pts = [getattr(item, a) for a in _POINT_ATTRS
                   if isinstance(getattr(item, a, None), PointItem)]
        if pts:
            return f"{kind} " + "–".join(_pt(p) for p in pts)
        text = getattr(item, "toPlainText", None)
        if callable(text):
            return f"{kind} «{text()}»"
        return kind
    except Exception as e:                 # log không được làm hỏng chương trình
        return f"{type(item).__name__} (lỗi mô tả: {e})"
