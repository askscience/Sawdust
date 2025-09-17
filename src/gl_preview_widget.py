from __future__ import annotations
from typing import Callable, List, Optional
import numpy as np
from PySide6.QtCore import QTimer, QRectF
from PySide6.QtGui import QPainter, QImage
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from .effect_base import Effect, DrawContext


class GLPreviewWidget(QOpenGLWidget):
    """
    Drop-in replacement for PreviewWidget that renders into an OpenGL surface.
    All effects are still drawn with QPainter so visuals stay identical, but
    QPainter operates on the OpenGL paint device which leverages GPU paths
    when possible. If the OpenGL context cannot be created, MainWindow will
    fall back to the CPU PreviewWidget automatically.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._image: Optional[QImage] = None
        self._effects: List[Effect] = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(33)  # ~30 FPS
        self._time_provider: Optional[Callable[[], float]] = None
        self._envelope = np.zeros(1, dtype=np.float32)
        self._env_fps = 100.0
        self._duration = 0.0
        self._bands = None
        self._bands_fps = None
        # Track if any effect used GL in last frame
        self._used_gl_last_frame = False
        self._last_reported_kind: Optional[str] = None
        # Improve rendering quality
        self.setUpdateBehavior(QOpenGLWidget.PartialUpdate)
        # Composition aspect ratio (default 16:9)
        self._aspect_ratio: float = 16.0 / 9.0
        # Image size properties (None means use original size)
        self._image_width: Optional[float] = None
        self._image_height: Optional[float] = None
        # Image position properties (offset from center)
        self._image_x_offset: float = 0.0
        self._image_y_offset: float = 0.0

    def renderer_kind(self) -> str:
        return "GPU(GL)" if self._used_gl_last_frame else "CPU"

    def set_time_provider(self, provider: Callable[[], float]):
        self._time_provider = provider

    def set_image_path(self, path: str):
        img = QImage(path)
        if img.isNull():
            self._image = None
        else:
            self._image = img
        self.update()

    def set_effects(self, effects: List[Effect]):
        for e in self._effects:
            try:
                e.changed.disconnect(self.update)
            except Exception:
                pass
        self._effects = effects
        for e in self._effects:
            e.changed.connect(self.update)
        # If the GL context already exists, give effects their GL init and current size
        try:
            ctx = self.context()
            if ctx is not None and ctx.isValid():
                gl = ctx.functions()
                w, h = max(1, self.width()), max(1, self.height())
                for e in self._effects:
                    try:
                        if hasattr(e, 'initialize_gl'):
                            e.initialize_gl(gl)
                        if hasattr(e, 'resize_gl'):
                            e.resize_gl(w, h)
                    except Exception:
                        pass
        except Exception:
            pass
        self.update()

    def set_envelope(self, envelope: np.ndarray, env_fps: float, duration: float):
        self._envelope = envelope.astype(np.float32, copy=False)
        self._env_fps = float(env_fps)
        self._duration = float(duration)
        self.update()

    def set_bands(self, bands: np.ndarray, bands_fps: float):
        self._bands = bands
        self._bands_fps = float(bands_fps)
        self.update()

    def set_aspect(self, aspect: str | float):
        """Set the composition aspect ratio from a string or float."""
        ratio_map = {
            'widescreen': 16.0 / 9.0,
            'vertical': 9.0 / 16.0,
            'square': 1.0,
        }
        if isinstance(aspect, str):
            r = ratio_map.get(aspect.lower())
            if r is None:
                print(f"Warning: Unknown aspect ratio '{aspect}', using default 16:9")
                r = 16.0 / 9.0
            self._aspect_ratio = float(r)
        else:
            try:
                r = float(aspect)
                if r > 0:
                    self._aspect_ratio = r
                else:
                    print(f"Warning: Invalid aspect ratio {r}, using default 16:9")
                    self._aspect_ratio = 16.0 / 9.0
            except Exception:
                print(f"Warning: Cannot parse aspect ratio {aspect}, using default 16:9")
                self._aspect_ratio = 16.0 / 9.0
        # GL Preview aspect ratio set to: {self._aspect_ratio:.3f}
        self.update()

    def set_image_size(self, width: Optional[float] = None, height: Optional[float] = None):
        """Set custom image size. None values will use original image dimensions."""
        self._image_width = width
        self._image_height = height
        self.update()

    def set_image_position(self, x_offset: float = 0.0, y_offset: float = 0.0):
        """Set image position offset from center in pixels."""
        self._image_x_offset = float(x_offset)
        self._image_y_offset = float(y_offset)
        self.update()

    def get_image_size(self) -> tuple[Optional[float], Optional[float]]:
        """Get current image size settings."""
        return self._image_width, self._image_height

    def get_image_position(self) -> tuple[float, float]:
        """Get current image position offset."""
        return self._image_x_offset, self._image_y_offset

    def _fit_rect_ratio(self, outer_w: int, outer_h: int, ratio: float) -> QRectF:
        if outer_w <= 0 or outer_h <= 0 or ratio <= 0:
            return QRectF(0, 0, outer_w, outer_h)
        outer_r = outer_w / outer_h
        if ratio >= outer_r:
            dw = float(outer_w)
            dh = dw / ratio
            x = 0.0
            y = (outer_h - dh) / 2.0
            return QRectF(x, y, dw, dh)
        else:
            dh = float(outer_h)
            dw = dh * ratio
            x = (outer_w - dw) / 2.0
            y = 0.0
            return QRectF(x, y, dw, dh)

    def _fit_into_rect(self, inner_w: int, inner_h: int, outer: QRectF) -> QRectF:
        if inner_w <= 0 or inner_h <= 0 or outer.width() <= 0 or outer.height() <= 0:
            return QRectF(outer)
        inner_r = inner_w / inner_h
        outer_r = outer.width() / outer.height()
        if inner_r >= outer_r:
            dw = float(outer.width())
            dh = dw / inner_r
            x = float(outer.x())
            y = float(outer.y()) + (outer.height() - dh) / 2.0
            return QRectF(x, y, dw, dh)
        else:
            dh = float(outer.height())
            dw = dh * inner_r
            x = float(outer.x()) + (outer.width() - dw) / 2.0
            y = float(outer.y())
            return QRectF(x, y, dw, dh)

    # QOpenGLWidget entry point
    def paintGL(self):
        widget_rect = self.rect()
        prev_kind = self.renderer_kind()
        self._used_gl_last_frame = False
        # Current time
        t = 0.0
        if self._time_provider is not None:
            t = float(self._time_provider())
        ctx = DrawContext(self._envelope, self._env_fps, self._duration, self._bands, self._bands_fps)

        # First draw background image with QPainter into composition rect
        painter = QPainter(self)
        # Fill letterbox/pillarbox bars
        painter.fillRect(widget_rect, 0xFF000000)
        comp_rect = self._fit_rect_ratio(widget_rect.width(), widget_rect.height(), self._aspect_ratio)
        # GL Widget rect: {widget_rect.width()}x{widget_rect.height()}, Comp rect: {comp_rect.width():.1f}x{comp_rect.height():.1f} at ({comp_rect.x():.1f}, {comp_rect.y():.1f})
        
        if self._image is not None:
            # Determine image dimensions to use
            img_width = self._image_width if self._image_width is not None else self._image.width()
            img_height = self._image_height if self._image_height is not None else self._image.height()
            
            # Calculate fitted rectangle based on custom or original dimensions
            fitted_img = self._fit_into_rect(int(img_width), int(img_height), QRectF(comp_rect))
            
            # Apply position offset
            fitted_img.translate(self._image_x_offset, self._image_y_offset)
            
            # GL Image size: {img_width}x{img_height} (custom: {self._image_width is not None or self._image_height is not None}), Fitted rect: {fitted_img.width():.1f}x{fitted_img.height():.1f} at ({fitted_img.x():.1f}, {fitted_img.y():.1f})
            painter.drawImage(fitted_img, self._image)

        # Switch to native GL for GL-capable effects
        painter.beginNativePainting()
        glf = self.context().functions() if self.context() else None
        if glf is not None:
            try:
                # Enable blending for alpha
                # GL_BLEND=0x0BE2, GL_SRC_ALPHA=0x0302, GL_ONE_MINUS_SRC_ALPHA=0x0303
                glf.glEnable(0x0BE2)
                glf.glBlendFunc(0x0302, 0x0303)
                # Enable program-controlled point size where supported: GL_PROGRAM_POINT_SIZE=0x8642
                glf.glEnable(0x8642)
                # Optional: enable GL_POINT_SPRITE for legacy drivers (0x8861)
                glf.glEnable(0x8861)
            except Exception:
                pass

        gl_errors_fallback: List[Effect] = []
        for eff in self._effects:
            if eff.is_enabled() and hasattr(eff, 'has_gl') and eff.has_gl():
                try:
                    ok = eff.draw_gl(glf, QRectF(comp_rect), t, ctx)
                    if ok:
                        self._used_gl_last_frame = True
                    else:
                        gl_errors_fallback.append(eff)
                except Exception:
                    gl_errors_fallback.append(eff)

        # Back to QPainter for CPU-only effects and any GL errors (fallback)
        painter.endNativePainting()
        # Clip CPU rendering to the composition rectangle so content doesn't spill outside
        painter.save()
        painter.setClipRect(comp_rect)
        for eff in self._effects:
            if eff.is_enabled():
                use_cpu = (not hasattr(eff, 'has_gl') or not eff.has_gl()) or (eff in gl_errors_fallback)
                if use_cpu:
                    try:
                        eff.draw(painter, QRectF(comp_rect), t, ctx)
                    except Exception:
                        pass
        painter.restore()
        painter.end()

        # Print renderer kind transition once
        new_kind = self.renderer_kind()
        if new_kind != prev_kind or self._last_reported_kind is None:
            self._last_reported_kind = new_kind
            try:
                print(f"Preview renderer: {new_kind}")
            except Exception:
                pass