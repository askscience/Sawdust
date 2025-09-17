from __future__ import annotations
from typing import Tuple, List
import sys
import subprocess
from pathlib import Path
import numpy as np
from PySide6.QtGui import QImage, QPainter
from PySide6.QtCore import QRectF
from moviepy.editor import VideoClip, AudioFileClip

from .effect_base import DrawContext, Effect


def qimage_to_numpy(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format_RGB888)
    w, h = img.width(), img.height()
    line_bytes = img.bytesPerLine()
    size = line_bytes * h
    ptr = img.constBits()  # memoryview
    arr = np.frombuffer(ptr, dtype=np.uint8, count=size)
    frame = arr.reshape((h, line_bytes))[:, : w * 3]
    return frame.reshape((h, w, 3))


def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return 'ffmpeg'


def _available_ffmpeg_encoders() -> set[str]:
    exe = _ffmpeg_exe()
    try:
        out = subprocess.check_output([exe, '-hide_banner', '-encoders'], stderr=subprocess.STDOUT)
        text = out.decode(errors='ignore')
        encs = set()
        for line in text.splitlines():
            # lines look like: " V..... h264_nvenc NVIDIA NVENC H.264 encoder"
            parts = line.strip().split()
            if len(parts) >= 2 and parts[0].startswith('V'):
                encs.add(parts[1])
        return encs
    except Exception:
        return set()


def _choose_hw_h264_encoder() -> tuple[str | None, list[str]]:
    encs = _available_ffmpeg_encoders()
    # Order of preference per platform
    candidates: list[str] = []
    if sys.platform == 'darwin':
        candidates = ['h264_videotoolbox']
    elif sys.platform.startswith('win'):
        candidates = ['h264_nvenc', 'h264_amf', 'h264_qsv']
    else:
        # Linux: try NVENC, QSV; VAAPI often needs device config; skip for simplicity
        candidates = ['h264_nvenc', 'h264_qsv']
    for c in candidates:
        if c in encs:
            # reasonable defaults
            params: list[str] = []
            if c == 'h264_nvenc':
                params = ['-preset', 'p5']  # balanced quality/speed
            elif c == 'h264_qsv':
                params = ['-preset', 'medium']
            elif c == 'h264_amf':
                params = ['-quality', 'balanced']
            elif c == 'h264_videotoolbox':
                params = ['-pix_fmt', 'yuv420p']
            return c, params
    return None, []


def _compute_output_size(quality: str, aspect: str) -> tuple[int, int]:
    """Return (W,H) for given quality preset and aspect.
    quality: one of 'SD', '720p', '1080p', '1440p', '4K'
    aspect: one of 'widescreen', 'vertical', 'square'
    """
    q_to_h = {
        'SD': 480,
        '720p': 720,
        '1080p': 1080,
        '1440p': 1440,
        '4K': 2160,
    }
    a_to_ratio = {
        'widescreen': 16.0 / 9.0,
        'vertical': 9.0 / 16.0,
        'square': 1.0,
    }
    H = int(q_to_h.get(quality, 1080))
    ratio = float(a_to_ratio.get(aspect, 16.0 / 9.0))
    W = int(round(H * ratio))
    # Make sure dimensions are even for encoders
    if W % 2:
        W += 1
    if H % 2:
        H += 1
    return W, H


def _fit_rect(inner_w: int, inner_h: int, outer_w: int, outer_h: int) -> QRectF:
    """Compute a QRectF to draw an inner size inside an outer size preserving aspect (letterbox/pillarbox)."""
    if inner_w <= 0 or inner_h <= 0 or outer_w <= 0 or outer_h <= 0:
        return QRectF(0, 0, outer_w, outer_h)
    inner_r = inner_w / inner_h
    outer_r = outer_w / outer_h
    if inner_r >= outer_r:
        # fit by width
        dw = float(outer_w)
        dh = dw / inner_r
        x = 0.0
        y = (outer_h - dh) / 2.0
        return QRectF(x, y, dw, dh)
    else:
        # fit by height
        dh = float(outer_h)
        dw = dh * inner_r
        x = (outer_w - dw) / 2.0
        y = 0.0
        return QRectF(x, y, dw, dh)


def render_video(output_path: str, image_path: str, audio_path: str, effects: List[Effect], fps: int = 30,
                 quality: str = '1080p', aspect: str = 'widescreen') -> Tuple[str, float]:
    # Detect if an enabled Image effect provides the image (to mirror live preview behavior)
    has_image_effect = False
    image_effect_path = None
    for eff in effects:
        try:
            if hasattr(eff, 'is_enabled') and not eff.is_enabled():
                continue
            if hasattr(eff, 'name') and callable(eff.name) and eff.name() == 'Image':
                if hasattr(eff, 'get_image_path'):
                    p = eff.get_image_path()
                else:
                    p = getattr(eff, '_image_path', '')
                if p:
                    has_image_effect = True
                    image_effect_path = p
                    break
        except Exception:
            continue

    # Load background only if no Image effect is present (avoid double drawing)
    bg = None
    if not has_image_effect:
        bg = QImage(image_path)
        if bg.isNull():
            raise RuntimeError("Failed to load background image")

    # Prepare audio envelope via moviepy (shared with preview typically)
    from .audio_utils import compute_envelope, compute_simple_bands
    envelope, env_fps, duration = compute_envelope(audio_path, env_fps=120)
    bands, bands_fps = compute_simple_bands(envelope, env_fps)

    # Output frame size based on user choice
    W, H = _compute_output_size(quality, aspect)

    def make_frame(t: float):
        # Compose frame using Qt painter
        img = QImage(W, H, QImage.Format_ARGB32)
        img.fill(0xFF000000)  # opaque black
        painter = QPainter(img)
        rect = QRectF(0, 0, W, H)
        # Draw single image source: either base background (no image effect) or none (image effect draws itself)
        if bg is not None:
            fitted = _fit_rect(bg.width(), bg.height(), W, H)
            painter.drawImage(fitted, bg)
        # Effects
        ctx = DrawContext(envelope, env_fps, duration, bands, bands_fps)
        for eff in effects:
            try:
                if eff.is_enabled():
                    eff.draw(painter, rect, t, ctx)
            except Exception:
                pass
        painter.end()
        frame = qimage_to_numpy(img)
        return frame

    audioclip = AudioFileClip(audio_path)
    videoclip = VideoClip(make_frame, duration=audioclip.duration).set_fps(fps)
    videoclip = videoclip.set_audio(audioclip)

    # Try hardware-accelerated encoders if available, with safe fallback
    hw_codec, ff_params = _choose_hw_h264_encoder()
    try:
        if hw_codec:
            videoclip.write_videofile(
                output_path,
                codec=hw_codec,
                audio_codec="aac",
                fps=fps,
                ffmpeg_params=ff_params,
            )
        else:
            raise RuntimeError('No HW encoder found')
    except Exception:
        # Fallback to libx264
        videoclip.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            fps=fps,
        )
    return output_path, audioclip.duration
