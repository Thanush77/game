// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Darwin

struct WorldCPUSample {
    let uptimeSeconds: Double
    let processCPUSeconds: Double
    let logicalCPUCount: Int

    /// Public process accounting. Includes this process's user/system CPU time,
    /// not GPU/media ASIC energy or CPU used in other processes on its behalf.
    static func capture() throws -> WorldCPUSample {
        var usage = rusage()
        guard getrusage(RUSAGE_SELF, &usage) == 0 else {
            throw WorldFailure.invalid("cpu-accounting-unavailable")
        }
        let cpu = Double(usage.ru_utime.tv_sec) + Double(usage.ru_utime.tv_usec) / 1_000_000 +
            Double(usage.ru_stime.tv_sec) + Double(usage.ru_stime.tv_usec) / 1_000_000
        return WorldCPUSample(uptimeSeconds: ProcessInfo.processInfo.systemUptime,
            processCPUSeconds: cpu, logicalCPUCount: ProcessInfo.processInfo.activeProcessorCount)
    }
}

struct WorldCPUUsage {
    let percentOfLogicalCPUTime: Double
    let allowsWork: Bool

    /// A sampled admission decision, not preemption, a GPU budget or proof of
    /// low device power. A long-running callback can exceed the budget before
    /// the next check. Averages here cover only the explicitly bounded window.
    static func evaluate(start: WorldCPUSample, end: WorldCPUSample,
                         maximumPercent: Double = 10,
                         minimumWindowSeconds: Double = 1,
                         maximumWindowSeconds: Double = 2) throws -> WorldCPUUsage {
        let numbers = [start.uptimeSeconds, end.uptimeSeconds, start.processCPUSeconds,
            end.processCPUSeconds, maximumPercent, minimumWindowSeconds, maximumWindowSeconds]
        try worldCPURequire(numbers.allSatisfy { $0.isFinite && $0 >= 0 }, "cpu-sample")
        try worldCPURequire(start.logicalCPUCount > 0 && start.logicalCPUCount <= 256 &&
            start.logicalCPUCount == end.logicalCPUCount, "cpu-count-changed")
        try worldCPURequire(maximumPercent > 0 && maximumPercent <= 100 &&
            minimumWindowSeconds > 0 && maximumWindowSeconds >= minimumWindowSeconds,
            "cpu-policy")
        let elapsed = end.uptimeSeconds - start.uptimeSeconds
        let used = end.processCPUSeconds - start.processCPUSeconds
        try worldCPURequire(elapsed >= minimumWindowSeconds && elapsed <= maximumWindowSeconds &&
            used >= 0, "cpu-window-unavailable")
        let percent = 100 * (used / elapsed) / Double(start.logicalCPUCount)
        try worldCPURequire(percent.isFinite && percent >= 0, "cpu-percentage")
        return WorldCPUUsage(percentOfLogicalCPUTime: percent, allowsWork: percent <= maximumPercent)
    }
}

private func worldCPURequire(_ condition: Bool, _ code: String) throws {
    if !condition { throw WorldFailure.invalid(code) }
}
