from __future__ import annotations
from typing import Optional
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import QWidget

from src.effect_base import Effect, DrawContext
from src.plugins.text.ui import TextSettingsWidget


class TextOverlayEffect(Effect):
    def __init__(self):
        super().__init__()
        self.text = "Your Text"
        self.color = QColor(255, 255, 255)
        self.font_family = "Sans Serif"
        self.font_size = 48
        self.x = 0.5
        self.y = 0.85
        self.bold = False

    def name(self) -> str:
        return "Text Overlay"

    def create_settings_widget(self, parent: Optional[Widget] = None) -> QWidget:  # type: ignore[name-defined]
        w = TextSettingsWidget(parent)
        w.set_values(self.text, self.color, self.font_size, self.x, self.y, self.bold, self.font_family)
        w.valuesChanged.connect(self.on_values_changed)
        return w

    # new signature: text, color, font_family, font_size, x, y, bold
    def on_values_changed(self, text: str, color: QColor, font_family: str, font_size: int, x: float, y: float, bold: bool):
        self.text = text
        self.color = color
        self.font_family = font_family or self.font_family
        self.font_size = font_size
        self.x = x
        self.y = y
        self.bold = bold
        self.changed.emit()

    def draw(self, painter: QPainter, rect: QRectF, t: float, ctx: DrawContext):
        painter.save()
        painter.setPen(self.color)
        font = QFont(self.font_family)
        font.setPointSize(self.font_size)
        font.setBold(self.bold)
        painter.setFont(font)
        # Position in normalized coordinates
        x = rect.left() + self.x * rect.width()
        y = rect.top() + self.y * rect.height()
        painter.drawText(int(x), int(y), self.text)
        painter.restore()


def create_effect() -> Effect:
    return TextOverlayEffect()
