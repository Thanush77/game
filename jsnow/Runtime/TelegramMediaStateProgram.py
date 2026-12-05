# SPDX-License-Identifier: GPL-3.0-or-later
"""Experimental incremental H.264 state-program emitter, not a game executor.

No decoder, simulation, renderer, networking or benchmark runs in this module.
Its intended receiver keeps reconstructed state in its reference-picture buffer.
Telegram-side decoding, reference continuity and useful capacity are unproven.
This new implementation has not been executed or validated. Keep it out of the
HALLOW Play path until actual execution and correct state handling are established.
"""

from dataclasses import dataclass
from itertools import islice
from typing import Iterable


WIDTH = 128
HEIGHT = 48
LANES = WIDTH // 16
ROWS = HEIGHT // 16
FRAME_NUMBER_BITS = 16
FRAME_NUMBER_MODULUS = 1 << FRAME_NUMBER_BITS


class _Bits:
    def __init__(self):
        self._bits = []

    def put(self, value: int, count: int):
        if count < 0 or value < 0 or value >= 1 << count:
            raise ValueError("Invalid unsigned bit field")
        self._bits.extend((value >> shift) & 1 for shift in range(count - 1, -1, -1))

    def ue(self, value: int):
        if value < 0:
            raise ValueError("Negative unsigned Exp-Golomb value")
        encoded = value + 1
        width = encoded.bit_length()
        self.put(0, width - 1)
        self.put(encoded, width)

    def se(self, value: int):
        self.ue(2 * value - 1 if value > 0 else -2 * value)

    def align_zero(self):
        while len(self._bits) % 8:
            self.put(0, 1)

    def raw(self, data: bytes):
        if len(self._bits) % 8:
            raise ValueError("PCM samples must be byte aligned")
        for byte in data:
            self.put(byte, 8)

    def rbsp(self) -> bytes:
        self.put(1, 1)
        self.align_zero()
        return bytes(sum(self._bits[pos + bit] << (7 - bit) for bit in range(8))
                     for pos in range(0, len(self._bits), 8))


def _nal(header: int, bits: _Bits) -> bytes:
    result = bytearray([header])
    zero_count = 0
    for byte in bits.rbsp():
        if zero_count >= 2 and byte <= 3:
            result.append(3)
            zero_count = 0
        result.append(byte)
        zero_count = zero_count + 1 if byte == 0 else 0
    return bytes(result)


def _operand_bits(values: Iterable[int]) -> tuple[int, ...]:
    result = tuple(islice(values, LANES + 1))
    if len(result) != LANES or any(type(value) is not int or value not in (0, 1)
                                   for value in result):
        raise ValueError(f"Expected {LANES} integer input bits")
    return result


def _parameter_sets() -> tuple[bytes, bytes]:
    s = _Bits()
    s.put(77, 8)  # Main profile
    s.put(0, 8)
    s.put(31, 8)  # Main@3.1; not a performance claim
    s.ue(0)
    s.ue(FRAME_NUMBER_BITS - 4)
    s.ue(2)  # POC type 2: all reference pictures follow decoding order
    s.ue(4)  # keep the bounded state/input/intermediate reference window
    s.put(0, 1)  # frame_num gaps prohibited
    s.ue(LANES - 1)
    s.ue(ROWS - 1)
    s.put(1, 1)
    s.put(1, 1)
    s.put(0, 1)
    s.put(0, 1)

    p = _Bits()
    p.ue(0)
    p.ue(0)
    p.put(0, 1)  # CAVLC
    p.put(0, 1)
    p.ue(0)
    p.ue(0)
    p.ue(0)
    p.put(0, 1)  # P pictures copy without weighting
    p.put(1, 2)  # explicit B weighting
    p.se(0)
    p.se(0)
    p.se(0)
    p.put(1, 1)  # per-slice deblocking control
    p.put(0, 1)
    p.put(0, 1)
    return _nal(0x67, s), _nal(0x68, p)


@dataclass(frozen=True)
class AccessUnit:
    """NALs plus transport sequence metadata; contains no evaluated game state."""

    sequence: int
    role: str
    nals: tuple[bytes, ...]
    reference_distances: tuple[int, ...]

    def annex_b(self) -> bytes:
        return b"".join(b"\x00\x00\x00\x01" + item for item in self.nals)

    def avcc_sample(self) -> bytes:
        return b"".join(len(item).to_bytes(4, "big") + item for item in self.nals)


