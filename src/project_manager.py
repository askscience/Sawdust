"""
Project management module for Sawdust application.
Handles saving and loading .sdust project files.
"""

import json
import os
from typing import List, Dict, Any, Optional
from PySide6.QtGui import QColor

from .effect_base import Effect


class ProjectManager:
    """Handles project serialization and deserialization"""
    
    VERSION = "1.0"
    
    @staticmethod
    def save_project(file_path: str, audio_path: str, image_path: str, effects: List[Effect]) -> None:
        """
        Save project to a .sdust JSON file
        
        Args:
            file_path: Path to save the project file
            audio_path: Path to the audio file
            image_path: Path to the image file  
            effects: List of effects to save
            
        Raises:
            Exception: If saving fails
        """
        if not file_path.endswith('.sdust'):
            file_path += '.sdust'
        
        project_data = {
            "version": ProjectManager.VERSION,
            "audio_path": audio_path,
            "image_path": image_path,
            "effects": []
        }
        
        # Serialize effects
        for effect in effects:
            effect_data = {
                "type": effect.__class__.__name__,
                "enabled": effect.is_enabled(),  # Use the proper method
                "properties": ProjectManager._serialize_effect_properties(effect)
            }
            project_data["effects"].append(effect_data)
        
        with open(file_path, 'w') as f:
            json.dump(project_data, f, indent=2, default=ProjectManager._json_serializer)
    
    @staticmethod
    def load_project(file_path: str) -> Dict[str, Any]:
        """
        Load project from a .sdust JSON file
        
        Args:
            file_path: Path to the project file
            
        Returns:
            Dictionary containing project data
            
        Raises:
            Exception: If loading fails
        """
        with open(file_path, 'r') as f:
            project_data = json.load(f)
        
        # Validate version compatibility
        if "version" not in project_data:
            raise ValueError("Invalid project file: missing version")
        
        # For now, accept any version (can add compatibility logic later)
        return project_data
    
    @staticmethod
    def _serialize_effect_properties(effect: Effect) -> Dict[str, Any]:
        """
        Serialize effect properties based on effect type
        
        Args:
            effect: The effect to serialize
            
        Returns:
            Dictionary of serializable properties
        """
        properties = {}
        
        # Handle different effect types with their specific properties
        effect_type = effect.__class__.__name__
        
        if effect_type == "TextOverlayEffect":
            properties.update({
                "text": getattr(effect, 'text', ''),
                "color": ProjectManager._serialize_color(getattr(effect, 'color', QColor(255, 255, 255))),
                "font_family": getattr(effect, 'font_family', 'Sans Serif'),
                "font_size": getattr(effect, 'font_size', 48),
                "x": getattr(effect, 'x', 0.5),
                "y": getattr(effect, 'y', 0.85),
                "bold": getattr(effect, 'bold', False)
            })
        
        elif effect_type == "ImageEffect":
            properties.update({
                "image_path": getattr(effect, '_image_path', ''),
                "width": getattr(effect, '_width', None),
                "height": getattr(effect, '_height', None),
                "x_offset": getattr(effect, '_x_offset', 0.0),
                "y_offset": getattr(effect, '_y_offset', 0.0),
                "scale": getattr(effect, '_scale', 1.0),
                "opacity": getattr(effect, '_opacity', 1.0),
                "rotation": getattr(effect, '_rotation', 0.0),
                "preserve_aspect": getattr(effect, '_preserve_aspect', True)
            })
        
        elif effect_type == "WaveformEffect":
            properties.update({
                "style": getattr(effect, 'style', 'bars'),
                "color": ProjectManager._serialize_color(getattr(effect, 'color', QColor(76, 175, 255))),
                "accent": ProjectManager._serialize_color(getattr(effect, 'accent', QColor(0, 230, 118))),
                "bar_count": getattr(effect, 'bar_count', 64),
                "thickness": getattr(effect, 'thickness', 3),
                "height_factor": getattr(effect, 'height_factor', 0.4)
            })
        
        elif effect_type == "PointSphereEffect":
            properties.update({
                "color": ProjectManager._serialize_color(getattr(effect, '_color', QColor(150, 170, 255))),
                "point_size": getattr(effect, '_point_size', 1),
                "point_count": getattr(effect, '_point_count', 2000),
                "radius": getattr(effect, '_radius', 0.38),
                "spin_speed": getattr(effect, '_spin_speed', 0.35),
                "react_bass": getattr(effect, '_react_bass', 0.20),
                "react_mid": getattr(effect, '_react_mid', 0.12),
                "react_high": getattr(effect, '_react_high', 0.08),
                "conn_enabled": getattr(effect, '_conn_enabled', False),
                "conn_count": getattr(effect, '_conn_count', 300),
                "conn_width": getattr(effect, '_conn_width', 1),
                "line_same_color": getattr(effect, '_line_same_color', True),
                "conn_color": ProjectManager._serialize_color(getattr(effect, '_conn_color', QColor(150, 170, 255))),
                "shuffle_rate": getattr(effect, '_shuffle_rate', 2.0)
            })
        
        else:
            # Fallback: try to serialize basic attributes
            for key, value in effect.__dict__.items():
                if not key.startswith('_') and isinstance(value, (str, int, float, bool, list, dict)):
                    properties[key] = value
                elif isinstance(value, QColor):
                    properties[key] = ProjectManager._serialize_color(value)
        
        return properties
    
    @staticmethod
    def _serialize_color(color: QColor) -> Dict[str, int]:
        """Serialize QColor to JSON-compatible format"""
        return {
            "r": color.red(),
            "g": color.green(), 
            "b": color.blue(),
            "a": color.alpha()
        }
    
    @staticmethod
    def _deserialize_color(color_data: Dict[str, int]) -> QColor:
        """Deserialize color data back to QColor"""
        return QColor(
            color_data.get("r", 255),
            color_data.get("g", 255),
            color_data.get("b", 255),
            color_data.get("a", 255)
        )
    
    @staticmethod
    def _json_serializer(obj):
        """Custom JSON serializer for non-standard types"""
        if isinstance(obj, QColor):
            return ProjectManager._serialize_color(obj)
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
    
    @staticmethod
    def deserialize_effect_properties(effect: Effect, properties: Dict[str, Any]) -> None:
        """
        Apply deserialized properties to an effect
        
        Args:
            effect: The effect to configure
            properties: Dictionary of properties to apply
        """
        effect_type = effect.__class__.__name__
        
        if effect_type == "TextOverlayEffect":
            if "text" in properties:
                effect.text = properties["text"]
            if "color" in properties:
                effect.color = ProjectManager._deserialize_color(properties["color"])
            if "font_family" in properties:
                effect.font_family = properties["font_family"]
            if "font_size" in properties:
                effect.font_size = properties["font_size"]
            if "x" in properties:
                effect.x = properties["x"]
            if "y" in properties:
                effect.y = properties["y"]
            if "bold" in properties:
                effect.bold = properties["bold"]
        
        elif effect_type == "ImageEffect":
            if "image_path" in properties:
                effect._image_path = properties["image_path"]
                effect._load_image(properties["image_path"])
            if "width" in properties:
                effect._width = properties["width"]
            if "height" in properties:
                effect._height = properties["height"]
            if "x_offset" in properties:
                effect._x_offset = properties["x_offset"]
            if "y_offset" in properties:
                effect._y_offset = properties["y_offset"]
            if "scale" in properties:
                effect._scale = properties["scale"]
            if "opacity" in properties:
                effect._opacity = properties["opacity"]
            if "rotation" in properties:
                effect._rotation = properties["rotation"]
            if "preserve_aspect" in properties:
                effect._preserve_aspect = properties["preserve_aspect"]
        
        elif effect_type == "WaveformEffect":
            if "style" in properties:
                effect.style = properties["style"]
            if "color" in properties:
                effect.color = ProjectManager._deserialize_color(properties["color"])
            if "accent" in properties:
                effect.accent = ProjectManager._deserialize_color(properties["accent"])
            if "bar_count" in properties:
                effect.bar_count = properties["bar_count"]
            if "thickness" in properties:
                effect.thickness = properties["thickness"]
            if "height_factor" in properties:
                effect.height_factor = properties["height_factor"]
        
        elif effect_type == "PointSphereEffect":
            if "color" in properties:
                effect._color = ProjectManager._deserialize_color(properties["color"])
            if "point_size" in properties:
                effect._point_size = properties["point_size"]
            if "point_count" in properties:
                effect._point_count = properties["point_count"]
                effect._base_points = effect._fibonacci_sphere(effect._point_count)
            if "radius" in properties:
                effect._radius = properties["radius"]
            if "spin_speed" in properties:
                effect._spin_speed = properties["spin_speed"]
            if "react_bass" in properties:
                effect._react_bass = properties["react_bass"]
            if "react_mid" in properties:
                effect._react_mid = properties["react_mid"]
            if "react_high" in properties:
                effect._react_high = properties["react_high"]
            if "conn_enabled" in properties:
                effect._conn_enabled = properties["conn_enabled"]
            if "conn_count" in properties:
                effect._conn_count = properties["conn_count"]
            if "conn_width" in properties:
                effect._conn_width = properties["conn_width"]
            if "line_same_color" in properties:
                effect._line_same_color = properties["line_same_color"]
            if "conn_color" in properties:
                effect._conn_color = ProjectManager._deserialize_color(properties["conn_color"])
            if "shuffle_rate" in properties:
                effect._shuffle_rate = properties["shuffle_rate"]
        
        else:
            # Fallback: set basic attributes
            for key, value in properties.items():
                if hasattr(effect, key):
                    if isinstance(value, dict) and "r" in value and "g" in value and "b" in value:
                        # Looks like a color
                        setattr(effect, key, ProjectManager._deserialize_color(value))
                    else:
                        setattr(effect, key, value)