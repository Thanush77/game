"""Build the shared world's road samples from an imported camera route.

The world simulator requires at least eight road points. A short inspection
route may contain fewer than eight points at the normal 40-pose stride; in
that case interpolate along the route instead of writing an unreadable package.
This geometry is a diagnostic path, not title navigation or game logic.
"""
import numpy as np


def road_samples(path, eye_height):
    if not path:
        raise ValueError("route has no camera poses")
    p = np.asarray([item['origin'] for item in path], dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3 or not np.isfinite(p).all():
        raise ValueError("route has an invalid camera position")
    road = p[::40].copy()
    if len(road) < 8:
        steps = np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1)
        distance = np.concatenate(([0.0], np.cumsum(steps)))
        unique = np.concatenate(([True], np.diff(distance) > 1e-9))
        if distance[-1] <= 1e-9:
            raise ValueError("route needs horizontal movement for world roads")
        keys = distance[unique]
        values = p[unique]
        targets = np.linspace(0, keys[-1], 8)
        road = np.column_stack([np.interp(targets, keys, values[:, i]) for i in range(3)])
    if np.linalg.norm(np.diff(road[:, :2], axis=0), axis=1).sum() <= 1e-9:
        raise ValueError("route road is stationary")
    road[:, 2] -= eye_height
    return road.astype(np.float32)