class TelegramMediaStateProgram:
    """Emit a bounded stateful instruction stream without evaluating its state.

    Intended receiver transition, per lane:
        T = NOR(previous_state, set_input)
        next_state = NOR(T, reset_input)
                   = (previous_state OR set_input) AND NOT reset_input

    Reset wins when both inputs are 1. All-zero controls hold the prior state.
    The sender supplies literal controls and initial state only; it never reads
    or computes the subsequent state. Eight latch lanes are a minimal reusable
    state primitive, not a Windows CPU, shader backend or AAA runtime.

    One instance belongs to one uninterrupted decoder/transport epoch. After
    delivery failure or receiver reset, abandon it. A continuation cannot be
    recovered from submitted controls; a genuine verified state checkpoint is
    required to create a replacement instance.
    """

    def __init__(self, initial_state: Iterable[int]):
        initial = _operand_bits(initial_state)
        self._sequence = 1
        self._abandoned = False
        self.parameter_sets = _parameter_sets()
        self.bootstrap = self._initial_state(initial)

    @staticmethod
    def _initial_state(initial: tuple[int, ...]) -> AccessUnit:
        b = _Bits()
        b.ue(0)
        b.ue(2)  # I slice
        b.ue(0)
        b.put(0, FRAME_NUMBER_BITS)
        b.ue(0)  # IDR id; no POC field with POC type 2
        b.put(0, 1)
        b.put(0, 1)
        b.se(0)
        b.ue(1)  # disable deblocking
        for row in range(ROWS):
            for col in range(LANES):
                b.ue(25)  # raw INITIAL state only
                b.align_zero()
                value = 64 * initial[col] if row == 0 else 0
                b.raw(bytes([value]) * 256 + bytes([128]) * 128)
        return AccessUnit(0, "initial-state", (_nal(0x65, b),), ())

    @staticmethod
    def _slice_header(sequence: int, mb: int, is_b: bool,
                      distances: tuple[int, ...]) -> _Bits:
        b = _Bits()
        b.ue(mb)
        b.ue(1 if is_b else 0)
        b.ue(0)
        b.put(sequence % FRAME_NUMBER_MODULUS, FRAME_NUMBER_BITS)
        if is_b:
            b.put(1, 1)  # direct_spatial_mv_pred_flag
        b.put(0, 1)  # one active reference per list
        for distance in distances:
            b.put(1, 1)
            b.ue(0)  # subtract from current PicNum, modulo MaxFrameNum
            b.ue(distance - 1)
            b.ue(3)
        if is_b:
            b.ue(0)
            b.ue(0)
            for _ in range(2):
                b.put(1, 1)
                b.se(-2)
                b.se(64)
                b.put(0, 1)
        b.put(0, 1)  # sliding-window reference marking
        b.se(0)
        b.ue(1)  # no deblocking; preserve arithmetic samples
        b.ue(0)  # mb_skip_run: this slice has one explicit MB
        return b

    @classmethod
    def _inputs(cls, sequence: int, set_bits: tuple[int, ...],
                reset_bits: tuple[int, ...]) -> AccessUnit:
        slices = []
        for mb in range(LANES * ROWS):
            row, col = divmod(mb, LANES)
            b = cls._slice_header(sequence, mb, False, (1,))
            if row == 0:
                # Copy prior STATE without knowing its value on the sender.
                b.ue(0)  # P_L0_16x16
                b.se(0)
                b.se(0)
                b.ue(0)  # zero residual
            else:
                b.ue(30)  # P-slice I_PCM: fresh literal control bits only
                b.align_zero()
                value = set_bits[col] if row == 1 else reset_bits[col]
                b.raw(bytes([64 * value]) * 256 + bytes([128]) * 128)
            slices.append(_nal(0x41, b))
        return AccessUnit(sequence, "new-inputs-and-copied-state", tuple(slices), (1,))

    @classmethod
    def _nor(cls, sequence: int, commit: bool) -> AccessUnit:
        distances = (1, 2) if commit else (1, 1)
        source_row_l1 = 2 if commit else 1
        slices = []
        for mb in range(LANES * ROWS):
            row = mb // LANES
            b = cls._slice_header(sequence, mb, True, distances)
            b.ue(3)  # B_Bi_16x16
            b.se(0)
            b.se(-row * 64)  # L0 source row zero
            b.se(0)
            b.se((source_row_l1 - row) * 64)
            b.ue(0)  # ZERO residual; no locally calculated answer
            slices.append(_nal(0x41, b))
        return AccessUnit(sequence, "next-state" if commit else "intermediate",
                          tuple(slices), distances)

    def next_tick(self, set_input: Iterable[int], reset_input: Iterable[int]
                  ) -> tuple[AccessUnit, AccessUnit, AccessUnit]:
        if self._abandoned:
            raise RuntimeError("Decoder epoch abandoned; a verified checkpoint is required")
        set_bits, reset_bits = _operand_bits(set_input), _operand_bits(reset_input)
        sequence = self._sequence
        # Construct all units before advancing the transport counter. This is
        # emission, not receiver execution, acknowledgement or durable commit.
        units = (self._inputs(sequence, set_bits, reset_bits),
                 self._nor(sequence + 1, False), self._nor(sequence + 2, True))
        self._sequence += 3
        return units

    def abandon(self):
        self._abandoned = True
