"""Only the exact reached XGETBV encoding receives a native service lowering."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'jsnow/Compiler'))
from PrepareInstructions import special_instruction


class XgetbvEmission(unittest.TestCase):
    def op(self, raw):
        return dict(opcode=257, width=4, address64=True, bytes=raw,
            operand16=0, locked=0, repeat=0, segment=0, rex=0, rexW=0,
            reg=2, rm=0, registerOperand=True, alu=2, kind=0,
            base=-1, index=-1, scale=0, ripRelative=False, displacement=0,
            immediate=0, length=len(bytes.fromhex(raw)))

    def test_reached_encoding_has_execution_semantics(self):
        self.assertIsNotNone(special_instruction(self.op('0f01d0'), 0x190012ffe))

    def test_other_control_register_encodings_stay_unsupported(self):
        for raw in ['0f01d1', 'f00f01d0', 'f30f01d0', '660f01d0', '480f01d0']:
            with self.subTest(raw=raw):
                self.assertIsNone(special_instruction(self.op(raw), 0x190012ffe))


if __name__ == '__main__':
    unittest.main()
