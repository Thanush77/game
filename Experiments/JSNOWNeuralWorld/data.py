"""Bounded numeric trajectories/checkpoints; never load pickled objects."""
import hashlib
import os
from pathlib import Path
import tempfile
import zipfile

import numpy as np

WIDTH, HEIGHT, CONTEXT, DT = 160, 96, 4, 0.05
EPISODE_LIMIT = 64 * 1024 * 1024


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda: f.read(1024*1024), b''): h.update(part)
    return h.hexdigest()


def _inventory(path, max_bytes):
    try:
        return _checked_inventory(path, max_bytes)
    except (OSError, EOFError, zipfile.BadZipFile, UnicodeError) as e:
        raise ValueError('Unreadable numeric archive') from e


def _checked_inventory(path, max_bytes):
    path = Path(path)
    if not 0 < path.stat().st_size <= max_bytes: raise ValueError('Array archive file bound')
    info = {}
    with zipfile.ZipFile(path) as z:
        members = z.infolist()
        if not 1 <= len(members) <= 256 or sum(x.file_size for x in members) > max_bytes:
            raise ValueError('Array archive expanded bound')
        for member in members:
            name = member.filename
            if (not name.endswith('.npy') or '/' in name or '\\' in name or
                    name[:-4] in info or member.flag_bits & 1 or
                    member.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise ValueError('Array archive member')
            with z.open(member) as f:
                version = np.lib.format.read_magic(f)
                if version == (1, 0): reader = np.lib.format.read_array_header_1_0
                elif version == (2, 0): reader = np.lib.format.read_array_header_2_0
                else: raise ValueError('Unsupported NPY version')
                shape, fortran, dtype = reader(f, max_header_size=4096)
                if dtype.hasobject or fortran or len(shape) > 5:
                    raise ValueError('Only bounded C-order numeric arrays accepted')
                count = 1
                for n in shape:
                    if type(n) is not int or not 0 <= n <= max_bytes: raise ValueError('Array dimension')
                    count *= n
                if count*dtype.itemsize + f.tell() != member.file_size:
                    raise ValueError('Array payload length')
                info[name[:-4]] = (shape, dtype)
    return info


def read_arrays(path, spec, max_bytes):
    try:
        actual = _inventory(path, max_bytes)
        expected = {k: (tuple(shape), np.dtype(dtype)) for k, (shape, dtype) in spec.items()}
        if actual != expected: raise ValueError('Array names, shapes or types differ')
        with np.load(path, allow_pickle=False) as z:
            result = {k: z[k].copy() for k in expected}
        if any(not np.isfinite(a).all() for a in result.values()): raise ValueError('Nonfinite array')
        return result
    except (OSError, EOFError, zipfile.BadZipFile, KeyError) as e:
        raise ValueError('Unreadable numeric archive') from e


def write_arrays(path, arrays):
    path = Path(path)
    for a in arrays.values():
        if a.dtype.hasobject or not np.isfinite(a).all(): raise ValueError('Invalid numeric state')
    fd, name = tempfile.mkstemp(prefix='.arrays-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            np.savez_compressed(f, **arrays)
            f.flush(); os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def validate_episode(frames, actions):
    if (frames.dtype != np.uint8 or frames.ndim != 4 or frames.shape[1:] != (HEIGHT, WIDTH, 3)
            or not 9 <= len(frames) <= 1025): raise ValueError('RGB trajectory shape/type')
    if actions.dtype != np.float32 or actions.shape != (len(frames)-1, 7):
        raise ValueError('Actions must align with frame-to-next-frame transitions')
    if (not np.isfinite(actions).all() or np.any(np.abs(actions[:, :4]) > 1)
            or not np.isin(actions[:, 4:6], [0, 1]).all()
            or not np.allclose(actions[:, 6], DT, atol=1e-8, rtol=0)):
        raise ValueError('Control range or timestep')


def load_episode(path, expected_sha):
    if sha(path) != expected_sha: raise ValueError('Trajectory integrity mismatch')
    info = _inventory(path, EPISODE_LIMIT)
    if set(info) != {'frames', 'actions'}: raise ValueError('Unexpected trajectory arrays')
    frames_shape = info['frames'][0]
    if len(frames_shape) != 4 or not 9 <= frames_shape[0] <= 1025: raise ValueError('Trajectory count')
    t = frames_shape[0]-1
    a = read_arrays(path, {'frames': ((t+1, HEIGHT, WIDTH, 3), np.uint8),
                           'actions': ((t, 7), np.float32)}, EPISODE_LIMIT)
    validate_episode(a['frames'], a['actions'])
    return a['frames'], a['actions']
