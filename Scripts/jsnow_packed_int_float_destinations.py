"""Exact CVTDQ2PS self conversions for XMM0/XMM1; frozen arithmetic retained.

This offline adapter changes only the selected CPU XMM index. Admission still
requires the caller's explicit address set; no other register or memory form
is added and existing emitter results take precedence.
"""
from jsnow_packed_int_float import emit as frozen_emit


def emit(operation, address):
    destination = operation.get('reg')
    if destination not in (0, 1) or operation.get('rm') != destination:
        return None
    if operation.get('bytes') != ('0f5bc0' if destination == 0 else '0f5bc9'):
        return None
    equivalent = dict(operation, reg=0, rm=0, bytes='0f5bc0')
    lines = frozen_emit(equivalent, address)
    if lines is None or destination == 0:
        return lines
    return [line.replace('cpu->xmm[0]', 'cpu->xmm[1]') for line in lines]


def install(module, admitted_addresses):
    admitted = frozenset(admitted_addresses)
    previous = module.floating_instruction

    def extended(operation, address):
        prior = previous(operation, address)
        if prior is not None:
            return prior
        return emit(operation, address) if address in admitted else None

    module.floating_instruction = extended
    return previous
