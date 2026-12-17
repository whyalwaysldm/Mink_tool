"""
Đọc đề bài hình học tiếng Việt → kịch bản dựng hình (autodraw/script.py).

Cách làm giống bộ đọc đề của Inter-GPS: mỗi dạng câu quen thuộc của đề hình
phẳng là một mẫu (regex); mẫu khớp ở đâu thì sinh lệnh dựng ở đó, theo thứ
tự xuất hiện trong đề. Câu không khớp mẫu nào được báo lại để người dùng tự
viết thêm lệnh.
"""
import re
import unicodedata

# Tên điểm: A, A1, A_1, A', A''
_N = r"(?-i:[A-Z](?:_?\d+|'+)?)"
_NL = rf"{_N}(?:\s*(?:,|và)\s*{_N})*"           # danh sách tên điểm
_P = rf"{_N}{_N}"                                 # tên đoạn / đường: AB
_PL = rf"{_P}(?:\s*(?:,|và)\s*{_P})*"
_C = rf"\(\s*({_N})\s*(?:;\s*[^)]*)?\)"            # đường tròn (O) hoặc (O; R)

_name_re = re.compile(_N)


def _names(s: str) -> list:
    return _name_re.findall(s)


def _pairs(s: str) -> list:
    out = []
    for part in re.split(r"\s*(?:,|và)\s*", s.strip()):
        ns = _names(part)
        if len(ns) == 2:
            out.append(ns)
    return out


class _State:
    def __init__(self):
        self.lines: list = []
        self.defined: set = set()
        self.tri = None            # tam giác chính (A, B, C)
        self.circle = None         # tên tâm đường tròn chính
        self.used_spans: list = []

    def emit(self, line: str, defines=()):
        new = [d for d in defines if d not in self.defined]
        if defines and not new:
            return                 # đã dựng rồi
        self.defined.update(defines)
        self.lines.append(line)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.replace("Δ", "tam giác ").replace("∆", "tam giác ")
    text = text.replace("’", "'").replace("′", "'").replace("″", "''")
    text = text.replace("∩", " cắt ")
    return re.sub(r"[ \t]+", " ", text)


