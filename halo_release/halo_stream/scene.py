"""A deterministic, high-entropy test scene.

Benchmarking a video pipeline on a smooth gradient flatters it: the encoder
finds almost nothing to send and the measured bitrate is fiction. This scene is
built to be *hard* in the ways a real game is hard — a detailed texture scrolling
under perspective (every pixel changes every frame), plus sprites with sharp
edges that move independently of the camera.

It is pure numpy and fully deterministic given a seed, so two runs on different
machines encode byte-identical input.
"""
import numpy as np


class DrivingScene:
    def __init__(self, width, height, seed=0, tex=1024):
        self.w, self.h = width, height
        rng = np.random.default_rng(seed)
        # Detailed road texture: noise + lane markings + gravel speckle
        t = rng.integers(60, 120, (tex, tex, 3), dtype=np.uint8)
        t[:, tex // 2 - 6:tex // 2 + 6] = 230                      # centre line
        t[::64, :] = np.clip(t[::64, :].astype(int) + 70, 0, 255)  # seams
        spk = rng.random((tex, tex)) > 0.97
        t[spk] = 200
        self.tex = t.reshape(-1, 3)
        self.tex_n = tex

        horizon = int(height * 0.42)
        self.horizon = horizon
        ys = np.arange(horizon, height)
        # perspective: depth falls off as 1/(y - horizon)
        depth = (height * 0.9) / (ys - horizon + 1).astype(np.float64)
        xs = np.arange(width) - width / 2.0
        u = (xs[None, :] * depth[:, None] * 0.25) % tex
        v = (depth[:, None] * 48.0) % tex
        self.u = u.astype(np.int32)
        self.v_base = v
        self.ground_rows = height - horizon

        # Sky gradient with deterministic clouds
        sky = np.zeros((horizon, width, 3), np.uint8)
        g = np.linspace(170, 90, horizon).astype(np.uint8)
        sky[:, :, 0] = g[:, None]; sky[:, :, 1] = g[:, None]
        sky[:, :, 2] = np.linspace(230, 140, horizon).astype(np.uint8)[:, None]
        cl = rng.random((horizon, width)) > 0.994
        sky[cl] = 245
        self.sky = sky

        self.sprites = [(rng.integers(0, width), rng.integers(horizon, height),
                         rng.integers(20, 70), tuple(int(c) for c in rng.integers(40, 255, 3)))
                        for _ in range(7)]

    def render(self, frame_idx, speed=26.0):
        """Return (H,W,3) uint8 for the given frame index. Deterministic."""
        h, w = self.h, self.w
        img = np.empty((h, w, 3), np.uint8)
        img[:self.horizon] = self.sky
        v = (self.v_base + frame_idx * speed) % self.tex_n
        idx = (v.astype(np.int32) * self.tex_n + self.u)
        img[self.horizon:] = self.tex[idx]
        # moving sprites with hard edges
        for k, (sx, sy, ss, col) in enumerate(self.sprites):
            ph = frame_idx * (1.7 + 0.6 * k)
            x = int((sx + ph * 3) % (w - ss))
            y = int(self.horizon + (sy - self.horizon + ph * 2) % max(1, (h - self.horizon - ss)))
            img[y:y + ss, x:x + ss] = col
            img[y:y + 3, x:x + ss] = 255
        return img
