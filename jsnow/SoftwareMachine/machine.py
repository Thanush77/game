"""A complete, deliberately tiny finite computer; executed by the host Python CPU.

SM14: 2-bit PC and accumulator, two 2-bit RAM cells, four monochrome pixels,
halt latch and clock phase. Four immutable 5-bit instructions; 2-bit input bus.
This is a custom teaching machine, not an x86 CPU, GPU or hardware-free engine.
"""
from dataclasses import dataclass
import hashlib
import json
import struct

STATE_BITS = 14
INPUT_BITS = 2
STATE_COUNT = 1 << STATE_BITS
TABLE_BYTES = STATE_COUNT * (1 << INPUT_BITS) * 2
MAGIC = b"SM14"
LOAD, INPUT, ADD, STORE, READ, JNZ, PIXEL, HALT = range(8)


def bounded(value, limit, name):
    if type(value) is not int or not 0 <= value < limit:
        raise ValueError(name)
    return value


def program_checked(program):
    program = tuple(program)
    if len(program) != 4:
        raise ValueError("exactly four program words required")
    for word in program:
        bounded(word, 32, "program word")
        if word >> 2 in (STORE, READ) and word & 3 > 1:
            raise ValueError("RAM address outside the two-cell machine")
    return program


def instruction(opcode, operand=0):
    return bounded(opcode, 8, "opcode") * 4 + bounded(operand, 4, "operand")


@dataclass(frozen=True)
class State:
    pc: int = 0
    acc: int = 0
    ram0: int = 0
    ram1: int = 0
    pixels: int = 0
    halted: int = 0
    phase: int = 0

    def packed(self):
        for name in ("pc", "acc", "ram0", "ram1"):
            bounded(getattr(self, name), 4, name)
        bounded(self.pixels, 16, "pixels")
        bounded(self.halted, 2, "halted")
        bounded(self.phase, 2, "phase")
        return (self.pc | self.acc << 2 | self.ram0 << 4 | self.ram1 << 6
                | self.pixels << 8 | self.halted << 12 | self.phase << 13)

    @classmethod
    def unpack(cls, word):
        bounded(word, STATE_COUNT, "machine state")
        return cls(word & 3, word >> 2 & 3, word >> 4 & 3, word >> 6 & 3,
                   word >> 8 & 15, word >> 12 & 1, word >> 13 & 1)


def nand(a, b):
    return 1 ^ (a & b)


def xor_gate(a, b):
    shared = nand(a, b)
    return nand(nand(a, shared), nand(b, shared))


def add2(a, b):
    """Two-bit ripple adder, expressed with NAND gates; carry-out discarded."""
    a0, b0 = a & 1, b & 1
    carry = nand(nand(a0, b0), nand(a0, b0))
    return xor_gate(a0, b0) | xor_gate(xor_gate(a >> 1, b >> 1), carry) << 1


def transition(program, word, input_value):
    """Preparation model; no physical hardware or instruction is being replaced."""
    s = State.unpack(word)
    bounded(input_value, 4, "input")
    phase = 1 ^ s.phase
    if s.phase or s.halted:
        return State(s.pc, s.acc, s.ram0, s.ram1, s.pixels, s.halted, phase).packed()
    op, arg = program[s.pc] >> 2, program[s.pc] & 3
    pc, acc, r0, r1, pixels, halted = add2(s.pc, 1), s.acc, s.ram0, s.ram1, s.pixels, 0
    if op == LOAD:
        acc = arg
    elif op == INPUT:
        acc = input_value
    elif op == ADD:
        acc = add2(acc, arg)
    elif op == STORE:
        if arg == 0:
            r0 = acc
        else:
            r1 = acc
    elif op == READ:
        acc = r0 if arg == 0 else r1
    elif op == JNZ:
        if acc:
            pc = arg
    elif op == PIXEL:
        mask = 1 << acc
        if arg == 0:
            pixels |= mask
        elif arg == 1:
            pixels &= 15 ^ mask
        elif arg == 2:
            pixels ^= mask
        else:
            pixels = 0
    elif op == HALT:
        pc, halted = s.pc, 1
    else:
        raise ValueError("unsupported opcode")
    return State(pc, acc, r0, r1, pixels, halted, phase).packed()


def prepare(program):
    program = program_checked(program)
    table = bytearray(TABLE_BYTES)
    for word in range(STATE_COUNT):
        for value in range(4):
            struct.pack_into("<H", table, (word * 4 + value) * 2,
                             transition(program, word, value))
    header = {"format": "jsnow-sm14-v1", "program": list(program),
              "stateBits": STATE_BITS, "inputBits": INPUT_BITS,
              "tableSHA256": hashlib.sha256(table).hexdigest()}
    encoded = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
    return MAGIC + struct.pack("<I", len(encoded)) + encoded + table


class Machine:
    """The host must call tick. The serialized package never advances itself."""

    def __init__(self, package):
        if not isinstance(package, bytes) or len(package) < 8 or package[:4] != MAGIC:
            raise ValueError("package header")
        size = struct.unpack_from("<I", package, 4)[0]
        if size > 4096 or len(package) != 8 + size + TABLE_BYTES:
            raise ValueError("package size")
        encoded = package[8:8 + size]
        header = json.loads(encoded)
        if not isinstance(header, dict) or set(header) != {
                "format", "program", "stateBits", "inputBits", "tableSHA256"}:
            raise ValueError("package fields")
        if json.dumps(header, sort_keys=True, separators=(",", ":")).encode() != encoded:
            raise ValueError("noncanonical header")
        if (header["format"], header["stateBits"], header["inputBits"]) != (
                "jsnow-sm14-v1", STATE_BITS, INPUT_BITS):
            raise ValueError("package version")
        self.program = program_checked(header["program"])
        self.table = package[8 + size:]
        if hashlib.sha256(self.table).hexdigest() != header["tableSHA256"]:
            raise ValueError("table checksum")
        if any(value[0] >= STATE_COUNT for value in struct.iter_unpack("<H", self.table)):
            raise ValueError("out-of-range next state")
        self.package_digest = hashlib.sha256(package).hexdigest()
        self.word = 0
        self.ticks = 0
        self.instructions = 0

    @property
    def state(self):
        return State.unpack(self.word)

    def tick(self, input_value):
        bounded(input_value, 4, "input")
        if not (self.word >> 13 & 1 or self.word >> 12 & 1):
            self.instructions += 1
        self.word = struct.unpack_from("<H", self.table,
                                       (self.word * 4 + input_value) * 2)[0]
        self.ticks += 1
        return self.state

    def save(self):
        return {"packageSHA256": self.package_digest, "state": self.word,
                "ticks": self.ticks, "instructions": self.instructions}

    def restore(self, snapshot):
        if not isinstance(snapshot, dict) or set(snapshot) != {
                "packageSHA256", "state", "ticks", "instructions"}:
            raise ValueError("snapshot fields")
        if snapshot["packageSHA256"] != self.package_digest:
            raise ValueError("snapshot belongs to another prepared machine")
        word = bounded(snapshot["state"], STATE_COUNT, "saved state")
        ticks = bounded(snapshot["ticks"], 1 << 63, "saved ticks")
        instructions = bounded(snapshot["instructions"], ticks + 1, "saved instructions")
        self.word, self.ticks, self.instructions = word, ticks, instructions
