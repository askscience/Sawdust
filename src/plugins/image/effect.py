from __future__ import annotations
from typing import Optional
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainter, QImage, QPixmap, QTransform
from PySide6.QtWidgets import QWidget
import os

# Use application package imports to avoid duplicate module identities
from src.effect_base import Effect, DrawContext
from src.plugins.image.ui import ImageSettingsWidget


class ImageEffect(Effect):
    def __init__(self):
        super().__init__()
        self._image: Optional[QImage] = None
        self._pixmap: Optional[QPixmap] = None
        self._image_path: str = ""
        
        # Image properties
        self._width: Optional[float] = None  # None means use original width
        self._height: Optional[float] = None  # None means use original height
        self._x_offset: float = 0.0  # X position offset from center
        self._y_offset: float = 0.0  # Y position offset from center
        self._scale: float = 1.0  # Scale multiplier
        self._opacity: float = 1.0  # Opacity (0.0 to 1.0)
        self._rotation: float = 0.0  # Rotation in degrees
        
        # Aspect ratio preservation
        self._preserve_aspect: bool = True
        
        # Original image dimensions (cached)
        self._original_width: int = 0
        self._original_height: int = 0

    def name(self) -> str:
        return "Image"

    def create_settings_widget(self, parent: Optional[QWidget] = None) -> QWidget:
        """Create the settings widget for this effect"""
        widget = ImageSettingsWidget(parent)
        
        # Set current values
        widget.set_values(
            image_path=self._image_path,
            width=self._width,
            height=self._height,
            x_offset=self._x_offset,
            y_offset=self._y_offset,
            scale=self._scale,
            opacity=self._opacity,
            rotation=self._rotation,
            preserve_aspect=self._preserve_aspect
        )
        
        # Connect to value changes
        widget.valuesChanged.connect(self.on_values_changed)
        
        return widget

    def on_values_changed(self, *args, **kwargs):
        """Handle changes from the settings widget - supports both dict and individual parameters"""
        # Handle dictionary-style call (from main window)
        if len(args) == 1 and isinstance(args[0], dict):
            params = args[0]
            image_path = params.get('image_path', self._image_path)
            width = params.get('width', self._width)
            height = params.get('height', self._height)
            x_offset = params.get('x_offset', self._x_offset)
            y_offset = params.get('y_offset', self._y_offset)
            scale = params.get('scale', self._scale)
            opacity = params.get('opacity', self._opacity)
            rotation = params.get('rotation', self._rotation)
            preserve_aspect = params.get('preserve_aspect', self._preserve_aspect)
        # Handle individual parameter call (from UI widget)
        elif len(args) == 9:
            image_path, width, height, x_offset, y_offset, scale, opacity, rotation, preserve_aspect = args
        # Handle keyword arguments
        else:
            image_path = kwargs.get('image_path', self._image_path)
            width = kwargs.get('width', self._width)
            height = kwargs.get('height', self._height)
            x_offset = kwargs.get('x_offset', self._x_offset)
            y_offset = kwargs.get('y_offset', self._y_offset)
            scale = kwargs.get('scale', self._scale)
            opacity = kwargs.get('opacity', self._opacity)
            rotation = kwargs.get('rotation', self._rotation)
            preserve_aspect = kwargs.get('preserve_aspect', self._preserve_aspect)
        
        # Load new image if path changed
        if image_path != self._image_path:
            self._load_image(image_path)
        
        # Update properties
        self._width = width
        self._height = height
        self._x_offset = float(x_offset)
        self._y_offset = float(y_offset)
        self._scale = float(scale)
        self._opacity = float(opacity)
        self._rotation = float(rotation)
        self._preserve_aspect = preserve_aspect
        
        # Emit change signal to trigger redraw
        self.changed.emit()

    def _load_image(self, image_path: str):
        """Load an image from the given path"""
        self._image_path = image_path
        self._image = None
        self._pixmap = None
        self._original_width = 0
        self._original_height = 0
        
        if image_path and os.path.exists(image_path):
            try:
                # Load as QImage first
                image = QImage(image_path)
                if not image.isNull():
                    self._image = image
                    self._pixmap = QPixmap.fromImage(image)
                    self._original_width = image.width()
                    self._original_height = image.height()
                    print(f"Loaded image: {image_path} ({self._original_width}x{self._original_height})")
                else:
                    print(f"Failed to load image: {image_path}")
            except Exception as e:
                print(f"Error loading image {image_path}: {e}")

    def set_image_path(self, path: str):
        """Set the image path directly (used by main window)"""
        self._load_image(path)
        self.changed.emit()

    def get_image_path(self) -> str:
        """Get the current image path"""
        return self._image_path

    def has_image(self) -> bool:
        """Check if an image is loaded"""
        return self._image is not None and not self._image.isNull()

    def draw(self, painter: QPainter, rect: QRectF, t: float, ctx: DrawContext):
        """Draw the image effect"""
        if not self.has_image() or not self._enabled:
            return

        painter.save()
        
        try:
            # Set opacity
            painter.setOpacity(self._opacity)
            
            # Calculate image dimensions
            if self._width is not None and self._height is not None:
                # Both dimensions specified
                img_width = self._width
                img_height = self._height
            elif self._width is not None:
                # Only width specified
                img_width = self._width
                if self._preserve_aspect and self._original_height > 0:
                    img_height = img_width * (self._original_height / self._original_width)
                else:
                    img_height = self._original_height
            elif self._height is not None:
                # Only height specified
                img_height = self._height
                if self._preserve_aspect and self._original_width > 0:
                    img_width = img_height * (self._original_width / self._original_height)
                else:
                    img_width = self._original_width
            else:
                # Use original dimensions
                img_width = self._original_width
                img_height = self._original_height
            
            # Apply scale
            img_width *= self._scale
            img_height *= self._scale
            
            # Calculate position (center + offset)
            center_x = rect.center().x() + self._x_offset
            center_y = rect.center().y() + self._y_offset
            
            # Create target rectangle
            target_rect = QRectF(
                center_x - img_width / 2,
                center_y - img_height / 2,
                img_width,
                img_height
            )
            
            # Apply rotation if needed
            if self._rotation != 0.0:
                transform = QTransform()
                transform.translate(center_x, center_y)
                transform.rotate(self._rotation)
                transform.translate(-center_x, -center_y)
                painter.setTransform(transform, True)
            
            # Draw the image
            if self._pixmap:
                painter.drawPixmap(target_rect, self._pixmap, self._pixmap.rect())
            else:
                painter.drawImage(target_rect, self._image)
                
        except Exception as e:
            print(f"Error drawing image: {e}")
        finally:
            painter.restore()

    # OpenGL support (optional, for future enhancement)
    def has_gl(self) -> bool:
        """Check if OpenGL rendering is supported"""
        return False  # For now, use CPU rendering

    def initialize_gl(self, gl_funcs):
        """Initialize OpenGL resources"""
        pass

    def resize_gl(self, w: int, h: int):
        """Handle OpenGL resize"""
        pass

    def draw_gl(self, t: float, env: list[float], audio_fps: int, w: int, h: int):
        # This effect is not implemented for GL yet
        pass

def create_effect():
    return ImageEffect()