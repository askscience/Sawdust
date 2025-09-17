from __future__ import annotations
import numpy as np
from moviepy.editor import AudioFileClip


def compute_envelope(audio_path: str, env_fps: int = 100):
    """
    Robust envelope computation that avoids rare indexing errors seen with
    AudioFileClip.to_soundarray on some formats by sampling frames over time.
    Returns (envelope[np.float32], env_fps[float], duration[float]).
    """
    clip = AudioFileClip(audio_path)
    try:
        duration = float(clip.duration or 0.0)
        if duration <= 0:
            raise ValueError("Invalid audio duration")
        # Number of envelope samples
        n = max(1, int(duration * env_fps))
        times = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float64)
        vals = np.empty(n, dtype=np.float32)
        for i, t in enumerate(times):
            # get_frame returns a vector (channels,) or scalar
            frame = clip.get_frame(float(t))
            arr = np.asarray(frame, dtype=np.float32)
            if arr.ndim == 0:
                mono = float(arr)
            else:
                mono = float(arr.mean())
            vals[i] = abs(mono)
        env = vals
        # Light smoothing
        if env.size > 5:
            kernel = np.ones(5, dtype=np.float32) / 5.0
            env = np.convolve(env, kernel, mode='same').astype(np.float32)
        return env, float(env_fps), float(duration)
    finally:
        try:
            clip.close()
        except Exception:
            pass


def _smooth(arr: np.ndarray, win: int) -> np.ndarray:
    win = int(max(1, win))
    if win <= 1:
        return arr.astype(np.float32, copy=False)
    k = np.ones(win, dtype=np.float32) / float(win)
    return np.convolve(arr.astype(np.float32, copy=False), k, mode='same').astype(np.float32)


def compute_simple_bands(envelope: np.ndarray, env_fps: float) -> tuple[np.ndarray, float]:
    """
    Derive approximate [bass, mid, high] bands from a mono envelope using multi-scale smoothing.
    This avoids extra dependencies while providing musically useful dynamics.
    Returns (bands[N,3] in [0,1], bands_fps=env_fps)
    """
    env = envelope.astype(np.float32, copy=False)
    fps = float(env_fps)
    n = env.shape[0]
    if n == 0:
        return np.zeros((0, 3), dtype=np.float32), fps

    # Multi-scale smoothing windows (seconds)
    w_bass = max(1, int(round(0.35 * fps)))   # slower movements
    w_mid_s = max(1, int(round(0.08 * fps)))  # mid smoothing
    w_mid_l = max(1, int(round(0.25 * fps)))  # subtract to form band-pass
    w_high = max(1, int(round(0.03 * fps)))   # emphasize fast transients

    slow = _smooth(env, w_bass)
    bass = slow

    mid = _smooth(env, w_mid_s) - _smooth(env, w_mid_l)
    mid = np.clip(mid, 0.0, None)

    high = env - _smooth(env, w_high)
    high = np.clip(high, 0.0, None)

    # Normalize each band independently to [0,1]
    def norm(x: np.ndarray) -> np.ndarray:
        m = float(x.max()) if x.size else 0.0
        if m <= 1e-6:
            return np.zeros_like(x, dtype=np.float32)
        return (x / m).astype(np.float32)

    bands = np.stack([norm(bass), norm(mid), norm(high)], axis=1)
    return bands.astype(np.float32), fps
