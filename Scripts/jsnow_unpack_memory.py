"""Version 2: exact legacy RIP-relative UNPCKLPS for XMM2 or XMM3.

Retain the sealed first helper; regenerate the same aligned/readable-m128
effect with the separately qualified destination register. No title site is
admitted unless the builder passes its explicit address set.
"""
from jsnow_unpack_low_memory import emit as low_emit


def emit(operation, address):
    if operation.get('reg') == 2:
        return low_emit(operation, address)
    if operation.get('reg') != 3:
        return None
    try:
        encoded = bytes.fromhex(operation.get('bytes', ''))
    except (TypeError, ValueError):
        return None
    if len(encoded) != 7 or encoded[:3] != b'\x0f\x14\x1d':
        return None
    equivalent = dict(operation, reg=2, bytes=(b'\x0f\x14\x15'+encoded[3:]).hex())
    lines = low_emit(equivalent, address)
    return [line.replace('cpu->xmm[2]', 'cpu->xmm[3]') for line in lines] if lines else None


def install(module, admitted_addresses):
    admitted_addresses = frozenset(admitted_addresses)
    previous = module.vector_instruction

    def extended(operation, address):
        prior = previous(operation, address)
        if prior is not None:
            return prior
        return emit(operation, address) if address in admitted_addresses else None

    module.vector_instruction = extended
    return previous
