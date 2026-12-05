"""Known x64 control-flow shapes for the read-only evidence inspector."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Scripts'))
from inspect_jsnow_object_dependencies import inspect_function


class InspectionChecks(unittest.TestCase):
    def inspect(self, hex_bytes, maximum=256):
        result = inspect_function(0x1000, [(0x1000, bytes.fromhex(hex_bytes))], maximum)
        self.assertFalse(result['executed'])
        self.assertFalse(result['admittedToPreparation'])
        return result

    def test_direct_call_is_handoff_and_continuation(self):
        result = self.inspect('e8fb0f0000c3')
        self.assertEqual([x['rva'] for x in result['instructions']], [0x1000, 0x1005])
        edge = result['controlEdges'][0]
        self.assertEqual((edge['targetRVA'], edge['kind'], edge['captured']),
                         (0x2000, 'call-handoff-not-executed', False))

    def test_both_conditional_paths_are_inspected(self):
        result = self.inspect('7501c3c3')
        self.assertEqual(sorted(x['rva'] for x in result['terminalBoundaries']), [0x1002, 0x1003])

    def test_unconditional_jump_does_not_fall_through(self):
        result = self.inspect('eb01ccc3')
        self.assertEqual([x['rva'] for x in result['instructions']], [0x1000, 0x1003])

    def test_loop_is_not_mistaken_for_a_return(self):
        result = self.inspect('ebfe')
        self.assertEqual(result['controlEdges'][0]['targetRVA'], 0x1000)
        self.assertEqual(result['terminalBoundaries'], [])

    def test_uncaptured_target_is_explicit(self):
        result = self.inspect('75f8c3')
        missing = [x for x in result['terminalBoundaries'] if x['reason'] == 'uncaptured-or-undecoded']
        self.assertEqual(missing[0]['rva'], 0xffa)

    def test_indirect_jump_is_not_guessed(self):
        result = self.inspect('ffe0c3')
        self.assertEqual(len(result['instructions']), 1)
        self.assertTrue(result['controlEdges'][0]['targetNotEstablished'])

    def test_incomplete_instruction_is_retained_as_a_stop(self):
        result = self.inspect('48')
        self.assertEqual(result['instructions'], [])
        self.assertEqual(result['terminalBoundaries'][0]['availablePrefix'], '48')

    def test_static_inspection_bound_is_explicit(self):
        result = self.inspect('9090c3', maximum=1)
        self.assertTrue(result['inspectionLimitReached'])
        self.assertEqual(len(result['instructions']), 1)

    def test_old_decoder_flag_is_not_native_support_or_a_stop(self):
        result = self.inspect('f30f100df0000000c3')
        self.assertEqual([x['rva'] for x in result['instructions']], [0x1000, 0x1008])
        self.assertEqual(result['terminalBoundaries'], [dict(rva=0x1008, reason='return')])
        self.assertTrue(result['decoderWhitelistFlags'][0]['nativeSupportNotEstablishedByThisFlag'])


if __name__ == '__main__': unittest.main()
