"""Hộp thoại "Vẽ hình từ đề bài": đề bài → kịch bản dựng hình → hình."""
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QPlainTextEdit, QPushButton, QCheckBox)
from PyQt6.QtGui import QFont

_last_problem = ""
_last_script = ""


class AutoDrawDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Vẽ hình từ đề bài")
        self.resize(720, 640)
        lay = QVBoxLayout(self)

        lay.addWidget(QLabel("1. Dán đề bài (tiếng Việt):"))
        self.problem = QPlainTextEdit(_last_problem)
        self.problem.setPlaceholderText(
            "Ví dụ: Cho tam giác ABC nhọn nội tiếp (O). Gọi H là trực tâm. "
            "M là một điểm nằm trên cung nhỏ AC. Gọi E, F lần lượt là hình "
            "chiếu vuông góc của M trên AB, BC.")
        lay.addWidget(self.problem, 2)
        row = QHBoxLayout()
        btn_parse = QPushButton("Đọc đề → lệnh dựng")
        btn_parse.clicked.connect(self._parse)
        row.addWidget(btn_parse)
        row.addStretch()
        lay.addLayout(row)

        lay.addWidget(QLabel("2. Lệnh dựng hình (sửa / thêm được; mỗi dòng một lệnh):"))
        self.script = QPlainTextEdit(_last_script)
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        self.script.setFont(mono)
        lay.addWidget(self.script, 2)
        self.info = QLabel()
        self.info.setWordWrap(True)
        lay.addWidget(self.info)

        help_lbl = QLabel(
            "<small>Lệnh: tamgiac A B C · tamgiacnoitiep A B C O · duongtron O A · "
            "ngoaitiep O A B C · diemtren M O [A C] · diemtrendoan M A B · "
            "trungdiem M A B · hinhchieu E M A B · tructam / trongtam / "
            "tamnoitiep H A B C · doixung I M A B · doixungtam I M O · "
            "duongkinh D A O · giao X A B C D · giaotron K A H O · "
            "doan / duongthang / tia A B</small>")
        help_lbl.setWordWrap(True)
        lay.addWidget(help_lbl)

        row2 = QHBoxLayout()
        self.new_tab = QCheckBox("Vẽ trong tab mới")
        self.new_tab.setChecked(True)
        row2.addWidget(self.new_tab)
        row2.addStretch()
        btn_draw = QPushButton("Vẽ")
        btn_draw.setDefault(True)
        btn_draw.clicked.connect(self._draw)
        btn_close = QPushButton("Đóng")
        btn_close.clicked.connect(self.reject)
        row2.addWidget(btn_draw)
        row2.addWidget(btn_close)
        lay.addLayout(row2)

    def _parse(self):
        from autodraw.parse_vi import parse
        script, unknown = parse(self.problem.toPlainText())
        self.script.setPlainText(script)
        if unknown:
            self.info.setText("⚠ Chưa hiểu các câu sau — tự thêm lệnh nếu cần:\n• " +
                              "\n• ".join(unknown))
        elif script:
            self.info.setText("✓ Đã đọc xong đề. Kiểm tra lệnh rồi bấm Vẽ.")
        else:
            self.info.setText("⚠ Không nhận ra câu nào — hãy viết lệnh dựng bằng tay.")

    def _draw(self):
        global _last_problem, _last_script
        if not self.script.toPlainText().strip():
            self._parse()
        if not self.script.toPlainText().strip():
            return
        _last_problem = self.problem.toPlainText()
        _last_script = self.script.toPlainText()
        self.accept()

    def result_script(self) -> str:
        return self.script.toPlainText()
