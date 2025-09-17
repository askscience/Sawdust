from __future__ import annotations
import os
import sys
from typing import List

from PySide6.QtCore import Qt, QUrl, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QFileDialog, QPushButton, QLabel, QVBoxLayout,
    QHBoxLayout, QListWidget, QListWidgetItem, QSplitter, QStackedWidget,
    QMessageBox, QComboBox, QMenu, QFrame, QGridLayout, QApplication, QScrollArea,
    QMenuBar
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

from .preview_widget import PreviewWidget
# from .gl_preview_widget import GLPreviewWidget  # lazy import below to avoid hard dependencyfrom .preview_widget import PreviewWidget
from .plugin_loader import load_effect_plugins, load_effect_factories
from .effect_base import Effect
from .audio_utils import compute_envelope
from .audio_utils import compute_simple_bands
from .render import render_video
from .project_manager import ProjectManager
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sawdust")
        self.resize(1400, 900)
        
        # Create menu bar first
        self.create_menu_bar()
        
        # Load and apply theme
        self.load_theme()

        self.audio_path: str | None = None
        self.image_path: str | None = None

        # Fallback playhead when QMediaPlayer backend is unavailable
        self._playhead_time = 0.0
        self._play_timer = QTimer(self)
        self._play_timer.setInterval(33)
        self._play_timer.timeout.connect(self._advance_playhead)
        # Fallback audio playback state (sounddevice)
        self._using_sd = False

        # Main layout with left sidebar and right area (center + bottom properties)
        main_splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(main_splitter)
        
        # Left sidebar (280px fixed width)
        left_sidebar = QWidget()
        left_sidebar.setFixedWidth(280)
        left_sidebar.setMinimumWidth(280)
        main_splitter.addWidget(left_sidebar)
        
        # Right area with vertical splitter for center preview and bottom properties
        right_area = QWidget()
        main_splitter.addWidget(right_area)
        
        # Vertical splitter for center preview and bottom properties
        vertical_splitter = QSplitter(Qt.Vertical)
        right_layout = QVBoxLayout(right_area)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(vertical_splitter)
        
        # Center preview area (expandable)
        center_widget = QWidget()
        vertical_splitter.addWidget(center_widget)
        
        # Bottom properties panel (fixed height)
        right_panel = QWidget()
        right_panel.setFixedHeight(250)
        right_panel.setMinimumHeight(250)
        vertical_splitter.addWidget(right_panel)
        
        # Set splitter proportions
        main_splitter.setStretchFactor(0, 0)  # Left sidebar - fixed
        main_splitter.setStretchFactor(1, 1)  # Right area - expandable
        
        vertical_splitter.setStretchFactor(0, 1)  # Center preview - expandable
        vertical_splitter.setStretchFactor(1, 0)  # Bottom properties - fixed

        # Setup left sidebar
        self.setup_left_sidebar(left_sidebar)
        
        # Setup center preview
        self.setup_center_preview(center_widget)
        
        # Now that both preview and aspect combo exist, wire them
        try:
            current_aspect = self.cmb_aspect.currentText()
            print(f"Setting initial aspect ratio to: {current_aspect}")
            self.preview.set_aspect(current_aspect)
            self.cmb_aspect.currentTextChanged.connect(self.preview.set_aspect)
            print(f"Connected aspect combo to preview widget: {type(self.preview).__name__}")
        except Exception as e:
            print(f"Failed to connect aspect ratio: {e}")
            pass
        
        # Setup right properties panel
        self.setup_right_panel(right_panel)

        # Media player for audio (gracefully handle missing backend)
        self.player: QMediaPlayer | None = None
        try:
            self.player = QMediaPlayer()
            self.audio_output = QAudioOutput()
            self.player.setAudioOutput(self.audio_output)
        except Exception:
            self.player = None

        # Connect signals
        self.btn_asset_image.clicked.connect(self.on_add_image_effect)
        self.btn_asset_sticker.clicked.connect(self.on_select_audio)  # Audio button
        self.btn_play.clicked.connect(self.on_play)
        self.btn_pause.clicked.connect(self.on_pause)
        self.btn_render.clicked.connect(self.on_render)
        self.btn_asset_text.clicked.connect(self.on_add_text_effect)
        self.btn_asset_shape.clicked.connect(lambda: QMessageBox.information(self, "Coming soon", "Shape asset is not implemented yet."))

        # Time provider for preview: always use fallback playhead so visuals advance regardless of backend
        self.preview.set_time_provider(lambda: self._playhead_time)

        # Load plugins as available factories; start with NO active effects
        plugins_dir = os.path.join(os.path.dirname(__file__), 'plugins')
        self.available_factories = load_effect_factories(plugins_dir)
        # Active effects list starts empty; user adds via "+ Add Effect"
        self.effects: List[Effect] = []
        self.preview.set_effects(self.effects)
        self.populate_effects_list()
        # Build the Add Effect menu from available factories
        try:
            self._rebuild_add_effect_menu()
        except Exception as e:
            print(f"Failed to build Add Effect menu: {e}")

        # Menu actions for convenience
        file_menu = self.menuBar().addMenu("File")
        open_aud_act = QAction("Open Audio…", self)
        open_aud_act.triggered.connect(self.on_select_audio)
        file_menu.addAction(open_aud_act)
        # Add placeholder Edit/View menus to echo reference layout
        self.menuBar().addMenu("Edit")
        self.menuBar().addMenu("View")

    def load_theme(self):
        theme_path = os.path.join(os.path.dirname(__file__), "theme.qss")
        if os.path.exists(theme_path):
            with open(theme_path, "r") as f:
                self.setStyleSheet(f.read())
        else:
            print(f"Warning: Theme file not found at {theme_path}")

    def create_menu_bar(self):
        """Create native OS menu bar with File, Edit, View, Help menus"""
        menubar = self.menuBar()
        
        # File Menu
        file_menu = menubar.addMenu("File")
        
        # New Project
        new_action = QAction("New Project", self)
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.new_project)
        file_menu.addAction(new_action)
        
        file_menu.addSeparator()
        
        # Open Project
        open_action = QAction("Open Project...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.load_project)
        file_menu.addAction(open_action)
        
        # Save Project
        save_action = QAction("Save Project...", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_project)
        file_menu.addAction(save_action)
        
        file_menu.addSeparator()
        
        # Exit
        exit_action = QAction("Exit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Edit Menu
        edit_menu = menubar.addMenu("Edit")
        
        # Clear All Effects
        clear_action = QAction("Clear All Effects", self)
        clear_action.triggered.connect(self.clear_all_effects)
        edit_menu.addAction(clear_action)
        
        # View Menu
        view_menu = menubar.addMenu("View")
        
        # Toggle Preview Mode (if GL is available)
        toggle_preview_action = QAction("Toggle Preview Mode", self)
        toggle_preview_action.triggered.connect(self.toggle_preview_mode)
        view_menu.addAction(toggle_preview_action)
        
        # Help Menu
        help_menu = menubar.addMenu("Help")
        
        # About
        about_action = QAction("About Sawdust", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def new_project(self):
        """Create a new project by clearing all effects and resetting paths"""
        reply = QMessageBox.question(
            self, "New Project", 
            "Are you sure you want to create a new project? All unsaved changes will be lost.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.effects.clear()
            self.audio_path = None
            self.image_path = None
            self.populate_effects_list()
            self.preview.update()

    def save_project(self):
        """Save current project to a .sdust JSON file"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Project", "", "Sawdust Project Files (*.sdust)"
        )
        
        if not file_path:
            return
        
        try:
            ProjectManager.save_project(
                file_path=file_path,
                audio_path=getattr(self, 'audio_path', ''),
                image_path=getattr(self, 'image_path', ''),
                effects=self.effects
            )
            QMessageBox.information(self, "Success", f"Project saved to {file_path}")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save project: {str(e)}")

    def load_project(self):
        """Load project from a .sdust JSON file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Open Project", "", "Sawdust Project Files (*.sdust)"
        )
        
        if not file_path:
            return
        
        try:
            project_data = ProjectManager.load_project(file_path)
            
            # Clear current project
            self.effects.clear()
            
            # Load basic project data
            self.audio_path = project_data.get("audio_path", "")
            self.image_path = project_data.get("image_path", "")
            
            # Load effects
            for effect_data in project_data.get("effects", []):
                effect_type = effect_data.get("type")
                properties = effect_data.get("properties", {})
                enabled = effect_data.get("enabled", True)
                
                # Try to recreate the effect based on type
                effect = self._create_effect_from_type(effect_type, properties)
                if effect:
                    effect.set_enabled(enabled)  # Use proper method
                    self.effects.append(effect)
            
            # Update UI
            self.populate_effects_list()
            self.preview.update()
            
            QMessageBox.information(self, "Success", f"Project loaded from {file_path}")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load project: {str(e)}")

    def _create_effect_from_type(self, effect_type: str, properties: dict):
        """Helper method to create an effect instance from type name and properties"""
        try:
            # Map effect types to their creation methods
            if effect_type == "ImageEffect":
                from .plugins.image.effect import ImageEffect
                effect = ImageEffect()
                ProjectManager.deserialize_effect_properties(effect, properties)
                return effect
            elif effect_type == "TextOverlayEffect":
                from .plugins.text.effect import TextOverlayEffect
                effect = TextOverlayEffect()
                ProjectManager.deserialize_effect_properties(effect, properties)
                return effect
            elif effect_type == "WaveformEffect":
                from .plugins.waveform.effect import WaveformEffect
                effect = WaveformEffect()
                ProjectManager.deserialize_effect_properties(effect, properties)
                return effect
            elif effect_type == "PointSphereEffect":
                from .plugins.point_sphere.effect import PointSphereEffect
                effect = PointSphereEffect()
                ProjectManager.deserialize_effect_properties(effect, properties)
                return effect
        except Exception as e:
            print(f"Failed to create effect {effect_type}: {e}")
        
        return None

    def clear_all_effects(self):
        """Clear all effects from the project"""
        reply = QMessageBox.question(
            self, "Clear All Effects", 
            "Are you sure you want to remove all effects?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.effects.clear()
            self.populate_effects_list()
            self.preview.update()

    def toggle_preview_mode(self):
        """Toggle between CPU and OpenGL preview modes if available"""
        # This would need implementation based on your preview widget setup
        QMessageBox.information(self, "Info", "Preview mode toggle not yet implemented")

    def show_about(self):
        """Show about dialog"""
        QMessageBox.about(
            self, "About Sawdust",
            "Sawdust v1.0\n\n"
            "A powerful application for creating music videos with visual effects.\n\n"
            "Built with PySide6 and OpenGL."
        )

    def setup_left_sidebar(self, sidebar_widget):
        """Setup the left sidebar with assets, effects, and output settings"""
        layout = QVBoxLayout(sidebar_widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Assets section (moved to top)
        assets_label = QLabel("Assets")
        assets_label.setStyleSheet("font-weight: 600; font-size: 14px; margin-top: 8px;")
        layout.addWidget(assets_label)
        
        # Assets grid (2x2) with SVG icons
        assets_grid = QGridLayout()
        assets_grid.setSpacing(8)
        
        # Create asset buttons with icons
        self.btn_asset_text = QPushButton("Text")
        self.btn_asset_text.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "text.svg")))
        self.btn_asset_text.setMinimumHeight(40)
        self.btn_asset_text.setObjectName("assetButton")
        
        self.btn_asset_image = QPushButton("Image")
        self.btn_asset_image.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "image.svg")))
        self.btn_asset_image.setMinimumHeight(40)
        self.btn_asset_image.setObjectName("assetButton")
        
        self.btn_asset_shape = QPushButton("Shape")
        self.btn_asset_shape.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "shape.svg")))
        self.btn_asset_shape.setMinimumHeight(40)
        self.btn_asset_shape.setObjectName("assetButton")
        
        self.btn_asset_sticker = QPushButton("Audio")  # Changed to Audio
        self.btn_asset_sticker.setIcon(QIcon(os.path.join(os.path.dirname(__file__), "icons", "audio.svg")))
        self.btn_asset_sticker.setMinimumHeight(40)
        self.btn_asset_sticker.setObjectName("assetButton")
        
        assets_grid.addWidget(self.btn_asset_text, 0, 0)
        assets_grid.addWidget(self.btn_asset_image, 0, 1)
        assets_grid.addWidget(self.btn_asset_shape, 1, 0)
        assets_grid.addWidget(self.btn_asset_sticker, 1, 1)
        
        layout.addLayout(assets_grid)
        
        # Add separator
        separator1 = QFrame()
        separator1.setFrameShape(QFrame.HLine)
        separator1.setFrameShadow(QFrame.Sunken)
        layout.addWidget(separator1)

        # Effects section
        effects_label = QLabel("Effects")
        effects_label.setStyleSheet("font-weight: 600; font-size: 14px; margin-top: 8px;")
        layout.addWidget(effects_label)
        
        self.effects_list = QListWidget()
        self.effects_list.setMaximumHeight(200)
        layout.addWidget(self.effects_list)
        
        # Add Effect button with menu
        self.btn_add_effect = QPushButton("+ Add Effect")
        self.menu_add_effect = QMenu(self)
        self.btn_add_effect.setMenu(self.menu_add_effect)
        layout.addWidget(self.btn_add_effect)
        
        # Add separator
        separator2 = QFrame()
        separator2.setFrameShape(QFrame.HLine)
        separator2.setFrameShadow(QFrame.Sunken)
        layout.addWidget(separator2)

        # Output settings
        output_label = QLabel("Output")
        output_label.setStyleSheet("font-weight: 600; font-size: 14px; margin-top: 8px;")
        layout.addWidget(output_label)
        
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Quality"))
        self.cmb_quality = QComboBox()
        self.cmb_quality.addItems(["SD", "720p", "1080p", "1440p", "4K"])
        self.cmb_quality.setCurrentText("1080p")
        out_row.addWidget(self.cmb_quality)
        layout.addLayout(out_row)
        
        out_row2 = QHBoxLayout()
        out_row2.addWidget(QLabel("Aspect"))
        self.cmb_aspect = QComboBox()
        self.cmb_aspect.addItems(["widescreen", "vertical", "square"])
        self.cmb_aspect.setCurrentText("widescreen")
        out_row2.addWidget(self.cmb_aspect)
        layout.addLayout(out_row2)

        # Transport controls
        transport = QHBoxLayout()
        self.btn_play = QPushButton("Play")
        self.btn_pause = QPushButton("Pause")
        self.btn_render = QPushButton("Render…")
        transport.addWidget(self.btn_play)
        transport.addWidget(self.btn_pause)
        transport.addWidget(self.btn_render)
        layout.addLayout(transport)

        layout.addStretch(1)

    def setup_center_preview(self, center_widget):
        """Setup the center preview area"""
        layout = QVBoxLayout(center_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Try GL first, fallback to CPU widget
        self.preview = None
        try:
            from .gl_preview_widget import GLPreviewWidget
            glw = GLPreviewWidget()
            self.preview = glw
            # Using GL preview widget
        except Exception as e:
            # GL preview failed: {e}
            self.preview = None
        if self.preview is None:
            self.preview = PreviewWidget()
            print("Using CPU preview widget")
            
        layout.addWidget(self.preview, 1)

    def _rebuild_add_effect_menu(self):
        """Populate the '+ Add Effect' dropdown menu from available factories."""
        if not hasattr(self, 'menu_add_effect'):
            return
        self.menu_add_effect.clear()
        if not getattr(self, 'available_factories', None):
            na = QAction("No effects available", self)
            na.setEnabled(False)
            self.menu_add_effect.addAction(na)
            return
        for i, (name, _f) in enumerate(self.available_factories):
            act = QAction(name, self)
            # bind current index using default arg to avoid late-binding closure
            act.triggered.connect(lambda _=False, idx=i: self._add_effect_from_factory(idx))
            self.menu_add_effect.addAction(act)

    def setup_right_panel(self, right_panel):
        """Setup the bottom properties panel"""
        layout = QHBoxLayout(right_panel)  # Changed to horizontal layout
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # Properties header and content in a vertical layout
        props_container = QWidget()
        props_layout = QVBoxLayout(props_container)
        props_layout.setContentsMargins(0, 0, 0, 0)
        props_layout.setSpacing(8)
        
        # Properties header
        props_label = QLabel("Properties")
        props_label.setStyleSheet("font-weight: 600; font-size: 14px;")
        props_layout.addWidget(props_label)
        
        # Settings stack for different effect properties wrapped in a scroll area
        self.settings_stack = QStackedWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(self.settings_stack)
        props_layout.addWidget(scroll, 1)
        
        layout.addWidget(props_container, 1)

    def populate_effects_list(self):
        """Clear and rebuild the effects list UI from the self.effects list"""
        print("DEBUG: populate_effects_list called")
        # Disconnect signals while rebuilding to prevent unwanted triggers
        try:
            self.effects_list.currentRowChanged.disconnect(self._sync_selection_to)
        except (TypeError, RuntimeError):
            pass  # Already disconnected

        self.effects_list.clear()
        while self.settings_stack.count() > 0:
            self.settings_stack.removeWidget(self.settings_stack.widget(0))

        for i, effect in enumerate(self.effects):
            print(f"DEBUG: Adding effect {i}: {effect.name()}")
            self.effects_list.addItem(effect.name())
            
            try:
                print(f"DEBUG: Creating settings widget for effect {i}")
                settings_widget = effect.create_settings_widget(self)
                self.settings_stack.addWidget(settings_widget)
                print(f"DEBUG: Settings widget created and added for effect {i}")
            except Exception as e:
                print(f"DEBUG: Failed to create settings widget for effect {i}: {e}")
                # Add a placeholder so indices don't get misaligned
                self.settings_stack.addWidget(QLabel(f"Could not load settings for {effect.name()}."))

        # Reconnect signal
        self.effects_list.currentRowChanged.connect(self._sync_selection_to)
        print("DEBUG: populate_effects_list finished")

    def _set_effect_enabled(self, idx: int, enabled: bool):
        if 0 <= idx < len(self.effects):
            self.effects[idx].set_enabled(enabled)
            # Update the list checkbox to stay in sync
            item = self.effects_list.item(idx)
            if item is not None:
                item.setCheckState(Qt.Checked if enabled else Qt.Unchecked)
            self.preview.update()

    def on_effect_toggled(self, item: QListWidgetItem):
        idx = self.effects_list.row(item)
        if 0 <= idx < len(self.effects):
            self.effects[idx].set_enabled(item.checkState() == Qt.Checked)
            self.preview.update()

    def _find_effect_index(self, predicate) -> int | None:
        for i, e in enumerate(self.effects):
            try:
                if predicate(e):
                    return i
            except Exception:
                continue
        return None

    def _sync_selection_to(self, idx: int):
        try:
            if 0 <= idx < self.effects_list.count():
                self.effects_list.setCurrentRow(idx)
                self.settings_stack.setCurrentIndex(idx)
                item = self.effects_list.item(idx)
                if item is not None:
                    self.effects_list.scrollToItem(item)
        except Exception:
            pass

    def on_add_text_effect(self):
        """Add a text effect"""
        text_idx = self._find_effect_index(lambda e: e.name == "Text")
        if text_idx is not None:
            self._add_effect_from_factory(text_idx)

    def on_add_image_effect(self):
        """Add an image effect with file dialog"""
        print("DEBUG: on_add_image_effect called")
        
        file_dialog = QFileDialog()
        file_path, _ = file_dialog.getOpenFileName(
            self,
            "Select Image",
            "",
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif *.tiff *.webp *.svg)"
        )

        if not file_path:
            print("DEBUG: No file selected, aborting")
            return

        print(f"DEBUG: Selected file path: {file_path}")

        # Find the image effect factory
        image_factory = None
        for i, (name, factory) in enumerate(self.available_factories):
            if name == "Image":
                image_factory = factory
                print(f"DEBUG: Found image factory at index {i}")
                break

        if not image_factory:
            print("DEBUG: Image effect factory not found!")
            QMessageBox.warning(self, "Error", "Image effect not found. Please check if the image plugin is loaded correctly.")
            return

        try:
            # 1. Create the effect instance
            print("DEBUG: Creating image effect instance")
            eff = image_factory()
            if not isinstance(eff, Effect):
                print("DEBUG: Created object is not an Effect instance")
                return
            print("DEBUG: Image effect instance created")

            # 2. Configure it with the image path *before* adding it to the UI
            print("DEBUG: Setting image path on effect instance")
            if hasattr(eff, 'set_image_path'):
                eff.set_image_path(file_path)
                print("DEBUG: Called set_image_path")
            elif hasattr(eff, 'on_values_changed'): # Fallback
                eff.on_values_changed({'image_path': file_path})
                print("DEBUG: Called on_values_changed as fallback")
            else:
                print("DEBUG: Effect has no method to set image path")
                QMessageBox.warning(self, "Error", "Image effect does not support setting an image path.")
                return

            # Also set the background image path for rendering fallback, but do NOT set preview background to avoid double drawing
            if not getattr(self, 'image_path', None):
                self.image_path = file_path

            # 3. Add to active list and bind for preview
            print("DEBUG: Appending effect to list and setting on preview")
            self.effects.append(eff)
            self.preview.set_effects(self.effects)
            # Clear any preview background image so the Image effect is the single source
            try:
                if hasattr(self.preview, 'set_image_path'):
                    self.preview.set_image_path('')
            except Exception:
                pass

            # 4. Rebuild UI from source of truth to show the new effect and its properties
            print("DEBUG: Populating effects list UI")
            self.populate_effects_list()

            # 5. Select and reveal the newly added effect's properties
            new_index = self.effects_list.count() - 1
            print(f"DEBUG: Syncing selection to new index: {new_index}")
            self._sync_selection_to(new_index)
            print("DEBUG: Updating preview")
            self.preview.update()

            print(f"Successfully added image effect with file: {file_path}")

        except Exception as e:
            print(f"DEBUG: Exception in on_add_image_effect: {e}")
            QMessageBox.critical(self, "Error", f"Failed to add image effect: {e}")

    def on_select_audio(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Audio", "", "Audio Files (*.mp3 *.wav *.m4a *.aac *.flac)")
        if path:
            self.audio_path = path
            # Update the asset button text to show filename
            self.btn_asset_sticker.setText(f"{os.path.basename(path)[:15]}...")
            # Set media to player for realtime playback (if available)
            try:
                if self.player is not None:
                    self.player.setSource(QUrl.fromLocalFile(path))
                    # If player immediately reports an error, disable it to force fallback
                    try:
                        err = int(self.player.error()) if hasattr(self.player, 'error') else 0
                        if err != 0:
                            self.player = None
                    except Exception:
                        pass
            except Exception:
                # If backend fails, ignore; visuals use fallback timer
                self.player = None
            # Reset fallback playhead
            self._playhead_time = 0.0
            # Stop any fallback audio playing
            self._stop_audio_fallback()
            # Precompute envelope and bands for preview
            try:
                env, env_fps, duration = compute_envelope(path, env_fps=120)
                self.preview.set_envelope(env, env_fps, duration)
                bands, bands_fps = compute_simple_bands(env, env_fps)
                if hasattr(self.preview, 'set_bands'):
                    self.preview.set_bands(bands, bands_fps)
            except Exception as e:
                QMessageBox.critical(self, "Audio Error", f"Failed to process audio: {e}")

    def on_play(self):
        if self.audio_path:
            # Always advance visuals with fallback timer
            self._play_timer.start()
            # Try to play audio if backend is available
            try:
                if self.player is not None:
                    self.player.play()
                else:
                    self._start_audio_fallback(self.audio_path)
            except Exception:
                pass

    def on_pause(self):
        # Always stop visual timer
        self._play_timer.stop()
        # Try to pause audio if backend is available
        try:
            if self.player is not None:
                self.player.pause()
            else:
                self._stop_audio_fallback()
        except Exception:
            pass

    def _start_audio_fallback(self, path: str):
        try:
            import sounddevice as sd
            import soundfile as sf
        except Exception:
            # Libraries not installed; just continue without audible playback
            self._using_sd = False
            return
        try:
            data, sr = sf.read(path, dtype='float32', always_2d=True)
            sd.stop()
            sd.play(data, sr, blocking=False)
            self._using_sd = True
        except Exception:
            self._using_sd = False

    def _stop_audio_fallback(self):
        if not self._using_sd:
            return
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        self._using_sd = False

    def _advance_playhead(self):
        # Advance fake playhead ~30 FPS
        self._playhead_time += 0.033

    def on_render(self):
        # Determine effective background image: prefer explicit background, otherwise first Image effect
        effective_img = getattr(self, 'image_path', None)
        if not effective_img:
            try:
                for e in self.effects:
                    try:
                        if hasattr(e, 'name') and callable(e.name) and e.name() == 'Image':
                            if hasattr(e, 'get_image_path'):
                                ep = e.get_image_path()
                            else:
                                ep = getattr(e, '_image_path', '')
                            if ep:
                                effective_img = ep
                                # Cache it for future renders, but DO NOT set preview background to avoid double image
                                self.image_path = ep
                                break
                    except Exception:
                        continue
            except Exception:
                pass
        if not effective_img or not self.audio_path:
            QMessageBox.warning(self, "Missing files", "Please select an image and an audio file first.")
            return
        out_path, _ = QFileDialog.getSaveFileName(self, "Save Video", "output.mp4", "MP4 Video (*.mp4)")
        if not out_path:
            return
        try:
            # Use current effect instances
            sel_quality = self.cmb_quality.currentText() if hasattr(self, 'cmb_quality') else '1080p'
            sel_aspect = self.cmb_aspect.currentText() if hasattr(self, 'cmb_aspect') else 'widescreen'
            render_video(out_path, effective_img, self.audio_path, self.effects, fps=30,
                         quality=sel_quality, aspect=sel_aspect)
            QMessageBox.information(self, "Render Complete", f"Saved video to:\n{out_path}")
        except Exception as e:
            QMessageBox.critical(self, "Render Failed", str(e))

    def _add_effect_from_factory(self, idx: int):
        if not (0 <= idx < len(getattr(self, 'available_factories', []))):
            return
        name, factory = self.available_factories[idx]
        try:
            eff = factory()
        except Exception:
            return
        if not isinstance(eff, Effect):
            return
        # Add to active list and (re)bind for preview
        self.effects.append(eff)
        self.preview.set_effects(self.effects)
        
        # Rebuild UI from source of truth to keep list and stack perfectly in sync
        self.populate_effects_list()
        # Select and reveal the newly added effect's properties
        try:
            self._sync_selection_to(self.effects_list.count() - 1)
        except Exception:
            pass
        self.preview.update()
