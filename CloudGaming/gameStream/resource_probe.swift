// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CoreMedia
import CoreVideo

@main struct ResourceProbe {
    enum Failure: Error { case failed(String) }
    static func main() throws {
        var controls = [String]()
        func check(_ ok: Bool, _ label: String) throws {
            if !ok { throw Failure.failed(label) }; controls.append(label)
        }
        func near(_ value: Any?, _ expected: Double) -> Bool {
            guard let number = value as? Double else { return false }
            return abs(number - expected) < 1e-7
        }
        var usage = HallowStreamCPUUsage(time: 100, cpuSeconds: 50, logicalCores: 6)
        try check(usage.report["appCPUPercentOfAllLogicalCores"] is NSNull, "no fabricated initial zero")
        let boundary = usage.observe(time: 101, cpuSeconds: 50.6)
        try check(near(boundary["appCPUPercentOfOneCore"], 60) &&
                  near(boundary["appCPUPercentOfAllLogicalCores"], 10), "explicit CPU denominators")
        try check(boundary["lastWindowCPUWithin10PercentAllLogicalCores"] as? Bool == true &&
                  boundary["lastWindowCPUWithin10PercentOneCore"] as? Bool == false, "10 percent denominator distinction")

        var burst = HallowStreamCPUUsage(time: 0, cpuSeconds: 0, logicalCores: 6)
        _ = burst.observe(time: 10, cpuSeconds: 0)
        let high = burst.observe(time: 11, cpuSeconds: 1.2)
        try check(near(high["appCPUPercentOfAllLogicalCores"], 1.2 / 11 / 6 * 100) &&
                  near(high["lastWindowCPUPercentOfAllLogicalCores"], 20), "low session average does not hide burst")
        try check(high["lastWindowCPUWithin10PercentAllLogicalCores"] as? Bool == false &&
                  high["cpuWindowsOver10PercentAllLogicalCores"] as? Int == 1, "over budget window recorded")
        let quiet = burst.observe(time: 12, cpuSeconds: 1.2)
        try check(near(quiet["peakWindowCPUPercentOfAllLogicalCores"], 20) &&
                  near(quiet["lastWindowCPUPercentOfAllLogicalCores"], 0), "peak survives later idle window")

        var short = HallowStreamCPUUsage(time: 0, cpuSeconds: 0, logicalCores: 1)
        let early = short.observe(time: 0.25, cpuSeconds: 0.025)
        try check(early["lastWindowCPUPercentOfOneCore"] is NSNull &&
                  early["cpuWindows"] as? Int == 0, "subwindow not promoted to interval")
        let exact = short.observe(time: 1, cpuSeconds: 0.1)
        try check(exact["lastWindowCPUWithin10PercentOneCore"] as? Bool == true, "exact 10 percent boundary")
        let duplicate = short.observe(time: 1, cpuSeconds: 0.1)
        try check(duplicate["cpuWindows"] as? Int == 1, "same timestamp does not double count")
        let failedRead = short.observe(time: 2, cpuSeconds: nil)
        try check(failedRead["cpuMeasurementState"] as? String == "unavailable" &&
                  failedRead["appCPUPercentOfOneCore"] is NSNull, "failed counter read not zero")
        let recovered = short.observe(time: 3, cpuSeconds: 0.3)
        try check(near(recovered["appCPUPercentOfOneCore"], 10) &&
                  recovered["cpuInvalidSamples"] as? Int == 1, "read recovery preserves error history")

        for (label, time, cpu) in [
            ("backward clock", -1.0, 2.0), ("counter regression", 1.0, 0.5),
            ("nonfinite clock", Double.nan, 2.0), ("nonfinite counter", 1.0, Double.infinity)
        ] {
            var counter = HallowStreamCPUUsage(time: 0, cpuSeconds: 1, logicalCores: 6)
            let result = counter.observe(time: time, cpuSeconds: cpu)
            try check(result["cpuMeasurementState"] as? String == "unavailable" &&
                      result["appCPUPercentOfAllLogicalCores"] is NSNull, label)
        }
        var absent = HallowStreamCPUUsage(time: 0, cpuSeconds: nil, logicalCores: 6)
        let absentReport = absent.observe(time: 1, cpuSeconds: 1)
        try check(absentReport["appCPUPercentOfOneCore"] is NSNull, "missing session baseline stays unqualified")
        let before = HallowStreamCPUUsage.processSeconds()
        var accumulator: UInt64 = 17
        for i in 0..<1_000_000 { accumulator = accumulator &* 1664525 &+ UInt64(i) &+ 1013904223 }
        let after = HallowStreamCPUUsage.processSeconds()
        try check(before != nil && after != nil && after! >= before! && accumulator != 0,
                  "real getrusage counter available and monotonic")

        func pixel(_ width: Int, _ height: Int) throws -> CVPixelBuffer {
            var image: CVPixelBuffer?
            let status = CVPixelBufferCreate(nil, width, height,
                kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange, nil, &image)
            guard status == kCVReturnSuccess, let image else { throw Failure.failed("pixel allocation") }
            CVBufferSetAttachment(image, kCVImageBufferColorPrimariesKey,
                                  kCVImageBufferColorPrimaries_ITU_R_709_2, .shouldPropagate)
            return image
        }
        let cache = HallowStreamDisplayFormat()
        let first = try pixel(320, 192), second = try pixel(320, 192)
        guard let a = cache.description(for: first), let b = cache.description(for: second) else {
            throw Failure.failed("format description")
        }
        try check(cache.creationCount == 1 && a === b, "compatible buffers reuse one description")
        try check(CMVideoFormatDescriptionMatchesImageBuffer(b, imageBuffer: second),
                  "reused description matches actual image")
        CVBufferSetAttachment(second, kCVImageBufferColorPrimariesKey,
                              kCVImageBufferColorPrimaries_ITU_R_2020, .shouldPropagate)
        guard let changed = cache.description(for: second) else { throw Failure.failed("changed color") }
        try check(cache.creationCount == 2 && changed !== b &&
                  CMVideoFormatDescriptionMatchesImageBuffer(changed, imageBuffer: second),
                  "color change invalidates cached description")
        let larger = try pixel(640, 360)
        guard let resized = cache.description(for: larger) else { throw Failure.failed("resized format") }
        try check(cache.creationCount == 3 && CMVideoFormatDescriptionGetDimensions(resized).width == 640,
                  "resolution change invalidates cached description")
        cache.reset(); _ = cache.description(for: larger)
        try check(cache.creationCount == 4, "session reset releases cached format")
        let report: [String: Any] = [
            "status": "PASS", "controls": controls, "controlsPassed": controls.count,
            "scope": "CPU metric arithmetic/counter guards and real Mac pixel-format reuse; not phone workload or gameplay",
            "realProcessCPUMonotonic": true, "formatDescriptionsForTwoCompatibleBuffers": 1,
            "phoneUsed": false, "gpuUtilizationMeasured": false,
            "phoneBudgetQualified": false, "gameplayQualified": false
        ]
        print(String(data: try JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]), encoding: .utf8)!)
    }
}
