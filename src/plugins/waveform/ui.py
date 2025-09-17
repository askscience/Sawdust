from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton, QColorDialog, QSpinBox, QDoubleSpinBox


class WaveformSettingsWidget(QWidget):
    valuesChanged = Signal(str, QColor, QColor, int, int, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        # Style
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Style"))
        self.cmb_style = QComboBox()
        self.cmb_style.addItems(["bars", "line"])
        row1.addWidget(self.cmb_style)
        layout.addLayout(row1)

        # Colors
        row2 = QHBoxLayout()
        self.btn_color = QPushButton("Main Color")
        self.btn_accent = QPushButton("Accent Color")
        row2.addWidget(self.btn_color)
        row2.addWidget(self.btn_accent)
        layout.addLayout(row2)

        # Bar count and thickness
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("Bars"))
        self.spn_bars = QSpinBox()
        self.spn_bars.setRange(4, 256)
        row3.addWidget(self.spn_bars)
        row3.addWidget(QLabel("Thickness"))
        self.spn_thick = QSpinBox()
        self.spn_thick.setRange(1, 20)
        row3.addWidget(self.spn_thick)
        layout.addLayout(row3)

        # Height factor
        row4 = QHBoxLayout()
        row4.addWidget(QLabel("Height"))
        self.spn_height = QDoubleSpinBox()
        self.spn_height.setRange(0.1, 1.0)
        self.spn_height.setSingleStep(0.05)
        row4.addWidget(self.spn_height)
        layout.addLayout(row4)

        layout.addStretch(1)

        self.cmb_style.currentTextChanged.connect(self.emit_values)
        self.btn_color.clicked.connect(self.pick_color)
        self.btn_accent.clicked.connect(self.pick_accent)
        self.spn_bars.valueChanged.connect(self.emit_values)
        self.spn_thick.valueChanged.connect(self.emit_values)
        self.spn_height.valueChanged.connect(self.emit_values)

        self._color = QColor(76, 175, 255)
        self._accent = QColor(0, 230, 118)

    def set_values(self, style: str, color: QColor, accent: QColor, bars: int, thick: int, height: float):
        self.cmb_style.setCurrentText(style)
        self._color = QColor(color)
        self._accent = QColor(accent)
        self.spn_bars.setValue(bars)
        self.spn_thick.setValue(thick)
        self.spn_height.setValue(height)
        self.emit_values()

    def pick_color(self):
        c = QColorDialog.getColor(self._color, self, "Pick Main Color")
        if c.isValid():
            self._color = c
            self.emit_values()

    def pick_accent(self):
        c = QColorDialog.getColor(self._accent, self, "Pick Accent Color")
        if c.isValid():
            self._accent = c
            self.emit_values()

    def emit_values(self):
        self.valuesChanged.emit(
            self.cmb_style.currentText(), self._color, self._accent,
            self.spn_bars.value(), self.spn_thick.value(), self.spn_height.value()
        )
