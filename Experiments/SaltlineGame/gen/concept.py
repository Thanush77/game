"""Mesh helpers car.py imports (the original concept.py was not kept): smoothstep, face orientation, vertex normals, box."""
import numpy as np


def sst(a, b, x):
    """Smoothstep from a to b (vectorised)."""
    t = np.clip((np.asarray(x, dtype=float) - a) / np.where(np.asarray(b) - a == 0, 1e-9, np.asarray(b) - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def face_normals(V, F):
    V = np.asarray(V, float); F = np.asarray(F, int)
    return np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])


def orient(V, F, inside):
    """Flip faces so each one's normal points away from its point in `inside` (one point per face, or one for all)."""
    F = np.array(F, int).copy()
    inside = np.asarray(inside, float)
    if inside.ndim == 1: inside = np.tile(inside, (len(F), 1))
    n = face_normals(V, F)
    c = np.asarray(V, float)[F].mean(1)
    flip = np.einsum('ij,ij->i', n, c - inside) < 0
    F[flip] = F[flip][:, ::-1]
    return F


def vnormals(V, F):
    """Area-weighted vertex normals."""
    V = np.asarray(V, float); F = np.asarray(F, int)
    n = face_normals(V, F); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def box(x0, x1, y0, y1, z0, z1):
    """Axis-aligned box: (V, F, N), faces outward."""
    V = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    F = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1],
                  [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    F = orient(V, F, V.mean(0))
    return V, F, vnormals(V, F)
