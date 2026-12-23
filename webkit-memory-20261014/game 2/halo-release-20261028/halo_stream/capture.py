"""Frame sources for the render host.

In production the frames come from the machine with the real GPU. Two ways in:

  * `ScreenCapture` — grab the display with ffmpeg's platform capture input
    (avfoundation on macOS, ddagrab/gdigrab on Windows, x11grab on Linux). This
    works with *any* game, unmodified, which is the whole point: the game does
    not need to know it is being streamed.

  * `SceneSource` — the deterministic synthetic scene, for measurement.

A real integration would instead hook the game's swapchain (Present/ flush) and
hand the GPU surface straight to the encoder, skipping the copy to system memory.
That is faster, but it is per-game work; screen capture is universal.
"""
import sys
import numpy as np


class SceneSource:
    def __init__(self, width, height, seed=1, prerender=90):
        from .scene import DrivingScene
        sc = DrivingScene(width, height, seed=seed)
        self.frames = [sc.render(i) for i in range(prerender)]
        self.i = 0

    def read(self):
        f = self.frames[self.i % len(self.frames)]
        self.i += 1
        return f


class ScreenCapture:
    """Capture the display as RGB frames via ffmpeg's platform input."""

    def __init__(self, width, height, fps=60, device=None):
        import av
        if device is None:
            device = {"darwin": "1:", "win32": "desktop", "linux": ":0.0"}.get(
                sys.platform, "1:")
        fmt = {"darwin": "avfoundation", "win32": "gdigrab",
               "linux": "x11grab"}.get(sys.platform, "avfoundation")
        opts = {"framerate": str(fps), "video_size": f"{width}x{height}"}
        if fmt == "avfoundation":
            opts["capture_cursor"] = "0"
            opts["pixel_format"] = "uyvy422"
        self.container = av.open(device, format=fmt, options=opts)
        self.stream = self.container.streams.video[0]
        self.stream.thread_type = "AUTO"
        self.w, self.h = width, height

    def read(self):
        for frame in self.container.decode(self.stream):
            img = frame.to_ndarray(format="rgb24")
            if img.shape[0] != self.h or img.shape[1] != self.w:
                img = np.ascontiguousarray(img[:self.h, :self.w])
            return img
        return None

    def close(self):
        self.container.close()
