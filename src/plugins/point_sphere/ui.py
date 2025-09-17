from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSpinBox, QDoubleSpinBox,
    QPushButton, QColorDialog, QCheckBox
)


class PointSphereSettingsWidget(QWidget):
    valuesChanged = Signal(
        QColor, int, int, float, float, float, float, float, bool, int, int, bool, QColor, float
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        # Points controls
        row_points = QHBoxLayout()
        row_points.addWidget(QLabel("Points"))
        self.spn_points = QSpinBox()
        self.spn_points.setRange(100, 15000)
        self.spn_points.setSingleStep(100)
        row_points.addWidget(self.spn_points)

        row_points.addWidget(QLabel("Size"))
        self.spn_point_size = QSpinBox()
        self.spn_point_size.setRange(1, 6)
        row_points.addWidget(self.spn_point_size)
        layout.addLayout(row_points)

        # Radius and spin
        row_geo = QHBoxLayout()
        row_geo.addWidget(QLabel("Radius"))
        self.spn_radius = QDoubleSpinBox()
        self.spn_radius.setRange(0.1, 0.9)
        self.spn_radius.setSingleStep(0.01)
        row_geo.addWidget(self.spn_radius)

        row_geo.addWidget(QLabel("Spin"))
        self.spn_spin = QDoubleSpinBox()
        self.spn_spin.setRange(0.0, 2.0)
        self.spn_spin.setSingleStep(0.01)
        row_geo.addWidget(self.spn_spin)
        layout.addLayout(row_geo)

        # Reactivity
        row_react = QHBoxLayout()
        row_react.addWidget(QLabel("Bass"))
        self.spn_bass = QDoubleSpinBox()
        self.spn_bass.setRange(0.0, 1.0)
        self.spn_bass.setSingleStep(0.01)
        row_react.addWidget(self.spn_bass)

        row_react.addWidget(QLabel("Mid"))
        self.spn_mid = QDoubleSpinBox()
        self.spn_mid.setRange(0.0, 1.0)
        self.spn_mid.setSingleStep(0.01)
        row_react.addWidget(self.spn_mid)

        row_react.addWidget(QLabel("High"))
        self.spn_high = QDoubleSpinBox()
        self.spn_high.setRange(0.0, 1.0)
        self.spn_high.setSingleStep(0.01)
        row_react.addWidget(self.spn_high)
        layout.addLayout(row_react)

        # Point color
        row_color = QHBoxLayout()
        self.btn_point_color = QPushButton("Point Color")
        row_color.addWidget(self.btn_point_color)
        layout.addLayout(row_color)

        # Connections
        row_conn1 = QHBoxLayout()
        self.chk_conn = QCheckBox("Connections")
        row_conn1.addWidget(self.chk_conn)
        row_conn1.addWidget(QLabel("Count"))
        self.spn_conn_count = QSpinBox()
        self.spn_conn_count.setRange(0, 2000)
        row_conn1.addWidget(self.spn_conn_count)
        layout.addLayout(row_conn1)

        row_conn2 = QHBoxLayout()
        row_conn2.addWidget(QLabel("Line Width"))
        self.spn_line_width = QSpinBox()
        self.spn_line_width.setRange(1, 6)
        row_conn2.addWidget(self.spn_line_width)

        self.chk_line_same = QCheckBox("Lines use point color")
        row_conn2.addWidget(self.chk_line_same)

        self.btn_line_color = QPushButton("Line Color")
        row_conn2.addWidget(self.btn_line_color)
        row_conn2.addWidget(QLabel("Shuffle/s"))
        self.spn_shuffle = QDoubleSpinBox()
        self.spn_shuffle.setRange(0.0, 20.0)
        self.spn_shuffle.setSingleStep(0.1)
        row_conn2.addWidget(self.spn_shuffle)
        layout.addLayout(row_conn2)

        layout.addStretch(1)

        # Defaults
        self._point_color = QColor(150, 170, 255)
        self._line_color = QColor(150, 170, 255)
        self.set_values(
            point_color=self._point_color,
            point_size=1,
            point_count=2000,
            radius=0.38,
            spin=0.35,
            bass=0.20,
            mid=0.12,
            high=0.08,
            conn_enabled=False,
            conn_count=300,
            line_width=1,
            line_same=True,
            line_color=self._line_color,
            shuffle=2.0,
        )

        # Wire events
        self.btn_point_color.clicked.connect(self._pick_point_color)
        self.btn_line_color.clicked.connect(self._pick_line_color)
        self.chk_line_same.stateChanged.connect(self._update_line_color_enabled)
        for w in [self.spn_points, self.spn_point_size, self.spn_radius, self.spn_spin,
                  self.spn_bass, self.spn_mid, self.spn_high,
                  self.chk_conn, self.spn_conn_count, self.spn_line_width, self.spn_shuffle, self.chk_line_same]:
            if hasattr(w, 'valueChanged'):
                w.valueChanged.connect(self.emit_values)
            elif hasattr(w, 'stateChanged'):
                w.stateChanged.connect(self.emit_values)

        self._update_line_color_enabled()

    def _update_line_color_enabled(self):
        use_same = self.chk_line_same.isChecked()
        self.btn_line_color.setEnabled(not use_same)

    def _pick_point_color(self):
        c = QColorDialog.getColor(self._point_color, self, "Pick Point Color")
        if c.isValid():
            self._point_color = c
            if self.chk_line_same.isChecked():
                self._line_color = c
            self.emit_values()

    def _pick_line_color(self):
        c = QColorDialog.getColor(self._line_color, self, "Pick Line Color")
        if c.isValid():
            self._line_color = c
            self.emit_values()

    def set_values(self, *, point_color: QColor, point_size: int, point_count: int, radius: float, spin: float,
                   bass: float, mid: float, high: float, conn_enabled: bool, conn_count: int, line_width: int,
                   line_same: bool, line_color: QColor, shuffle: float):
        self._point_color = point_color
        self._line_color = line_color
        self.spn_points.setValue(point_count)
        self.spn_point_size.setValue(point_size)
        self.spn_radius.setValue(radius)
        self.spn_spin.setValue(spin)
        self.spn_bass.setValue(bass)
        self.spn_mid.setValue(mid)
        self.spn_high.setValue(high)
        self.chk_conn.setChecked(conn_enabled)
        self.spn_conn_count.setValue(conn_count)
        self.spn_line_width.setValue(line_width)
        self.chk_line_same.setChecked(line_same)
        self.spn_shuffle.setValue(shuffle)
        self._update_line_color_enabled()
        self.emit_values()

    def emit_values(self):
        self.valuesChanged.emit(
            self._point_color,
            self.spn_point_size.value(),
            self.spn_points.value(),
            self.spn_radius.value(),
            self.spn_spin.value(),
            self.spn_bass.value(),
            self.spn_mid.value(),
            self.spn_high.value(),
            self.chk_conn.isChecked(),
            self.spn_conn_count.value(),
            self.spn_line_width.value(),
            self.chk_line_same.isChecked(),
            self._line_color,
            self.spn_shuffle.value(),
        )