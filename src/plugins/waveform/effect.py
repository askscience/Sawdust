from __future__ import annotations
from typing import Optional
import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient
from PySide6.QtWidgets import QWidget

from src.effect_base import Effect, DrawContext
from src.plugins.waveform.ui import WaveformSettingsWidget


class WaveformEffect(Effect):
    def __init__(self):
        super().__init__()
        self.style = 'bars'  # 'bars' or 'line'
        self.color = QColor(76, 175, 255)
        self.accent = QColor(0, 230, 118)
        self.bar_count = 64
        self.thickness = 3
        self.height_factor = 0.4  # fraction of rect height

    def name(self) -> str:
        return "Waveform"

    def create_settings_widget(self, parent: Optional[QWidget] = None) -> QWidget:
        w = WaveformSettingsWidget(parent)
        w.set_values(self.style, self.color, self.accent, self.bar_count, self.thickness, self.height_factor)
        w.valuesChanged.connect(self.on_values_changed)
        return w

    def on_values_changed(self, style, color: QColor, accent: QColor, bar_count: int, thickness: int, height_factor: float):
        self.style = style
        self.color = color
        self.accent = accent
        self.bar_count = bar_count
        self.thickness = thickness
        self.height_factor = height_factor
        self.changed.emit()

    def draw(self, painter: QPainter, rect: QRectF, t: float, ctx: DrawContext):
        if ctx.envelope is None or ctx.envelope.size == 0:
            return
        env = ctx.envelope
        env_fps = ctx.env_fps
        idx = int(max(0, min(len(env) - 1, round(t * env_fps))))
        # Determine drawing area
        h = rect.height() * self.height_factor
        center_y = rect.center().y()
        top = center_y - h / 2
        bottom = center_y + h / 2
        left = rect.left() + 20
        right = rect.right() - 20

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        if self.style == 'bars':
            bars = max(4, int(self.bar_count))
            bar_w = max(1.0, (right - left) / bars * 0.6)
            gap = ((right - left) / bars) - bar_w
            # Build a small window of envelope around current time to vary bars
            win = env[max(0, idx - bars // 2): idx - bars // 2 + bars]
            if len(win) < bars:
                pad = np.zeros(bars - len(win), dtype=env.dtype)
                win = np.concatenate([win, pad])
            # Normalize
            m = max(1e-4, float(win.max()))
            vals = (win / m)
            # Gradient for modern look
            grad = QLinearGradient(rect.left(), top, rect.left(), bottom)
            grad.setColorAt(0.0, self.accent)
            grad.setColorAt(1.0, self.color)
            painter.setBrush(QBrush(grad))
            painter.setPen(Qt.NoPen)
            x = left
            for v in vals:
                bh = float(v) * h
                y = center_y - bh / 2
                painter.drawRoundedRect(x, y, bar_w, bh, 3, 3)
                x += bar_w + gap
        else:
            # line style: draw a smoothed polyline over a time window (e.g., last 3 seconds)
            seconds = 3.0
            span = int(seconds * env_fps)
            start = max(0, idx - span)
            seg = env[start: idx + 1]
            if seg.size < 2:
                painter.restore()
                return
            # Normalize
            m = max(1e-4, float(seg.max()))
            vals = (seg / m)
            # Coordinates
            W = right - left
            xs = np.linspace(left, right, num=len(vals))
            ys = center_y - (vals * (h / 2))
            pen = QPen(self.color, max(1, self.thickness))
            painter.setPen(pen)
            for i in range(1, len(xs)):
                painter.drawLine(float(xs[i-1]), float(ys[i-1]), float(xs[i]), float(ys[i]))
        painter.restore()


def create_effect() -> Effect:
    return WaveformEffect()
