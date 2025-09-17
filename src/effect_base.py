from __future__ import annotations
from typing import Optional
from PySide6.QtCore import QObject, Signal, QRectF
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

class DrawContext:
    def __init__(self, envelope, env_fps: float, duration: float, bands=None, bands_fps: Optional[float]=None):
        self.envelope = envelope  # numpy array (mono, values in [0,1]) at env_fps
        self.env_fps = env_fps
        self.duration = duration
        # Optional frequency bands energy array of shape (N, 3): [bass, mid, high] normalized to [0,1]
        self.bands = bands
        # fps for bands sampling (defaults to env_fps if None)
        self.bands_fps = bands_fps if bands_fps is not None else env_fps

class Effect(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._enabled = True

    def name(self) -> str:
        return self.__class__.__name__

    def create_settings_widget(self, parent: Optional[QWidget] = None) -> QWidget:
        # Default empty settings
        from PySide6.QtWidgets import QLabel
        w = QLabel("No settings", parent)
        return w

    def set_enabled(self, enabled: bool):
        if self._enabled != enabled:
            self._enabled = enabled
            self.changed.emit()

    def is_enabled(self) -> bool:
        return self._enabled

    def draw(self, painter: QPainter, rect: QRectF, t: float, ctx: DrawContext):
        raise NotImplementedError

    # Optional OpenGL-accelerated path. Subclasses may override these.
    # Default implementations keep CPU rendering behavior.
    def has_gl(self) -> bool:
        return False

    def initialize_gl(self, gl_funcs):
        pass

    def resize_gl(self, w: int, h: int):
        pass

    def draw_gl(self, gl_funcs, rect: QRectF, t: float, ctx: DrawContext):
        # If not overridden, subclasses remain CPU-only.
        return False
