#!/usr/bin/env python3
"""Fit a cheap colour-only approximation; it cannot reconstruct neural detail."""
import argparse
import ctypes
import hashlib
import json
import time
from pathlib import Path

import cv2
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import lsmr


def matrix(rgb):
    x = rgb.astype(np.float64) / 255 * 16
    lo = np.minimum(x.astype(np.int64), 15)
    f = x - lo
    rows, cols, weights = [], [], []
    for r in [0, 1]:
        for g in [0, 1]:
            for b in [0, 1]:
                rows.append(np.arange(len(rgb)))
                cols.append(((lo[:, 0]+r)*17+(lo[:, 1]+g))*17+lo[:, 2]+b)
                weights.append((f[:, 0] if r else 1-f[:, 0]) * (f[:, 1] if g else 1-f[:, 1]) * (f[:, 2] if b else 1-f[:, 2]))
    return sparse.coo_matrix((np.concatenate(weights), (np.concatenate(rows), np.concatenate(cols))),
                             shape=(len(rgb), 17**3)).tocsr()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--frames', required=True, type=Path)
    p.add_argument('--native', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    a.output.mkdir(exist_ok=False)
    pairs = sorted(a.frames.glob('*-input.png'))
    split = len(pairs) // 2
    if split < 15 or not (a.frames/'receipt.json').exists():
        raise ValueError('A complete sequence of at least 30 frames is required')
    rng = np.random.default_rng(20261201)
    source, target = [], []
    for f in pairs[:split:3]:
        x = cv2.imread(str(f))[:, :, ::-1].reshape(-1, 3)
        y = cv2.imread(str(f.with_name(f.name.replace('-input', '-neural'))))[:, :, ::-1].reshape(-1, 3)
        indices = rng.choice(len(x), 2048, replace=False)
        source.append(x[indices]); target.append(y[indices])
    x, y = np.concatenate(source), np.concatenate(target)
    data = matrix(x)
    ids = np.arange(17**3).reshape(17, 17, 17)
    i0, i1 = [], []
    for axis in range(3):
        s0, s1 = [slice(None)]*3, [slice(None)]*3
        s0[axis], s1[axis] = slice(0, -1), slice(1, None)
        i0.extend(ids[tuple(s0)].reshape(-1)); i1.extend(ids[tuple(s1)].reshape(-1))
    rows = np.arange(len(i0))
    smooth = sparse.coo_matrix((np.concatenate([np.ones(len(rows)), -np.ones(len(rows))]),
        (np.concatenate([rows, rows]), np.concatenate([i0, i1]))), shape=(len(rows), 17**3)).tocsr()
    operator = sparse.vstack([data, smooth * 0.3, sparse.eye(17**3) * 0.05]).tocsr()
    residual = (y.astype(float)-x.astype(float))
    delta = []
    for c in range(3):
        rhs = np.concatenate([residual[:, c], np.zeros(smooth.shape[0]+17**3)])
        solution = lsmr(operator, rhs, atol=1e-5, btol=1e-5, maxiter=120)
        delta.append(solution[0])
    grid = np.stack(np.meshgrid(*([np.linspace(0, 255, 17)]*3), indexing='ij'), axis=-1).reshape(-1, 3)
    table = np.ascontiguousarray(np.clip(grid+np.stack(delta, axis=1), 0, 255), dtype=np.float32)
    np.save(a.output/'colour-only-lut17.npy', table)
    lib = ctypes.CDLL(str(a.native.resolve()))
    byteptr, floatptr = ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_float)
    fn = lib.jn_preview_lut17
    fn.argtypes = [byteptr, ctypes.c_size_t, floatptr, ctypes.c_size_t, byteptr]
    fn.restype = ctypes.c_int
    def apply(image, lut=table):
        image = np.ascontiguousarray(image)
        output = np.empty_like(image)
        ok = fn(image.ctypes.data_as(byteptr), image.shape[0]*image.shape[1],
            lut.ctypes.data_as(floatptr), lut.size, output.ctypes.data_as(byteptr))
        if not ok: raise RuntimeError('Native colour conversion failed')
        return output
    identity = np.ascontiguousarray(grid, dtype=np.float32)
    probe = rng.integers(0, 256, (64, 64, 3), dtype=np.uint8)
    if not np.array_equal(apply(probe, identity), probe):
        raise RuntimeError('Native identity check failed')
    # Independent Python interpolation checks channel order/rounding in C.
    expected = np.clip(np.floor(matrix(probe[:, :, ::-1].reshape(-1, 3)) @ table + .5), 0, 255).astype(np.uint8)
    actual = apply(probe)[:, :, ::-1].reshape(-1, 3)
    if np.max(np.abs(actual.astype(int)-expected)) > 1:
        raise RuntimeError('Native interpolation differs from Python reference')
    timings, heldout = [], []
    for n, f in enumerate(pairs):
        x = cv2.imread(str(f))
        teacher = cv2.imread(str(f.with_name(f.name.replace('-input', '-neural'))))
        start = time.perf_counter_ns(); result = apply(x)
        timings.append((time.perf_counter_ns()-start)/1e6)
        cv2.imwrite(str(a.output/f'{n:05}-fast.png'), result)
        if n >= split:
            heldout.append({'frame':n, 'original_to_teacher_mae':float(np.abs(x.astype(float)-teacher).mean()),
                'colour_only_to_teacher_mae':float(np.abs(result.astype(float)-teacher).mean())})
    report = {
        'status':'SINGLE_CLIP_COLOUR_APPROXIMATION_NOT_NEURAL_RECONSTRUCTION',
        'training_frames':list(range(0,split,3)), 'heldout_frame_start':split,
        'lut_float_bytes':table.nbytes,'native_cpu_ms':timings,
        'median_ms':float(np.median(timings)),'p95_ms':float(np.percentile(timings,95)),
        'heldout':heldout,'identity_bytes_exact':True,'python_reference_max_difference':int(np.max(np.abs(actual.astype(int)-expected))),
        'native_sha256':hashlib.file_digest(a.native.open('rb'),'sha256').hexdigest(),
        'neural_receipt_sha256':hashlib.file_digest((a.frames/'receipt.json').open('rb'),'sha256').hexdigest(),
        'iphone_tested':False,'dlss_equivalent':False,
        'limitations':'Colour only; no new textures, geometry or relighting. Held-out frames are later in the same short clip, not another game or scene.',
    }
    (a.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status','median_ms','p95_ms','lut_float_bytes']}),flush=True)


if __name__ == '__main__': main()
