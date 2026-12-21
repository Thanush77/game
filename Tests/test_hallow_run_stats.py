"""Exercise the production frame collector while presentation callbacks write.

This checks telemetry concurrency, not gameplay or achievable phone performance.
Run on the repository's single build lane (Swift + ThreadSanitizer on macOS).
"""
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(platform.system() == "Darwin", "uses the macOS Swift toolchain")
class RunStatsConcurrencyTests(unittest.TestCase):
    def test_actual_collector_concurrent_snapshot(self):
        app = (ROOT / "Experiments/JSNOWCells/Sources/App.swift").read_text()
        body = app[app.index("final class RunStats {"):app.index("struct BenchStep")]
        harness = r'''
import Foundation
import QuartzCore
import Darwin
// PRODUCTION_RUN_STATS
let stats = RunStats(name: "concurrency fixture", scale: 1, cells: 0)
let group = DispatchGroup()
for worker in 0..<4 {
    group.enter()
    DispatchQueue.global().async {
        defer { group.leave() }
        for i in 0..<2000 {
            let t = Double(worker * 2000 + i + 1) / 120
            stats.lock.lock()
            stats.presented.append(t); stats.drawn.append(t)
            stats.gpu.append(0.0005); stats.cellsUsed.append(0)
            stats.lock.unlock()
            if i % 500 == 0 { _ = stats.summary(drawable: (320, 180)) }
        }
    }
}
guard group.wait(timeout: .now() + 30) == .success else { fatalError("writers timed out") }
let result = stats.summary(drawable: (320, 180))
guard result["drawCalls"] as? Int == 8000, result["framesShown"] as? Int == 8000,
      result["lateFrames"] as? Int == 0, result["frameTimesFrom"] as? String == "display",
      let fps = result["framesPerSecond"] as? Double, abs(fps - 120) < 1e-6,
      let gpu = result["gpuMsMean"] as? Double, abs(gpu - 0.5) < 1e-6 else {
    fatalError("lost samples or incorrect summary: \(result)")
}
print(String(data: try JSONSerialization.data(withJSONObject: result, options: .sortedKeys), encoding: .utf8)!)
'''.replace("// PRODUCTION_RUN_STATS", body)
        with tempfile.TemporaryDirectory(prefix="hallow-stats-") as directory:
            source = Path(directory) / "Stats.swift"
            binary = Path(directory) / "stats"
            source.write_text(harness)
            compiled = subprocess.run(["xcrun", "swiftc", "-sanitize=thread", str(source), "-o", str(binary)],
                                      text=True, capture_output=True, timeout=90)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn("ThreadSanitizer", result.stderr)
            summary = json.loads(result.stdout)
            self.assertEqual(summary["drawable"], [320, 180])
            self.assertEqual(summary["drawCalls"], 8000)


if __name__ == "__main__":
    unittest.main()
