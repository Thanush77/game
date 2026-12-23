import os, subprocess, numpy as np

def psnr8(a, b):
    m = np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2)
    return 99.0 if m == 0 else 10 * np.log10(255 ** 2 / m)

def encode(clip, crf, path):
    n, h, w, _ = clip.shape
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", "30", "-i", "-", "-c:v", "libx265", "-preset", "medium", "-crf", str(crf),
           "-g", str(n), "-pix_fmt", "yuv420p", "-tag:v", "hvc1", "-x265-params", "log-level=error", path]
    subprocess.run(cmd, input=np.ascontiguousarray(clip).tobytes(), check=True)
    return os.path.getsize(path)

def decode(path, n, h, w):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(n, h, w, 3)
