from __future__ import annotations
from typing import Optional
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QDoubleSpinBox, QSpinBox, QSlider, QFileDialog, QLineEdit,
    QCheckBox, QFrame, QSizePolicy
)


class ImageSettingsWidget(QWidget):
    # Signal: image_path, width, height, x_offset, y_offset, scale, opacity, rotation, preserve_aspect
    valuesChanged = Signal(str, object, object, float, float, float, float, float, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._image_path = ""
        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """Set up the user interface with row-based layout to avoid overlap and match other plugins"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        label_w = 80

        # Row: Image selector
        row_file = QHBoxLayout()
        lbl_file = QLabel("Image")
        lbl_file.setMinimumWidth(label_w)
        lbl_file.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_file.addWidget(lbl_file)

        self.txt_path = QLineEdit()
        self.txt_path.setPlaceholderText("No image selected")
        self.txt_path.setReadOnly(True)
        self.txt_path.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        row_file.addWidget(self.txt_path, 1)

        self.btn_browse = QPushButton("Browse…")
        self.btn_browse.setMinimumWidth(80)
        row_file.addWidget(self.btn_browse)
        layout.addLayout(row_file)

        # Separator
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.HLine)
        sep1.setFrameShadow(QFrame.Sunken)
        layout.addWidget(sep1)

        # Row: Preserve aspect ratio
        row_aspect = QHBoxLayout()
        spacer = QLabel("")
        spacer.setMinimumWidth(label_w)
        row_aspect.addWidget(spacer)
        self.chk_preserve_aspect = QCheckBox("Preserve aspect ratio")
        self.chk_preserve_aspect.setChecked(True)
        row_aspect.addWidget(self.chk_preserve_aspect)
        row_aspect.addStretch(1)
        layout.addLayout(row_aspect)

        # Row: Width
        row_w = QHBoxLayout()
        lbl_w = QLabel("Width")
        lbl_w.setMinimumWidth(label_w)
        lbl_w.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_w.addWidget(lbl_w)
        self.spn_width = QSpinBox()
        self.spn_width.setRange(0, 9999)
        self.spn_width.setSpecialValueText("Auto")
        self.spn_width.setValue(0)
        self.spn_width.setSuffix(" px")
        row_w.addWidget(self.spn_width)
        layout.addLayout(row_w)

        # Row: Height
        row_h = QHBoxLayout()
        lbl_h = QLabel("Height")
        lbl_h.setMinimumWidth(label_w)
        lbl_h.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_h.addWidget(lbl_h)
        self.spn_height = QSpinBox()
        self.spn_height.setRange(0, 9999)
        self.spn_height.setSpecialValueText("Auto")
        self.spn_height.setValue(0)
        self.spn_height.setSuffix(" px")
        row_h.addWidget(self.spn_height)
        layout.addLayout(row_h)

        # Row: Scale
        row_scale = QHBoxLayout()
        lbl_scale = QLabel("Scale")
        lbl_scale.setMinimumWidth(label_w)
        lbl_scale.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_scale.addWidget(lbl_scale)
        self.spn_scale = QDoubleSpinBox()
        self.spn_scale.setRange(0.01, 10.0)
        self.spn_scale.setSingleStep(0.1)
        self.spn_scale.setValue(1.0)
        self.spn_scale.setDecimals(2)
        self.spn_scale.setSuffix("x")
        row_scale.addWidget(self.spn_scale)
        layout.addLayout(row_scale)

        # Separator
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        sep2.setFrameShadow(QFrame.Sunken)
        layout.addWidget(sep2)

        # Row: X position
        row_x = QHBoxLayout()
        lbl_x = QLabel("X")
        lbl_x.setMinimumWidth(label_w)
        lbl_x.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_x.addWidget(lbl_x)
        self.spn_x = QDoubleSpinBox()
        self.spn_x.setRange(-9999.0, 9999.0)
        self.spn_x.setSingleStep(1.0)
        self.spn_x.setValue(0.0)
        self.spn_x.setSuffix(" px")
        row_x.addWidget(self.spn_x)
        layout.addLayout(row_x)

        # Row: Y position
        row_y = QHBoxLayout()
        lbl_y = QLabel("Y")
        lbl_y.setMinimumWidth(label_w)
        lbl_y.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_y.addWidget(lbl_y)
        self.spn_y = QDoubleSpinBox()
        self.spn_y.setRange(-9999.0, 9999.0)
        self.spn_y.setSingleStep(1.0)
        self.spn_y.setValue(0.0)
        self.spn_y.setSuffix(" px")
        row_y.addWidget(self.spn_y)
        layout.addLayout(row_y)

        # Row: Rotation
        row_rot = QHBoxLayout()
        lbl_rot = QLabel("Rotation")
        lbl_rot.setMinimumWidth(label_w)
        lbl_rot.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_rot.addWidget(lbl_rot)
        self.spn_rotation = QDoubleSpinBox()
        self.spn_rotation.setRange(-360.0, 360.0)
        self.spn_rotation.setSingleStep(1.0)
        self.spn_rotation.setValue(0.0)
        self.spn_rotation.setSuffix("°")
        row_rot.addWidget(self.spn_rotation)
        layout.addLayout(row_rot)

        # Row: Opacity
        row_opacity = QHBoxLayout()
        lbl_opacity = QLabel("Opacity")
        lbl_opacity.setMinimumWidth(label_w)
        lbl_opacity.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row_opacity.addWidget(lbl_opacity)
        self.sld_opacity = QSlider(Qt.Horizontal)
        self.sld_opacity.setRange(0, 100)
        self.sld_opacity.setValue(100)
        row_opacity.addWidget(self.sld_opacity, 1)
        self.lbl_opacity = QLabel("100%")
        self.lbl_opacity.setMinimumWidth(40)
        self.lbl_opacity.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        row_opacity.addWidget(self.lbl_opacity)
        layout.addLayout(row_opacity)

        # Push everything to top
        layout.addStretch(1)

    def _connect_signals(self):
        """Connect all widget signals to the emit_values method"""
        self.btn_browse.clicked.connect(self.browse_image)
        self.chk_preserve_aspect.toggled.connect(self.emit_values)
        self.spn_width.valueChanged.connect(self.emit_values)
        self.spn_height.valueChanged.connect(self.emit_values)
        self.spn_scale.valueChanged.connect(self.emit_values)
        self.spn_x.valueChanged.connect(self.emit_values)
        self.spn_y.valueChanged.connect(self.emit_values)
        self.spn_rotation.valueChanged.connect(self.emit_values)
        self.sld_opacity.valueChanged.connect(self.on_opacity_changed)

    def browse_image(self):
        """Open file dialog to select an image"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image",
            "",
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif *.tiff *.webp *.svg)"
        )
        
        if file_path:
            self._image_path = file_path
            # Show just the filename in the text field
            filename = file_path.split('/')[-1] if '/' in file_path else file_path.split('\\')[-1]
            self.txt_path.setText(filename)
            self.emit_values()

    def on_opacity_changed(self, value: int):
        """Handle opacity slider changes"""
        self.lbl_opacity.setText(f"{value}%")
        self.emit_values()

    def set_values(self, *, image_path: str, width: Optional[float], height: Optional[float],
                   x_offset: float, y_offset: float, scale: float, opacity: float,
                   rotation: float = 0.0, preserve_aspect: bool = True):
        """Set all widget values (called when loading effect settings)"""
        # Block signals to prevent recursive updates
        self.blockSignals(True)
        
        try:
            # Image path
            self._image_path = image_path
            if image_path:
                filename = image_path.split('/')[-1] if '/' in image_path else image_path.split('\\')[-1]
                self.txt_path.setText(filename)
            else:
                self.txt_path.setText("")
            
            # Size settings
            self.chk_preserve_aspect.setChecked(preserve_aspect)
            self.spn_width.setValue(int(width) if width is not None else 0)
            self.spn_height.setValue(int(height) if height is not None else 0)
            self.spn_scale.setValue(scale)
            
            # Position settings
            self.spn_x.setValue(x_offset)
            self.spn_y.setValue(y_offset)
            self.spn_rotation.setValue(rotation)
            
            # Appearance settings
            opacity_percent = int(opacity * 100)
            self.sld_opacity.setValue(opacity_percent)
            self.lbl_opacity.setText(f"{opacity_percent}%")
            
        finally:
            self.blockSignals(False)

    def emit_values(self):
        """Emit the current values to the effect"""
        width = self.spn_width.value() if self.spn_width.value() > 0 else None
        height = self.spn_height.value() if self.spn_height.value() > 0 else None
        opacity = self.sld_opacity.value() / 100.0
        
        self.valuesChanged.emit(
            self._image_path,
            width,
            height,
            self.spn_x.value(),
            self.spn_y.value(),
            self.spn_scale.value(),
            opacity,
            self.spn_rotation.value(),
            self.chk_preserve_aspect.isChecked()
        )

    def get_image_path(self) -> str:
        """Get the current image path"""
        return self._image_path

    def set_image_path(self, path: str):
        """Set the image path directly"""
        self._image_path = path
        if path:
            filename = path.split('/')[-1] if '/' in path else path.split('\\')[-1]
            self.txt_path.setText(filename)
        else:
            self.txt_path.setText("")
        self.emit_values()