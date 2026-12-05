// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Darwin

/// Whole-app process CPU time, with explicit denominators and interval peaks.
/// This does not measure device-wide CPU, GPU, temperature or gameplay FPS.
struct HallowStreamCPUUsage {
    private struct Sample { let time: Double, cpu: Double }
    private let origin: Sample?
    private let logicalCores: Int
    private let minimumWindow: Double
    private var last: Sample?, window: Sample?
    private var cumulative: Double?, interval: Double?, peak: Double?
    private var intervalSeconds: Double?, intervalEnd: Double?
    private var windows = 0, overOneCore = 0, overAllCores = 0, invalidSamples = 0
    private var state = "unmeasured"
    static let targetPercent = 10.0

    init(time: Double, cpuSeconds: Double?, logicalCores: Int, minimumWindow: Double = 1) {
        precondition(logicalCores > 0 && minimumWindow.isFinite && minimumWindow > 0)
        self.logicalCores = logicalCores; self.minimumWindow = minimumWindow
        if time.isFinite, time >= 0, let cpuSeconds, cpuSeconds.isFinite, cpuSeconds >= 0 {
            let sample = Sample(time: time, cpu: cpuSeconds)
            origin = sample; last = sample; window = sample
        } else { origin = nil; last = nil; window = nil; state = "unavailable" }
    }
    static func processSeconds() -> Double? {
        var value = rusage()
        guard getrusage(RUSAGE_SELF, &value) == 0 else { return nil }
        return Double(value.ru_utime.tv_sec) + Double(value.ru_stime.tv_sec)
            + Double(value.ru_utime.tv_usec + value.ru_stime.tv_usec) / 1_000_000
    }
    mutating func observe(time: Double, cpuSeconds: Double?) -> [String: Any] {
        guard let origin, let last, let window, time.isFinite, let cpuSeconds,
              cpuSeconds.isFinite, time >= last.time, cpuSeconds >= last.cpu,
              time != last.time || cpuSeconds == last.cpu else {
            state = "unavailable"; cumulative = nil; invalidSamples += 1
            return report
        }
        if time == last.time { return report }
        let elapsed = time - origin.time
        let percent = (cpuSeconds - origin.cpu) / elapsed * 100
        let span = time - window.time
        let windowPercent = span > 0 ? (cpuSeconds - window.cpu) / span * 100 : 0
        guard percent.isFinite, windowPercent.isFinite else {
            state = "unavailable"; cumulative = nil; invalidSamples += 1
            return report
        }
        self.last = Sample(time: time, cpu: cpuSeconds)
        cumulative = percent; state = "measured"
        if span >= minimumWindow {
            interval = windowPercent; intervalSeconds = span; intervalEnd = elapsed
            peak = max(peak ?? 0, windowPercent); windows += 1
            if windowPercent > Self.targetPercent + 1e-9 { overOneCore += 1 }
            if windowPercent / Double(logicalCores) > Self.targetPercent + 1e-9 { overAllCores += 1 }
            self.window = self.last
        }
        return report
    }
    var report: [String: Any] {
        func value<T>(_ optional: T?) -> Any { optional.map { $0 as Any } ?? NSNull() }
        return [
            "cpuMeasurementState": state,
            "appCPUPercentOfOneCore": value(cumulative),
            "appCPUPercentOfAllLogicalCores": value(cumulative.map { $0 / Double(logicalCores) }),
            "lastWindowCPUPercentOfOneCore": value(interval),
            "lastWindowCPUPercentOfAllLogicalCores": value(interval.map { $0 / Double(logicalCores) }),
            "peakWindowCPUPercentOfOneCore": value(peak),
            "peakWindowCPUPercentOfAllLogicalCores": value(peak.map { $0 / Double(logicalCores) }),
            "lastWindowSeconds": value(intervalSeconds), "lastWindowEndSeconds": value(intervalEnd),
            "lastWindowCPUWithin10PercentOneCore": value(interval.map { $0 <= Self.targetPercent + 1e-9 }),
            "lastWindowCPUWithin10PercentAllLogicalCores": value(interval.map { $0 / Double(logicalCores) <= Self.targetPercent + 1e-9 }),
            "cpuWindows": windows, "cpuWindowsOver10PercentOneCore": overOneCore,
            "cpuWindowsOver10PercentAllLogicalCores": overAllCores, "cpuInvalidSamples": invalidSamples,
            "cpuNormalizationLogicalCores": logicalCores, "cpuTargetPercent": Self.targetPercent,
            "cpuMinimumWindowSeconds": minimumWindow,
            "cpuScope": "whole-app getrusage user+system CPU; one-core and initial logical-core-capacity denominators; active-session intervals; not device-wide CPU or GPU"
        ]
    }
}
