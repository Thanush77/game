import hashlib
import hmac
from pathlib import Path
import tempfile
import unittest

from storage_workers import accept_result, canonical, expected, load_job, run


class WorkerTests(unittest.TestCase):
    def test_verifier_rejects_unleased_stale_duplicate_and_forged_results(self):
        jobs = {"job": {"op": "integer_sum_v1", "start": 0, "end": 10}}
        active = {"token": "current", "digest": "job"}
        good = {"token": "current", "job": "job", "value": 45}
        self.assertTrue(accept_result(good, active, {}, jobs))
        self.assertFalse(accept_result(good, None, {}, jobs))
        self.assertFalse(accept_result(good, active, {"job": good}, jobs))
        for changed in ({"token": "old"}, {"job": "other"}, {"value": 44}, {"value": True}):
            self.assertFalse(accept_result(dict(good, **changed), active, {}, jobs))

    def test_storage_rejects_corruption_and_wrong_key(self):
        job = {"op": "integer_sum_v1", "start": 0, "end": 10}
        key = b"test-key"; data = canonical(job); digest = hashlib.sha256(data).hexdigest()
        signature = hmac.digest(key, data, "sha256")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / (digest + ".json"); path.write_bytes(data)
            self.assertEqual(load_job(directory, digest, signature, key), job)
            with self.assertRaises(ValueError):
                load_job(directory, digest, signature, b"wrong")
            path.write_bytes(data + b" ")
            with self.assertRaises(ValueError):
                load_job(directory, digest, signature, key)

    def test_operation_is_bounded_data_not_arbitrary_code(self):
        for job in ({"op": "eval", "start": 0, "end": 2},
                    {"op": "integer_sum_v1", "start": True, "end": 2},
                    {"op": "integer_sum_v1", "start": 0, "end": 10**30}):
            with self.assertRaises(ValueError):
                expected(job)

    def test_one_two_four_processes_are_exact(self):
        with tempfile.TemporaryDirectory() as root:
            for count in (1, 2, 4):
                result = run(Path(root) / str(count), workers=count, end=100_000, chunk=10_000)
                self.assertTrue(result["correct"]); self.assertEqual(result["result"], 4_999_950_000)

    def test_crash_timeout_bad_result_and_duplicate_recovery(self):
        with tempfile.TemporaryDirectory() as root:
            for fault in ("crash", "stall", "wrong", "duplicate"):
                result = run(Path(root) / fault, workers=2, end=100_000, chunk=10_000, fault=fault, lease_seconds=1)
                self.assertTrue(result["correct"])
                if fault in ("wrong", "duplicate"):
                    self.assertGreater(result["rejectedResults"], 0)
                if fault != "duplicate":
                    self.assertGreater(result["retries"], 0)


if __name__ == "__main__":
    unittest.main()
