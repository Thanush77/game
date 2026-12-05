# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary320x240/15Hz media control. All pixels are literal, not remote logic.

Uses the established original bit writer in an isolated module instance; never
changes the state-program module or its source. IDRs occur every three seconds;
intervening P pictures just copy the preceding literal picture. No game state
or answer is evaluated on either side of this transport control.
"""
import importlib.util
from pathlib import Path
import sys


class LiteralVideoControl:
    WIDTH = 320
    HEIGHT = 240
    RATE = 15

    def __init__(self):
        name = '_jsnow_literal_media_bits'
        spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name('TelegramMediaStateProgram.py'))
        self.bits = importlib.util.module_from_spec(spec)
        sys.modules[name] = self.bits
        spec.loader.exec_module(self.bits)
        self.bits.WIDTH, self.bits.HEIGHT = self.WIDTH, self.HEIGHT
        self.bits.LANES, self.bits.ROWS = self.WIDTH // 16, self.HEIGHT // 16
        self.parameter_sets = self.bits._parameter_sets()
        self.counter = 0

    def frame(self, literal_bits=None):
        index = self.counter
        if index % 45 == 0:
            if literal_bits is None:
                raise ValueError('Literal input required for control IDR')
            literal_bits = self.bits._operand_bits(literal_bits)
            unit = self.bits.TelegramMediaStateProgram._initial_state(literal_bits)
        else:
            if literal_bits is not None:
                raise ValueError('No literal changes between control IDRs')
            b = self.bits._Bits()
            b.ue(0)  # first_mb_in_slice
            b.ue(0)  # P slice
            b.ue(0)  # PPS
            b.put(index % 45, 16)
            b.put(0, 1)  # default reference counts
            b.put(0, 1)  # default L0, previous literal picture
            b.put(0, 1)  # sliding-window marking
            b.se(0)
            b.ue(1)  # no deblocking
            b.ue(self.bits.LANES * self.bits.ROWS)  # all macroblocks P-skip
            unit = self.bits.AccessUnit(index % 45, 'literal-copy-control', (self.bits._nal(0x41, b),), (1,))
        self.counter += 1
        return unit
