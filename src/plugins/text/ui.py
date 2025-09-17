from __future__ import annotations
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLineEdit, QPushButton, QColorDialog, QHBoxLayout,
    QLabel, QCheckBox, QFontComboBox, QComboBox, QSpinBox
)


class TextSettingsWidget(QWidget):
    # text, color, font_family, font_size, x, y, bold
    valuesChanged = Signal(str, QColor, str, int, float, float, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        # Text row
        row_text = QHBoxLayout()
        row_text.addWidget(QLabel("Text"))
        self.txt = QLineEdit()
        self.txt.setPlaceholderText("Enter text…")
        row_text.addWidget(self.txt)
        layout.addLayout(row_text)

        # Font row
        row_font = QHBoxLayout()
        row_font.addWidget(QLabel("Font"))
        self.cmb_font = QFontComboBox()
        row_font.addWidget(self.cmb_font)
        layout.addLayout(row_font)

        # Size row (use SpinBox like waveform controls)
        row_size = QHBoxLayout()
        row_size.addWidget(QLabel("Size"))
        self.spn_size = QSpinBox()
        self.spn_size.setRange(8, 200)
        row_size.addWidget(self.spn_size)
        layout.addLayout(row_size)

        # Color row (simple button like waveform color buttons)
        row_color = QHBoxLayout()
        row_color.addWidget(QLabel("Color"))
        self.btn_color = QPushButton("Pick Color")
        row_color.addWidget(self.btn_color)
        layout.addLayout(row_color)

        # Alignment row (use ComboBox for consistency with waveform rows)
        row_align = QHBoxLayout()
        row_align.addWidget(QLabel("Alignment"))
        self.cmb_align = QComboBox()
        self.cmb_align.addItems(["Left", "Center", "Right"])
        row_align.addWidget(self.cmb_align)
        layout.addLayout(row_align)

        # Bold row
        row_bold = QHBoxLayout()
        self.chk_bold = QCheckBox("Bold")
        row_bold.addWidget(self.chk_bold)
        row_bold.addStretch(1)
        layout.addLayout(row_bold)

        layout.addStretch(1)

        # Internal state
        self._x = 0.5
        self._y = 0.85
        self._color = QColor(255, 255, 255)

        # Wire events
        self.txt.textChanged.connect(self.emit_values)
        self.cmb_font.currentFontChanged.connect(lambda _: self.emit_values())
        self.spn_size.valueChanged.connect(self.emit_values)
        self.btn_color.clicked.connect(self.pick_color)
        self.cmb_align.currentIndexChanged.connect(self._on_alignment_changed)
        self.chk_bold.stateChanged.connect(self.emit_values)

    def set_values(self, text: str, color: QColor, font_size: int, x: float, y: float, bold: bool, font_family: str | None = None):
        self.txt.setText(text)
        self._color = QColor(color)
        # Keep the small color swatch look consistent with theme by using empty-text button rule when possible
        self.btn_color.setText("Pick Color")
        self.btn_color.setStyleSheet(f"background-color: {color.name()}; color: {'white' if color.lightness() < 128 else 'black'};")
        if font_family:
            try:
                self.cmb_font.setCurrentText(font_family)
            except Exception:
                pass
        self.spn_size.setValue(font_size)
        self._x = x
        self._y = y
        self.chk_bold.setChecked(bold)
        # Map x position to alignment combo
        if x <= 0.33:
            self.cmb_align.setCurrentText("Left")
        elif x >= 0.66:
            self.cmb_align.setCurrentText("Right")
        else:
            self.cmb_align.setCurrentText("Center")
        self.emit_values()

    def _on_alignment_changed(self, idx: int):
        text = self.cmb_align.itemText(idx)
        if text == "Left":
            self._x = 0.1
        elif text == "Center":
            self._x = 0.5
        else:
            self._x = 0.9
        self.emit_values()

    def pick_color(self):
        c = QColorDialog.getColor(self._color, self, "Pick Text Color")
        if c.isValid():
            self._color = c
            self.btn_color.setStyleSheet(f"background-color: {c.name()}; color: {'white' if c.lightness() < 128 else 'black'};")
            self.emit_values()

    def emit_values(self):
        font_family = self.cmb_font.currentFont().family()
        self.valuesChanged.emit(
            self.txt.text(), self._color, font_family, self.spn_size.value(), self._x, self._y, self.chk_bold.isChecked()
        )
