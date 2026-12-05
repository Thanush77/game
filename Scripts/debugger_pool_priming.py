"""Bounded debugger writes for executable-pool preparation.

Full initialization remains the deployed default. Page-touch is an explicit
experiment until the detached all-page fixture and game run pass on the phone.
"""
PAGE_BYTES = 16384
MAX_CHUNK_BYTES = 1024 * 1024
VALID_POOL_BYTES = (16384, 32 << 20, 128 << 20, 256 << 20, 512 << 20)


def writes(pool_bytes, mode='full'):
    if type(pool_bytes) is not int or pool_bytes not in VALID_POOL_BYTES:
        raise ValueError('Unsupported bounded executable pool size')
    if mode not in ('full', 'page-touch', 'none'):
        raise ValueError('Unknown priming method')
    if mode == 'none':
        # Explicit physical qualification only. Kernel zero-fill alone does
        # not establish executable-page eligibility after debugger detach.
        return
    if mode == 'page-touch':
        for offset in range(0, pool_bytes, PAGE_BYTES):
            yield offset, b'\0'
    else:
        chunk_bytes = min(pool_bytes, MAX_CHUNK_BYTES)
        zeroes = bytes(chunk_bytes)
        for offset in range(0, pool_bytes, chunk_bytes):
            yield offset, zeroes
