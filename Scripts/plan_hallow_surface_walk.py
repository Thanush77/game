#!/usr/bin/env python3
"""Find a conservative inspection walk through an already imported surface.

This only checks the supplied mesh, not missing objects or a game's collision
and navigation data. It does not create or claim playable game behavior.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from prepare_hallow_gta_surface_view import floor_at

INCHES_PER_METRE = 39.37


def segment_hits(triangles, start, end):
    """Two-sided finite segment/triangle intersection, endpoints excluded."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    direction = np.asarray(end, dtype=float) - start
    edge1, edge2 = b-a, c-a
    h = np.cross(np.broadcast_to(direction, edge2.shape), edge2)
    det = np.einsum('ij,ij->i', edge1, h)
    good = np.abs(det) > 1e-8
    inv = np.divide(1.0, det, out=np.zeros_like(det), where=good)
    s = np.asarray(start) - a
    u = np.einsum('ij,ij->i', s, h) * inv
    q = np.cross(s, edge1)
    v = np.einsum('j,ij->i', direction, q) * inv
    t = np.einsum('ij,ij->i', edge2, q) * inv
    return bool(np.any(good & (u >= 0) & (v >= 0) & (u+v <= 1) & (t > 1e-5) & (t < 1-1e-5)))


def candidate_walk(triangles, start_eye, direction, *, metres=20, step_metres=1):
    """Follow floors and reject steep steps and sampled body obstructions."""
    start_eye = np.asarray(start_eye, dtype=float)
    direction = np.asarray(direction, dtype=float)
    if (start_eye.shape != (3,) or direction.shape != (2,) or
            not np.isfinite(start_eye).all() or not np.isfinite(direction).all() or
            np.linalg.norm(direction) < 1e-9 or not (0 < step_metres <= metres <= 100)):
        raise ValueError('invalid walk parameters')
    direction /= np.linalg.norm(direction)
    radius = 0.25 * INCHES_PER_METRE
    normal = np.array([-direction[1], direction[0]]) * radius
    floor = floor_at(triangles, *start_eye[:2], start_eye[2])
    positions = [[*start_eye[:2], floor + 64.0]]
    reason = 'distance limit'
    for index in range(1, int(metres / step_metres) + 1):
        xy = start_eye[:2] + direction * index * step_metres * INCHES_PER_METRE
        try:
            next_floor = floor_at(triangles, *xy, floor + 0.4 * INCHES_PER_METRE)
        except ValueError:
            reason = 'no floor within step limit'; break
        if abs(next_floor-floor) > 0.4 * INCHES_PER_METRE:
            reason = 'floor step too high'; break
        # Three parallel lines at two heights approximate, but do not certify,
        # a body volume. They can miss thin obstacles between sample lines.
        prev_xy = np.asarray(positions[-1][:2])
        blocked = False
        for side in (np.zeros(2), normal, -normal):
            for height in (0.35, 1.45):
                z0, z1 = floor + height * INCHES_PER_METRE, next_floor + height * INCHES_PER_METRE
                if segment_hits(triangles, np.r_[prev_xy+side, z0], np.r_[xy+side, z1]):
                    blocked = True; break
            if blocked: break
        if blocked:
            reason = 'mesh obstruction'; break
        # Head clearance at each sampled endpoint; this does not check the
        # whole swept volume or account for geometry absent from the subset.
        if segment_hits(triangles, np.r_[xy, next_floor+0.4*INCHES_PER_METRE],
                        np.r_[xy, next_floor+1.85*INCHES_PER_METRE]):
            reason = 'head clearance'; break
        floor = next_floor
        positions.append([*xy, floor+64.0])
    return {'positions': positions, 'reason': reason, 'metres': (len(positions)-1)*step_metres}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    world_path, geometry_path = args.work/'world.json', args.work/'world.npz'
    world = json.loads(world_path.read_text())
    with np.load(geometry_path, allow_pickle=False) as z:
        triangles = np.concatenate([z[f'v{i}'][z[f'f{i}']] for i in range(len(z['parts']))]).astype(np.float64)
    start = np.asarray(world['route']['path'][0]['origin'], dtype=float)
    low, high = triangles.min(axis=1), triangles.max(axis=1)
    extent = 22*INCHES_PER_METRE
    near = ((high[:, 0] >= start[0]-extent) & (low[:, 0] <= start[0]+extent) &
            (high[:, 1] >= start[1]-extent) & (low[:, 1] <= start[1]+extent) &
            (high[:, 2] >= start[2]-4*INCHES_PER_METRE) & (low[:, 2] <= start[2]+2*INCHES_PER_METRE))
    triangles = triangles[near]
    if not len(triangles): raise ValueError('no nearby geometry')
    directions = [(1,0), (-1,0), (0,1), (0,-1)]
    candidates = [candidate_walk(triangles, start, d) for d in directions]
    best = max(range(len(candidates)), key=lambda i: candidates[i]['metres'])
    result = {'status':'MESH_INSPECTION_ROUTE_NOT_GAMEPLAY', 'sourceWorldSHA256':hashlib.sha256(world_path.read_bytes()).hexdigest(),
              'sourceGeometrySHA256':hashlib.sha256(geometry_path.read_bytes()).hexdigest(),
              'nearbyTriangles':len(triangles), 'directions':directions, 'candidates':candidates, 'selected':best,
              'limitations':['missing scene objects', 'sampled body rays, not swept collision', 'no GTA navigation or behavior'],
              'gameplay':False, 'originalGameModified':False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as f: json.dump(result, f, indent=2); f.write('\n')
    print(json.dumps({'nearbyTriangles':len(triangles), 'lengthsMetres':[x['metres'] for x in candidates],
                      'stopReasons':[x['reason'] for x in candidates], 'selected':best}))


if __name__ == '__main__': main()
