"""Independent arithmetic oracle and exhaustive finite-machine experiment checks."""
import struct
import unittest
from machine import (Machine, State, STATE_COUNT, ADD, HALT, INPUT, JNZ, LOAD,
                     PIXEL, READ, STORE, add2, instruction, prepare, program_checked)


def oracle(program, packed, control):
    # Independent unpacking, arithmetic, dispatch and repacking; no model calls.
    pc = packed % 4
    acc = packed // 4 % 4
    ram = [packed // 16 % 4, packed // 64 % 4]
    display = packed // 256 % 16
    halted = packed // 4096 % 2
    phase = packed // 8192 % 2
    if phase == 0 and halted == 0:
        operation, parameter = divmod(program[pc], 4)
        next_pc = (pc + 1) % 4
        if operation == 0:
            acc = parameter
        elif operation == 1:
            acc = control
        elif operation == 2:
            acc = (acc + parameter) % 4
        elif operation == 3:
            ram[parameter] = acc
        elif operation == 4:
            acc = ram[parameter]
        elif operation == 5 and acc != 0:
            next_pc = parameter
        elif operation == 6:
            bits = [(display // (2 ** i)) % 2 for i in range(4)]
            if parameter == 3:
                bits = [0] * 4
            elif parameter == 0:
                bits[acc] = 1
            elif parameter == 1:
                bits[acc] = 0
            else:
                bits[acc] = 1 - bits[acc]
            display = sum(bit * 2 ** i for i, bit in enumerate(bits))
        elif operation == 7:
            next_pc, halted = pc, 1
        pc = next_pc
    return (pc + 4 * acc + 16 * ram[0] + 64 * ram[1] + 256 * display
            + 4096 * halted + 8192 * (1 - phase))


PROGRAMS = (
    tuple(instruction(op, arg) for op, arg in [(INPUT, 0), (STORE, 0), (PIXEL, 2), (JNZ, 0)]),
    tuple(instruction(op, arg) for op, arg in [(LOAD, 3), (ADD, 2), (STORE, 1), (READ, 1)]),
    tuple(instruction(op, arg) for op, arg in [(PIXEL, 0), (PIXEL, 1), (PIXEL, 3), (HALT, 0)]),
    tuple(instruction(op, arg) for op, arg in [(READ, 0), (JNZ, 3), (LOAD, 0), (HALT, 3)]),
)


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packages = [prepare(program) for program in PROGRAMS]

    def test_gate_adder(self):
        for a in range(4):
            for b in range(4):
                self.assertEqual(add2(a, b), (a + b) % 4)

    def test_state_round_trip(self):
        for value in range(STATE_COUNT):
            self.assertEqual(State.unpack(value).packed(), value)

    def test_exhaustive_tables(self):
        for program, package in zip(PROGRAMS, self.packages):
            machine = Machine(package)
            for word in range(STATE_COUNT):
                for control in range(4):
                    actual = struct.unpack_from("<H", machine.table, 2 * (word * 4 + control))[0]
                    self.assertEqual(actual, oracle(program, word, control), (program, word, control))

    def test_runtime_is_lookup_not_transition_model(self):
        import machine as implementation
        m = Machine(self.packages[0])
        original = implementation.transition
        try:
            implementation.transition = lambda *args: self.fail("runtime called preparation model")
            expected = 0
            for control in [3, 0, 2, 1, 0, 3] * 8:
                expected = oracle(PROGRAMS[0], expected, control)
                self.assertEqual(m.tick(control).packed(), expected)
        finally:
            implementation.transition = original

    def test_clock_edges_and_halt(self):
        m = Machine(self.packages[2])
        for _ in range(8):
            m.tick(2)
        self.assertEqual(m.state.halted, 1)
        state = m.word
        for _ in range(20):
            m.tick(3)
        self.assertEqual(m.word, state)
        self.assertEqual(m.instructions, 4)
        self.assertEqual(m.ticks, 28)

    def test_real_memory_and_live_display(self):
        m = Machine(self.packages[0])
        for control in [3, 0, 2, 1]:
            old = m.state.pixels
            for _ in range(8):
                m.tick(control)
            self.assertEqual(m.state.ram0, control)
            self.assertEqual(m.state.acc, control)
            self.assertEqual(m.state.pixels, old ^ (1 << control))

    def test_save_and_continue(self):
        m = Machine(self.packages[0])
        for _ in range(11):
            m.tick(3)
        saved = m.save()
        for control in [0, 2, 3, 1] * 9:
            m.tick(control)
        first = m.save()
        n = Machine(self.packages[0])
        n.restore(saved)
        for control in [0, 2, 3, 1] * 9:
            n.tick(control)
        self.assertEqual(first, n.save())
        with self.assertRaises(ValueError):
            Machine(self.packages[1]).restore(saved)

    def test_rejections_are_atomic(self):
        m = Machine(self.packages[0])
        before = m.save()
        for value in [-1, 4, True, 1.5, "1"]:
            with self.assertRaises(ValueError):
                m.tick(value)
            self.assertEqual(before, m.save())
        for field, value in [("state", STATE_COUNT), ("ticks", -1), ("instructions", 1)]:
            bad = dict(before, **{field: value})
            with self.assertRaises(ValueError):
                m.restore(bad)
            self.assertEqual(before, m.save())
        for program in [[], [32] * 4, [True] * 4, [instruction(STORE, 2)] * 4,
                        [instruction(READ, 3)] * 4]:
            with self.assertRaises(ValueError):
                program_checked(program)
        for package in [b"", self.packages[0][:-1], self.packages[0] + b"x",
                        self.packages[0][:-1] + bytes([self.packages[0][-1] ^ 1])]:
            with self.assertRaises(ValueError):
                Machine(package)


if __name__ == "__main__":
    unittest.main(verbosity=2)
