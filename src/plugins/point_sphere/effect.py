from __future__ import annotations
from typing import Optional
import math
import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QVector3D, QVector2D
from PySide6.QtOpenGL import QOpenGLShaderProgram, QOpenGLShader, QOpenGLBuffer

from src.effect_base import Effect, DrawContext
from src.plugins.point_sphere.ui import PointSphereSettingsWidget


class PointSphereEffect(Effect):
    def __init__(self):
        super().__init__()
        # Render params
        self._color = QColor(150, 170, 255)
        self._point_size = 1
        self._point_count = 2000
        self._radius = 0.38  # relative to min(width, height)
        self._spin_speed = 0.35  # rotations per second
        # Reactivity gains
        self._react_bass = 0.20
        self._react_mid = 0.12
        self._react_high = 0.08
        # Connections
        self._conn_enabled = False
        self._conn_count = 300
        self._conn_width = 1
        self._line_same_color = True
        self._conn_color = QColor(150, 170, 255)
        self._shuffle_rate = 2.0  # per second
        self._rand = np.random.default_rng(1234)
        self._conn_indices = None  # cached pairs (M,2)

        # Points
        self._base_points = self._fibonacci_sphere(self._point_count)

        # GL resources
        self._gl_ready = False
        self._gl_prog: Optional[QOpenGLShaderProgram] = None
        self._gl_vbo = None
        self._viewport_size = (1, 1)

    def name(self) -> str:
        return "Point Sphere"

    def create_settings_widget(self, parent: Optional[QWidget] = None) -> QWidget:
        w = PointSphereSettingsWidget(parent)
        w.set_values(
            point_color=self._color,
            point_size=self._point_size,
            point_count=self._point_count,
            radius=self._radius,
            spin=self._spin_speed,
            bass=self._react_bass,
            mid=self._react_mid,
            high=self._react_high,
            conn_enabled=self._conn_enabled,
            conn_count=self._conn_count,
            line_width=self._conn_width,
            line_same=self._line_same_color,
            line_color=self._conn_color,
            shuffle=self._shuffle_rate,
        )
        w.valuesChanged.connect(self._on_values)
        return w

    def _on_values(self, color: QColor, point_size: int, point_count: int, radius: float, spin: float,
                   bass: float, mid: float, high: float, conn_enabled: bool, conn_count: int, line_width: int,
                   line_same: bool, line_color: QColor, shuffle: float):
        changed_points = (point_count != self._point_count)
        self._color = color
        self._point_size = int(point_size)
        self._point_count = int(point_count)
        self._radius = float(radius)
        self._spin_speed = float(spin)
        self._react_bass = float(bass)
        self._react_mid = float(mid)
        self._react_high = float(high)
        self._conn_enabled = bool(conn_enabled)
        self._conn_count = int(conn_count)
        self._conn_width = int(line_width)
        self._line_same_color = bool(line_same)
        self._conn_color = line_color
        self._shuffle_rate = float(shuffle)
        if changed_points:
            self._base_points = self._fibonacci_sphere(self._point_count)
            self._conn_indices = None
            # Reupload VBO if GL is ready
            if self._gl_ready:
                self._upload_points()
        self.changed.emit()

    @staticmethod
    def _fibonacci_sphere(n: int) -> np.ndarray:
        i = np.arange(n, dtype=np.float32)
        phi = (1 + 5 ** 0.5) / 2
        theta = 2 * math.pi * i / (phi ** 2)
        z = 1 - 2 * (i + 0.5) / n
        r = np.sqrt(1 - z * z)
        x = r * np.cos(theta)
        y = r * np.sin(theta)
        pts = np.stack([x, y, z], axis=1).astype(np.float32)
        return pts  # shape (n,3)

    def _get_bands(self, t: float, ctx: DrawContext):
        if ctx.bands is not None and getattr(ctx.bands, 'size', 0) >= 3:
            idx = int(min(max(t * ctx.bands_fps, 0), ctx.bands.shape[0] - 1))
            b, m, h = ctx.bands[idx]
            return float(b), float(m), float(h)
        idx = int(min(max(t * ctx.env_fps, 0), len(ctx.envelope) - 1))
        val = float(ctx.envelope[idx])
        return val, val * 0.8, val * 0.6

    def _ensure_connections(self, t: float):
        if not self._conn_enabled:
            self._conn_indices = None
            return
        period = 1.0 / max(0.01, self._shuffle_rate)
        bucket = int(t / period)
        self._rand = np.random.default_rng(1234 + bucket)
        n = self._point_count
        m = min(self._conn_count, n // 2)
        a = self._rand.integers(0, n, size=m, endpoint=False)
        b = self._rand.integers(0, n, size=m, endpoint=False)
        pairs = np.stack([a, b], axis=1)
        mask = pairs[:, 0] != pairs[:, 1]
        self._conn_indices = pairs[mask]

    # ---------- CPU path ----------
    def draw(self, painter: QPainter, rect: QRectF, t: float, ctx: DrawContext):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        bass, mid, high = self._get_bands(t, ctx)
        min_dim = min(rect.width(), rect.height())
        base_r = self._radius * min_dim

        ang = 2 * math.pi * self._spin_speed * t
        ca, sa = math.cos(ang), math.sin(ang)
        cb, sb = math.cos(ang * 0.7), math.sin(ang * 0.7)

        pen = QPen(self._color)
        pen.setWidth(self._point_size)
        painter.setPen(pen)

        cx = rect.left() + rect.width() * 0.5
        cy = rect.top() + rect.height() * 0.5

        pts = self._base_points
        n = pts.shape[0]
        screen = np.empty((n, 3), dtype=np.float32)

        bass_amp = self._react_bass * (0.35 + 0.65 * bass)
        mid_amp = self._react_mid * (0.35 + 0.65 * mid)
        high_amp = self._react_high * (0.35 + 0.65 * high)

        # Draw filled circles for points (drawPoint ignores pen width)
        size_px = max(1, int(self._point_size))
        half = 0.5 * size_px
        painter.setPen(Qt.NoPen)

        for i in range(n):
            x, y, z = pts[i]
            theta = math.atan2(y, x)
            phi = math.asin(max(-1.0, min(1.0, z)))
            d_b = math.sin(theta * 2.0 + t * 1.2) * math.cos(phi * 1.5 + t * 0.9) * bass_amp
            d_m = math.sin(theta * 5.0 + t * 2.3) * math.cos(phi * 3.0 - t * 1.3) * mid_amp
            d_h = math.sin(theta * 12.0 - t * 3.6) * math.cos(phi * 6.0 + t * 2.1) * high_amp
            r = base_r * (1.0 + d_b + d_m + d_h)

            X = x * r
            Y = y * r
            Z = z * r
            xr = X * ca + Z * sa
            zr = -X * sa + Z * ca
            yr = Y * cb - zr * sb
            zr2 = Y * sb + zr * cb
            scale = 1.0 / (1.0 + max(0.0, (zr2 / base_r)))
            px = cx + xr * scale
            py = cy + yr * scale
            a = max(30, min(255, int(220 * scale)))
            col = QColor(self._color.red(), self._color.green(), self._color.blue(), a)
            painter.setBrush(col)
            painter.drawEllipse(QRectF(px - half, py - half, size_px, size_px))
            screen[i, 0] = px
            screen[i, 1] = py
            screen[i, 2] = scale

        # Restore pen for connection drawing
        painter.setPen(pen)

        self._ensure_connections(t)
        if self._conn_indices is not None and self._conn_indices.size > 0:
            w = max(1, self._conn_width)
            base_col = self._color if self._line_same_color else self._conn_color
            line_pen = QPen(base_col)
            alpha_boost = min(1.0, 0.5 + 0.8 * (0.6 * mid + 0.4 * high))
            base_alpha = int(90 * alpha_boost)
            line_pen.setWidth(w)
            for (i0, i1) in self._conn_indices:
                x0, y0, s0 = screen[int(i0)]
                x1, y1, s1 = screen[int(i1)]
                a = max(20, min(255, int(base_alpha * (s0 + s1) * 0.5)))
                c = base_col
                line_pen.setColor(QColor(c.red(), c.green(), c.blue(), a))
                painter.setPen(line_pen)
                painter.drawLine(int(x0), int(y0), int(x1), int(y1))

        painter.restore()

    # ---------- GL path ----------
    def has_gl(self) -> bool:
        return False

    def initialize_gl(self, gl_funcs):
        try:
            prog = QOpenGLShaderProgram()
            vert_src = """
            #version 120
            attribute vec3 aPos; // base unit-sphere position
            uniform vec2 uViewport; // width,height in pixels
            uniform float uBaseR;
            uniform float uCA; // cos(angle)
            uniform float uSA; // sin(angle)
            uniform float uCB;
            uniform float uSB;
            uniform vec3 uBands; // bass, mid, high
            varying float vScale;
            void main() {
                // Apply simple displacement in shader using bands and spherical coords approximation
                vec3 p = aPos;
                float theta = atan(p.y, p.x);
                float phi = asin(clamp(p.z, -1.0, 1.0));
                float d_b = sin(theta * 2.0) * cos(phi * 1.5) * uBands.x;
                float d_m = sin(theta * 5.0) * cos(phi * 3.0) * uBands.y;
                float d_h = sin(theta * 12.0) * cos(phi * 6.0) * uBands.z;
                float r = uBaseR * (1.0 + d_b + d_m + d_h);
                // Rotate Y then X
                float X = p.x * r;
                float Y = p.y * r;
                float Z = p.z * r;
                float xr = X * uCA + Z * uSA;
                float zr = -X * uSA + Z * uCA;
                float yr = Y * uCB - zr * uSB;
                float zr2 = Y * uSB + zr * uCB;
                float scale = 1.0 / (1.0 + max(0.0, (zr2 / uBaseR)));
                vScale = scale;
                float px = (uViewport.x * 0.5) + xr * scale;
                float py = (uViewport.y * 0.5) + yr * scale;
                gl_Position = vec4((px / (uViewport.x * 0.5) - 1.0), (1.0 - py / (uViewport.y * 0.5)), 0.0, 1.0);
                gl_PointSize = max(1.0, %POINT_SIZE% * scale);
            }
            """.replace("%POINT_SIZE%", str(max(1, self._point_size)))
            frag_src = """
            #version 120
            varying float vScale;
            uniform vec4 uColor;
            void main() {
                // simple circular point sprite alpha
                vec2 c = gl_PointCoord * 2.0 - 1.0;
                float dist2 = dot(c, c);
                if (dist2 > 1.0) discard;
                float alpha = clamp(uColor.a * vScale, 0.12, 1.0);
                gl_FragColor = vec4(uColor.rgb, alpha);
            }
            """
            if not prog.addShaderFromSourceCode(QOpenGLShader.Vertex, vert_src):
                self._gl_ready = False
                return
            if not prog.addShaderFromSourceCode(QOpenGLShader.Fragment, frag_src):
                self._gl_ready = False
                return
            if not prog.link():
                self._gl_ready = False
                return
            self._gl_prog = prog
            self._upload_points()
            self._gl_ready = True
        except Exception:
            self._gl_ready = False

    def resize_gl(self, w: int, h: int):
        self._viewport_size = (max(1, int(w)), max(1, int(h)))

    def _upload_points(self):
        # using QOpenGLBuffer from PySide6.QtOpenGL (imported at module level)
        pts = self._base_points.astype(np.float32).tobytes()
        if self._gl_vbo is None:
            self._gl_vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
            self._gl_vbo.create()
        self._gl_vbo.bind()
        self._gl_vbo.allocate(pts, len(pts))
        self._gl_vbo.release()

    def draw_gl(self, gl_funcs, rect: QRectF, t: float, ctx: DrawContext):
        if not self._gl_ready or self._gl_prog is None:
            return False
        prog = self._gl_prog
        prog.bind()

        # Compute uniforms
        bass, mid, high = self._get_bands(t, ctx)
        min_dim = min(rect.width(), rect.height())
        base_r = float(self._radius * min_dim)
        ang = 2 * math.pi * self._spin_speed * t
        ca, sa = math.cos(ang), math.sin(ang)
        cb, sb = math.cos(ang * 0.7), math.sin(ang * 0.7)

        prog.setUniformValue("uViewport", QVector2D(self._viewport_size[0], self._viewport_size[1]))
        prog.setUniformValue("uBaseR", base_r)
        prog.setUniformValue("uCA", ca)
        prog.setUniformValue("uSA", sa)
        prog.setUniformValue("uCB", cb)
        prog.setUniformValue("uSB", sb)
        prog.setUniformValue("uBands", QVector3D(
            self._react_bass * (0.35 + 0.65 * bass),
            self._react_mid * (0.35 + 0.65 * mid),
            self._react_high * (0.35 + 0.65 * high)
        ))
        c = self._color
        prog.setUniformValue("uColor", c.redF(), c.greenF(), c.blueF(), 220.0/255.0)

        # Bind VBO and draw points
        if self._gl_vbo is None:
            self._upload_points()
        if self._gl_vbo is None:
            prog.release()
            return False
        self._gl_vbo.bind()
        loc = prog.attributeLocation("aPos")
        prog.enableAttributeArray(loc)
        prog.setAttributeBuffer(loc, 0x1406, 0, 3, 0)  # 0x1406 == GL_FLOAT
        # Draw using QOpenGLFunctions
        drew = False
        try:
            if gl_funcs is not None:
                # GL_PROGRAM_POINT_SIZE=0x8642, GL_POINTS=0x0000
                gl_funcs.glEnable(0x8642)
                gl_funcs.glDrawArrays(0x0000, 0, self._point_count)
                gl_funcs.glDisable(0x8642)
                drew = True
        except Exception:
            drew = False
        finally:
            # Cleanup
            prog.disableAttributeArray(loc)
            self._gl_vbo.release()
            prog.release()
        return drew


def create_effect() -> Effect:
    return PointSphereEffect()