def parse(text: str) -> tuple:
    """Trả về (kịch bản, danh sách câu chưa hiểu)."""
    text = _norm(text)
    st = _State()
    rules = []

    def rule(pattern):
        def deco(fn):
            rules.append((re.compile(pattern, re.IGNORECASE), fn))
            return fn
        return deco

    # ── Tam giác (nội tiếp đường tròn) ────────────────────────────────
    @rule(rf"tam giác\s+({_N})({_N})({_N})"
          rf"(?P<rest>[^.;]*?nội tiếp\s+(?:trong\s+)?(?:đường tròn\s+)?{_C})?")
    def _tri(m):
        a, b, c = m.group(1), m.group(2), m.group(3)
        if st.tri is not None:
            return
        st.tri = (a, b, c)
        if m.group("rest"):
            o = m.group(5)
            st.circle = o
            st.emit(f"tamgiacnoitiep {a} {b} {c} {o}", (a, b, c, o))
        else:
            st.emit(f"tamgiac {a} {b} {c}", (a, b, c))

    # ── Đường tròn đứng riêng: "Cho (O)", "Cho (O; R)", "đường tròn (O)" ──
    @rule(rf"(?:cho|đường tròn)\s+{_C}")
    def _circle(m):
        if st.circle is None and st.tri is None:
            st.circle = m.group(1)
            st.emit(f"duongtron {m.group(1)}", (m.group(1),))

    @rule(rf"({_N})\s+(?:là\s+)?(?:một\s+)?(?:điểm\s+)?nằm\s+(?:ở\s+)?ngoài\s+"
          rf"(?:đường tròn)?\s*(?:{_C})?")
    def _outside(m):
        if st.circle is None and m.group(2) and st.tri is None:
            st.circle = m.group(2)            # "Cho điểm M nằm ngoài (O)"
            st.emit(f"duongtron {m.group(2)}", (m.group(2),))
        if st.circle:
            st.emit(f"diemngoai {m.group(1)} {st.circle}", (m.group(1),))

    # ── Tiếp tuyến, cát tuyến ─────────────────────────────────────────
    @rule(rf"tiếp tuyến\s+({_N})({_N})\s*(?:,|và)\s*({_N})({_N})")
    def _tangents(m):
        p, a, p2, b = (m.group(i) for i in range(1, 5))
        if st.circle and p == p2:
            st.emit(f"tieptuyen {a} {b} {p} {st.circle}", (a, b))

    @rule(rf"cát tuyến\s+({_N})({_N})({_N})")
    def _secant(m):
        p, c, d = m.group(1), m.group(2), m.group(3)
        if st.circle:
            st.emit(f"cattuyen {c} {d} {p} {st.circle}", (c, d))

    @rule(rf"đường thẳng\s+(?:đi\s+)?qua\s+({_N})\s+cắt\s+(?:đường tròn\s+)?{_C}\s+"
          rf"tại\s+({_N})\s*(?:,|và)\s*({_N})"
          rf"(?:\s+và\s+cắt\s+(?:đoạn\s+|đường thẳng\s+|cạnh\s+)?({_N})({_N})\s+"
          rf"tại\s+({_N}))?")
    def _line_through(m):
        p, o, c, d = m.group(1), m.group(2), m.group(3), m.group(4)
        st.emit(f"cattuyen {c} {d} {p} {o}", (c, d))
        if m.group(7):
            st.emit(f"giao {m.group(7)} {p} {d} {m.group(5)} {m.group(6)}", (m.group(7),))

    @rule(rf"tiếp tuyến\s+tại\s+({_N})\s*(?:,|và)\s*({_N})\s+(?:của\s+(?:đường tròn\s+)?"
          rf"{_C}\s+)?cắt nhau\s+tại\s+({_N})")
    def _tangents_meet(m):
        b, c, o, p = m.group(1), m.group(2), m.group(3) or st.circle, m.group(4)
        if o:
            st.emit(f"giaotieptuyen {p} {b} {c} {o}", (p,))

    # ── Tâm đường tròn ngoại tiếp / nội tiếp, trực tâm, trọng tâm ─────
    @rule(rf"({_N})\s+là\s+tâm\s+(?:của\s+)?đường tròn\s+ngoại tiếp")
    def _circum(m):
        if st.tri and st.circle is None:
            st.circle = m.group(1)
            st.emit(f"ngoaitiep {m.group(1)} {' '.join(st.tri)}", (m.group(1),))

    @rule(rf"({_N})\s+là\s+tâm\s+(?:của\s+)?đường tròn\s+nội tiếp")
    def _inc(m):
        if st.tri:
            st.emit(f"tamnoitiep {m.group(1)} {' '.join(st.tri)}", (m.group(1),))

    @rule(rf"({_N})\s+là\s+trực tâm")
    def _ortho(m):
        if st.tri:
            st.emit(f"tructam {m.group(1)} {' '.join(st.tri)}", (m.group(1),))

    @rule(rf"({_N})\s+là\s+trọng tâm")
    def _cen(m):
        if st.tri:
            st.emit(f"trongtam {m.group(1)} {' '.join(st.tri)}", (m.group(1),))

    # ── Đường cao ─────────────────────────────────────────────────────
    def _altitude(x, y):
        if st.tri and x in st.tri:
            others = [v for v in st.tri if v != x]
            st.emit(f"hinhchieu {y} {x} {others[0]} {others[1]}", (y,))

    @rule(rf"({_PL})\s+là\s+(?:các|ba|3|hai|2)\s+đường cao")
    def _alts(m):
        for x, y in _pairs(m.group(1)):
            _altitude(x, y)

    @rule(rf"đường cao\s+({_PL})(?:\s+(?:của tam giác\s+{_N}{_N}{_N}\s+)?"
          rf"cắt nhau\s+tại\s+({_N}))?")
    def _alt(m):
        for x, y in _pairs(m.group(1)):
            _altitude(x, y)
        if m.group(2) and st.tri:            # 3 đường cao cắt nhau tại trực tâm
            st.emit(f"tructam {m.group(2)} {' '.join(st.tri)}", (m.group(2),))

    # ── Trung điểm ────────────────────────────────────────────────────
    @rule(rf"({_NL})\s+(?:lần lượt\s+)?là\s+trung điểm\s+(?:của\s+)?(?:các\s+)?"
          rf"(?:đoạn\s+|cạnh\s+)?({_PL})")
    def _mid(m):
        for n, (a, b) in zip(_names(m.group(1)), _pairs(m.group(2))):
            st.emit(f"trungdiem {n} {a} {b}", (n,))

    # ── Điểm trên cung / đường tròn / đoạn ────────────────────────────
    @rule(rf"({_N})\s+(?:là\s+)?(?:một\s+)?(?:điểm\s+)?(?:nằm\s+|di động\s+|"
          rf"thay đổi\s+|bất kì\s+|bất kỳ\s+)*trên\s+cung\s+(?:nhỏ\s+|lớn\s+)?"
          rf"({_N})({_N})")
    def _on_arc(m):
        if st.circle:
            st.emit(f"diemtren {m.group(1)} {st.circle} {m.group(2)} {m.group(3)}",
                    (m.group(1),))

    @rule(rf"({_N})\s+(?:là\s+)?(?:một\s+)?(?:điểm\s+)?(?:nằm\s+|di động\s+|"
          rf"thay đổi\s+|bất kì\s+|bất kỳ\s+)*trên\s+(?:đường tròn\s+)?{_C}")
    def _on_circle(m):
        st.emit(f"diemtren {m.group(1)} {m.group(2)}", (m.group(1),))

    @rule(rf"({_N})\s+(?:là\s+)?(?:một\s+)?(?:điểm\s+)?(?:nằm\s+|di động\s+|"
          rf"thay đổi\s+|bất kì\s+|bất kỳ\s+)*trên\s+(?:cạnh|đoạn(?:\s+thẳng)?)\s+"
          rf"({_N})({_N})")
    def _on_seg(m):
        st.emit(f"diemtrendoan {m.group(1)} {m.group(2)} {m.group(3)}", (m.group(1),))

    # ── Hình chiếu vuông góc ──────────────────────────────────────────
    @rule(rf"({_NL})\s+(?:lần lượt\s+)?là\s+hình chiếu(?:\s+vuông góc)?\s+"
          rf"(?:của\s+)?({_N})\s+(?:trên|lên|xuống)\s+(?:các\s+)?"
          rf"(?:cạnh\s+|đường thẳng\s+)?({_PL})")
    def _proj(m):
        src = m.group(2)
        for n, (a, b) in zip(_names(m.group(1)), _pairs(m.group(3))):
            st.emit(f"hinhchieu {n} {src} {a} {b}", (n,))

    # ── Đối xứng ──────────────────────────────────────────────────────
    @rule(rf"({_NL})\s+(?:lần lượt\s+)?(?:là\s+)?(?:các\s+)?(?:điểm\s+)?đối xứng\s+"
          rf"(?:với\s+)?({_N})\s+qua\s+(?:các\s+)?(?:đường thẳng\s+|cạnh\s+|điểm\s+)?"
          rf"((?:{_PL})|{_N})")
    def _refl(m):
        src, tgt = m.group(2), m.group(3)
        pairs = _pairs(tgt)
        names = _names(m.group(1))
        if pairs:
            for n, (a, b) in zip(names, pairs):
                st.emit(f"doixung {n} {src} {a} {b}", (n,))
        else:
            for n in names:
                st.emit(f"doixungtam {n} {src} {tgt}", (n,))

    # ── Đường kính ────────────────────────────────────────────────────
    @rule(rf"đường kính\s+({_N})({_N})")
    def _diam(m):
        a, d = m.group(1), m.group(2)
        if st.circle and a in st.defined:
            st.emit(f"duongkinh {d} {a} {st.circle}", (d,))

    # ── Giao điểm ─────────────────────────────────────────────────────
    @rule(rf"(?:tia|đường thẳng)?\s*({_N})({_N})\s+cắt\s+(?:lại\s+)?(?:đường tròn\s+)?"
          rf"{_C}\s+(?:lần thứ hai\s+)?tại\s+(?:điểm\s+)?(?:thứ hai\s+)?({_N})")
    def _cut_circle(m):
        a, h, o, k = m.group(1), m.group(2), m.group(3), m.group(4)
        st.emit(f"giaotron {k} {a} {h} {o}", (k,))

    @rule(rf"(?:tia|đường thẳng)?\s*({_N})({_N})\s+cắt\s+(?:tia\s+|đường thẳng\s+|"
          rf"cạnh\s+|đoạn\s+)?({_N})({_N})\s+tại\s+(?:điểm\s+)?({_N})")
    def _cut_line(m):
        a, b, c, d, x = (m.group(i) for i in range(1, 6))
        st.emit(f"giao {x} {a} {b} {c} {d}", (x,))

    # ── Áp dụng các mẫu theo thứ tự xuất hiện ─────────────────────────
    hits = []
    for k, (rx, fn) in enumerate(rules):
        for m in rx.finditer(text):
            hits.append((m.start(), k, m, fn))
    hits.sort(key=lambda h: (h[0], h[1]))
    covered = []
    for start, _, m, fn in hits:
        n_before = len(st.lines)
        fn(m)
        if len(st.lines) > n_before or start in [c[0] for c in covered]:
            covered.append((m.start(), m.end()))

    # Câu không khớp mẫu nào (bỏ qua câu hỏi "chứng minh", "tính"…)
    unknown = []
    pos = 0
    for sent in re.split(r"(?<=[.;:])\s+|\n+", text):
        s0 = text.find(sent, pos)
        s1 = s0 + len(sent)
        pos = s1
        s = sent.strip()
        if not s or not re.search(_N, s):
            continue
        if re.match(r"^(?:[a-z]\)|chứng minh|tính|tìm|xác định|cmr)", s, re.IGNORECASE):
            continue
        if not any(a < s1 and b > s0 for a, b in covered):
            unknown.append(s)
    return "\n".join(st.lines), unknown
