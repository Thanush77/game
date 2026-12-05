import hashlib
import json
from pathlib import Path
import struct
import unittest

from plan import (analyze, break_even_passes, required_fraction,
                  select, transfer_ms, validate_table)


class EvidenceTests(unittest.TestCase):
    folder = Path(__file__).resolve().parents[2] / "Reports/local/storage-lookup-20261017/v3"

    def setUp(self):
        self.data = (self.folder / "srgb8-v1.bin").read_bytes()
        self.manifest = json.loads((self.folder / "manifest.json").read_text())

    def test_persisted_table(self):
        self.assertLess(validate_table(self.data, self.manifest), 1e-6)

    def test_corrupt_truncated_and_wrong_format(self):
        for data in (self.data[:-1], bytes([self.data[0] ^ 1]) + self.data[1:]):
            with self.assertRaises(ValueError):
                validate_table(data, self.manifest)
        for key, value in (("algorithm", "unknown"), ("representation", "float64"),
                           ("inputColourSpace", "linear"), ("alpha", "converted")):
            with self.assertRaises(ValueError):
                validate_table(self.data, {**self.manifest, key: value})

    def test_hash_alone_cannot_approve_wrong_or_nonfinite_values(self):
        for value in (0.25, float("nan"), float("inf")):
            data = struct.pack("<f", value) + self.data[4:]
            manifest = {**self.manifest, "sha256": hashlib.sha256(data).hexdigest()}
            with self.assertRaises(ValueError):
                validate_table(data, manifest)

    def test_selector_precision_budget_and_noise(self):
        direct = dict(name="direct", medianMs=10, minimumMs=9, maximumMs=11, maxAbsoluteError=0)
        lut = dict(name="lookup", medianMs=1, minimumMs=.9, maximumMs=1.1, maxAbsoluteError=1e-4)
        def choose(tolerance, budget, table=lut):
            return select([direct, table], "direct", tolerance, budget, 1024)["selected"]
        self.assertEqual(choose(.001, 1024), "lookup")
        self.assertEqual(choose(.00001, 1024), "direct")
        self.assertEqual(choose(.001, 512), "direct")
        self.assertEqual(choose(.001, 1024, {**lut, "maximumMs": 10}), "direct")
        # A faster noisy candidate must not hide a second, convincing improvement.
        noisy = {**lut, "maximumMs": 10}
        stable = {**lut, "name": "stable", "medianMs": 2, "maximumMs": 3}
        self.assertEqual(select([direct, noisy, stable], "direct", .001, 1024, 1024)
                         ["selected"], "stable")

    def test_transfer_units_and_invalid_assumptions(self):
        self.assertEqual(transfer_ms(125000, 20, 1), 1020)
        for args in ((1024, -1, 10), (1024, 20, 0), (1024, float("nan"), 10)):
            with self.assertRaises(ValueError):
                transfer_ms(*args)

    def test_amortization_and_total_speedup_limits(self):
        self.assertEqual(break_even_passes(20, 10, 5), 5)
        self.assertIsNone(break_even_passes(20, 5, 10))
        self.assertIsNone(required_fraction(2, 10))
        self.assertAlmostEqual(required_fraction(25, 10), .9375)

    def test_actual_evidence_and_claim_boundaries(self):
        result = analyze(self.folder)
        self.assertFalse(result["telegramMeasured"])
        self.assertFalse(result["iphoneMeasured"])
        self.assertFalse(result["gameplayMeasured"])
        self.assertFalse(result["remoteComputeUsed"])
        self.assertFalse(result["networkModel"]["measured"])
        self.assertEqual(result["addition"]["selected"], "direct")
        for scenario in result["networkModel"]["scenarios"]:
            self.assertGreater(scenario["modeledTransferMs"], result["localGenerationMs"])


if __name__ == "__main__":
    unittest.main()
