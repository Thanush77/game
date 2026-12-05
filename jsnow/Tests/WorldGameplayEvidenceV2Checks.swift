// SPDX-License-Identifier: GPL-3.0-or-later
// Validator fixtures only. The synthetic context labeled physicalIPhone below
// exercises a branch; it is not device evidence, real gameplay or measurement.
import Foundation

private enum GameplayCheckError: Error { case assertion(String) }
private func require(_ value: Bool, _ message: String) throws {
    if !value { throw GameplayCheckError.assertion(message) }
}
private func rejected(_ code: String? = nil, _ body: () throws -> Void) throws {
    do { try body() }
    catch {
        if let code { try require((error as? WorldGameplayEvidenceError) == .invalid(code), "wrong rejection: \(error)") }
        return
    }
    throw GameplayCheckError.assertion("expected rejection")
}
private let digest = String(repeating: "a", count: 64)
private let otherDigest = String(repeating: "b", count: 64)
private let origin = 1000.0
private func identity(source: String = digest) -> WorldGameplayIdentity {
    WorldGameplayIdentity(title: "Owned qualification fixture; not GTA",
        originalManifestSHA256: source, preparedPackageSHA256: digest,
        engineBuildSHA256: digest, titleProfileSHA256: digest,
        workloadSHA256: digest, graphicsSettingsSHA256: digest)
}
private func shortPolicy() -> WorldGameplayEvidencePolicy {
    var policy = WorldGameplayEvidencePolicy(); policy.minimumSessionSeconds = 2
    return policy
}
private func session(platform: WorldGameplayContext.Platform = .physicalIPhone,
                     sourceVerified: Bool = true, titleReceipt: String? = digest,
                     settingsVerified: Bool = true,
                     policy: WorldGameplayEvidencePolicy = shortPolicy(),
                     startedAt: Double = origin) throws -> WorldGameplayEvidence {
    try WorldGameplayEvidence(context: WorldGameplayContext(platform: platform,
        deviceModel: "Synthetic validator device label", osBuild: "Synthetic validator OS label",
        identity: identity(), originalTitleQualificationReceiptSHA256: titleReceipt,
        currentTelegramManifestVerified: sourceVerified, requestedSettingsVerified: settingsVerified),
        startedAt: startedAt, policy: policy)
}
private func presentation(_ index: Int, time: Double? = nil,
                          callback: WorldGameplayPresentation.Callback = .actuallyPresentedDrawable,
                          output: WorldGameplayPresentation.Output = .newOriginalTitleRender,
                          source: String = digest) -> WorldGameplayPresentation {
    WorldGameplayPresentation(identity: identity(source: source),
        uptimeSeconds: time ?? origin + Double(index) / 120,
        renderedOutputSequence: UInt64(index), committedWorldStep: UInt64((index + 1) / 2),
        callback: callback, output: output)
}
private func frames(_ evidence: inout WorldGameplayEvidence, count: Int = 240) throws {
    // Supply a sequence of exactly rounded absolute deadlines. Computing each
    // timestamp independently as origin+index/120 can round some intervals up;
    // those measured intervals must not silently receive a jitter allowance.
    var time = origin
    for index in 1...count {
        time += 1.0 / 120.0
        try evidence.presented(presentation(index, time: time))
    }
}
private func cpu(_ evidence: inout WorldGameplayEvidence, start: Double = 0,
                 elapsed: Double = 1, before: Double = 10, used: Double = 0.3,
                 cores: Int = 6) throws {
    try evidence.recordCPU(start: WorldCPUSample(uptimeSeconds: origin + start,
        processCPUSeconds: before, logicalCPUCount: cores),
        end: WorldCPUSample(uptimeSeconds: origin + start + elapsed,
            processCPUSeconds: before + used, logicalCPUCount: cores))
}
private func gpu(_ evidence: inout WorldGameplayEvidence, start: Double = 0,
                 busy: Double? = 0.05,
                 scope: WorldGameplayGPUWindow.Scope = .wholeAppBusyTimeIncludingComposition,
                 receipt: String? = digest) throws {
    try evidence.recordGPU(WorldGameplayGPUWindow(startUptime: origin + start,
        endUptime: origin + start + 1, busySeconds: busy, scope: scope,
        instrument: "Synthetic validator instrument", rawMeasurementReceiptSHA256: receipt))
}
private func complete(_ evidence: inout WorldGameplayEvidence, includeGPU: Bool = true,
                      thermal: WorldGameplayEvidence.ThermalState = .nominal) throws {
    try frames(&evidence)
    try cpu(&evidence); try cpu(&evidence, start: 1, before: 10.3)
    if includeGPU { try gpu(&evidence); try gpu(&evidence, start: 1) }
    for time in 0...2 { try evidence.recordThermal(uptimeSeconds: origin + Double(time), state: thermal) }
    try evidence.confirmControlDrivenOriginalInteraction()
    try evidence.confirmLongSessionComfort(uptimeSeconds: origin + 2)
}

@main struct WorldGameplayEvidenceV2Checks {
    static func main() throws {
        var checks: [String] = []
        func test(_ name: String, _ body: () throws -> Void) throws { try body(); checks.append(name) }

        try test("complete-supplied-short-policy-is-distinct-from-five-hour-phone-result") {
            var evidence = try session(); try complete(&evidence)
            let report = try evidence.finish(at: origin + 2)
            try require(report.suppliedEvidenceMeetsDefinedSessionPolicy, "complete mathematical policy")
            try require(report.newlyPresentedOriginalFrames == 240 &&
                report.distinctFPSAcrossWholeSession == 120, "actual accepted callbacks counted")
            try require(report.distinctPresentationIntervalCount == 239 &&
                report.onTimeDistinctPresentationIntervalCount == 239 &&
                report.onTimeDistinctPresentationIntervalPercent == 100 &&
                report.distinctPresentationIntervalDeadlineSeconds == 1.0 / 120.0,
                "actual consecutive intervals and strict deadline retained")
            try require(report.cpuTimePolicyMet && report.measuredGPUBusyTimePolicyMet, "separate metrics")
            try require(abs((report.maximumCPUPercentOfLogicalTime ?? -1) - 5) < 1e-9 &&
                abs((report.maximumCPUPercentOfOneCore ?? -1) - 30) < 1e-9, "explicit CPU denominators")
            try require(!report.fiveHourContinuousDurationMet && !report.fiveHourComfortObservationConfirmed,
                "short policy never becomes five hours")
            try require(report.gpuMeasurementReceiptSHA256 == digest &&
                report.originalTitleQualificationReceiptSHA256 == digest, "retain evidence bindings")
            let decoded = try JSONDecoder().decode(WorldGameplayEvidenceReport.self,
                from: JSONEncoder().encode(report))
            try require(decoded.identity == identity() && decoded.policy == shortPolicy() &&
                decoded.distinctPresentationIntervalCount == report.distinctPresentationIntervalCount &&
                decoded.onTimeDistinctPresentationIntervalCount == report.onTimeDistinctPresentationIntervalCount &&
                decoded.distinctPresentationIntervalDeadlineSeconds == report.distinctPresentationIntervalDeadlineSeconds &&
                decoded.onTimeDistinctPresentationIntervalPercent == report.onTimeDistinctPresentationIntervalPercent,
                "report round trip")
        }
        try test("default-five-hour-gate-rejects-short-run") {
            var evidence = try session(policy: WorldGameplayEvidencePolicy()); try complete(&evidence)
            let report = try evidence.finish(at: origin + 2)
            try require(!report.minimumDurationMet && !report.fiveHourContinuousDurationMet &&
                !report.suppliedEvidenceMeetsDefinedSessionPolicy, "no short-run thermal promotion")
        }
        try test("fixture-simulator-and-mac-never-qualify-iphone") {
            for platform in [WorldGameplayContext.Platform.ownedFixture, .simulator, .mac] {
                var evidence = try session(platform: platform); try complete(&evidence)
                let report = try evidence.finish(at: origin + 2)
                try require(report.cpuTimePolicyMet && !report.suppliedEvidenceMeetsDefinedSessionPolicy &&
                    report.unmet.contains("not-physical-iphone-evidence"), "no platform promotion")
            }
        }
        try test("unverified-manifest-title-or-settings-cannot-qualify-game") {
            let contexts: [(Bool, String?, Bool)] = [(false, digest, true), (true, nil, true), (true, digest, false)]
            for (source, receipt, settings) in contexts {
                var evidence = try session(sourceVerified: source, titleReceipt: receipt, settingsVerified: settings)
                try complete(&evidence); let report = try evidence.finish(at: origin + 2)
                try require(!report.originalGameAndBuildEvidenceSupplied &&
                    !report.suppliedEvidenceMeetsDefinedSessionPolicy, "title must be qualified")
            }
        }
        try test("source-manifest-change-rejects-even-identical-sized-output") {
            var evidence = try session()
            try rejected("presentation-not-new-original-output") {
                try evidence.presented(presentation(1, source: otherDigest))
            }
            let report = try evidence.finish(at: origin + 2)
            try require(report.newlyPresentedOriginalFrames == 0 && report.rejectedPresentations == 1,
                "binding mismatch cannot count")
        }
        try test("submission-decoder-and-displaylink-are-not-screen-presentation") {
            for callback in [WorldGameplayPresentation.Callback.submitted, .decoderOutput, .displayLink] {
                var evidence = try session()
                try rejected("presentation-not-new-original-output") {
                    try evidence.presented(presentation(1, callback: callback))
                }
                try require(try evidence.finish(at: origin + 2).newlyPresentedOriginalFrames == 0,
                    "no manufactured FPS")
            }
        }
        try test("replay-interpolation-owned-fixture-and-repeated-output-do-not-count") {
            for output in [WorldGameplayPresentation.Output.repeatedOutput, .prerecorded, .generatedInterpolation, .fixture] {
                var evidence = try session()
                try rejected("presentation-not-new-original-output") {
                    try evidence.presented(presentation(1, output: output))
                }
            }
            var duplicate = try session(); try duplicate.presented(presentation(1))
            try rejected("presentation-not-new-original-output") {
                try duplicate.presented(presentation(1, time: origin + 2.0 / 120))
            }
            try require(try duplicate.finish(at: origin + 2).newlyPresentedOriginalFrames == 1, "reused token")
        }
        try test("startup-and-final-display-gaps-remain-in-whole-session-cadence") {
            var late = try session()
            for index in 1...240 { try late.presented(presentation(index, time: origin + 0.05 + Double(index) / 120)) }
            let report = try late.finish(at: origin + 2.05)
            try require(!report.distinctPresentationPolicyMet && report.longestPresentationGapSeconds > 0.05,
                "startup cannot be silently excluded")
            var early = try session(); try frames(&early)
            try require(!(try early.finish(at: origin + 2.1)).distinctPresentationPolicyMet, "tail counts")
        }
        try test("missing-gpu-data-is-unknown-not-zero") {
            var evidence = try session(); try complete(&evidence, includeGPU: false)
            let report = try evidence.finish(at: origin + 2)
            try require(report.maximumGPUBusyTimePercent == nil && !report.measuredGPUBusyTimePolicyMet &&
                !report.suppliedEvidenceMeetsDefinedSessionPolicy, "CPU cannot prove GPU budget")
        }
        try test("command-duration-unavailable-and-unsealed-gpu-records-reject") {
            for scope in [WorldGameplayGPUWindow.Scope.submittedCommandDurationsOnly, .unavailable] {
                var evidence = try session()
                try rejected("gpu-metric-not-utilization") { try gpu(&evidence, scope: scope) }
            }
            var missing = try session()
            try rejected("gpu-unavailable-or-invalid") { try gpu(&missing, busy: nil) }
            var unsealed = try session()
            try rejected("gpu-instrument-or-receipt") { try gpu(&unsealed, receipt: nil) }
        }
        try test("gpu-scope-or-raw-receipt-cannot-change-mid-run") {
            var scope = try session(); try gpu(&scope)
            try rejected("gpu-scope-changed") { try gpu(&scope, start: 1, scope: .wholeDeviceBusyTime) }
            var receipt = try session(); try gpu(&receipt)
            try rejected("gpu-receipt-changed") { try gpu(&receipt, start: 1, receipt: otherDigest) }
        }
        try test("cpu-gaps-stale-counters-and-core-count-changes-stay-invalid") {
            var gap = try session(); try cpu(&gap)
            try rejected("cpu-coverage-or-counter") { try cpu(&gap, start: 1.01, before: 10.3) }
            try cpu(&gap, start: 1, before: 10.3)
            try require(!(try gap.finish(at: origin + 2)).cpuTimePolicyMet, "later valid windows cannot erase gap")
            var count = try session(); try cpu(&count)
            try rejected("cpu-coverage-or-counter") { try cpu(&count, start: 1, before: 10.3, cores: 4) }
            var counter = try session(); try cpu(&counter)
            try rejected("cpu-coverage-or-counter") { try cpu(&counter, start: 1, before: 11) }
        }
        try test("cpu-window-spike-cannot-be-hidden-by-session-average") {
            var evidence = try session()
            try cpu(&evidence, used: 0.9)
            try cpu(&evidence, start: 1, before: 10.9, used: 0)
            let report = try evidence.finish(at: origin + 2)
            try require(!report.cpuTimePolicyMet && (report.maximumCPUPercentOfLogicalTime ?? 0) > 10,
                "average7.5percent does not hide15percent window")
        }
        try test("gpu-window-spike-and-coverage-hole-do-not-qualify") {
            var spike = try session(); try gpu(&spike, busy: 0.15); try gpu(&spike, start: 1, busy: 0)
            try require(!(try spike.finish(at: origin + 2)).measuredGPUBusyTimePolicyMet, "peak retained")
            var hole = try session(); try gpu(&hole)
            try rejected("gpu-window-or-coverage") { try gpu(&hole, start: 1.01) }
            try gpu(&hole, start: 1)
            try require(!(try hole.finish(at: origin + 2)).measuredGPUBusyTimePolicyMet, "hole stays explicit")
        }
        try test("missing-nonnominal-or-late-thermal-evidence-cannot-prove-cooling") {
            for state in [WorldGameplayEvidence.ThermalState.fair, .serious, .critical, .unknown] {
                var evidence = try session(); try complete(&evidence, thermal: state)
                let report = try evidence.finish(at: origin + 2)
                try require(!report.nominalSystemThermalStatePolicyMet && report.nonNominalThermalSamples == 3,
                    "non-nominal retained")
            }
            var late = try session()
            try late.recordThermal(uptimeSeconds: origin + 1, state: .nominal)
            try late.recordThermal(uptimeSeconds: origin + 2, state: .nominal)
            try require(!(try late.finish(at: origin + 2)).nominalSystemThermalStatePolicyMet, "origin missing")
        }
        try test("interruption-and-no-human-interaction-invalidate-run") {
            var paused = try session(); try complete(&paused); try paused.recordInterruption()
            let report = try paused.finish(at: origin + 2)
            try require(!report.suppliedEvidenceMeetsDefinedSessionPolicy && !report.cpuTimePolicyMet &&
                !report.distinctPresentationPolicyMet, "no paused-time laundering")
            var untouched = try session(); try frames(&untouched)
            try require(!(try untouched.finish(at: origin + 2)).controlDrivenInteractionConfirmed,
                "frames do not establish real interaction")
        }
        try test("identity-hash-and-policy-validation-fail-closed") {
            try rejected("title-receipt") { _ = try session(titleReceipt: "not-a-hash") }
            var policy = shortPolicy(); policy.maximumCPUPercentOfLogicalTime = .nan
            try rejected("policy-or-clock") { _ = try session(policy: policy) }
            policy = shortPolicy(); policy.targetDistinctFPS = 0
            try rejected("policy-or-clock") { _ = try session(policy: policy) }
        }
        try test("finish-cannot-precede-recorded-data-and-session-cannot-reopen") {
            var evidence = try session(); try frames(&evidence)
            try rejected("end-clock") { _ = try evidence.finish(at: origin + 1) }
            _ = try evidence.finish(at: origin + 2)
            try rejected("session-already-finished") { try evidence.presented(presentation(241)) }
            try rejected("session-already-finished") { _ = try evidence.finish(at: origin + 3) }
        }
        try test("rounded-exact-deadline-accepted-next-representable-timestamp-late") {
            // Zero checks the literal Double threshold; origin checks absolute
            // uptime quantization, where deadline subtraction need not equal it.
            for start in [0.0, origin] {
                let deadline = start + 1.0 / 120.0
                for (end, expectedOnTime) in [(deadline, UInt64(1)), (deadline.nextUp, UInt64(0))] {
                    var evidence = try session(startedAt: start)
                    try evidence.presented(presentation(1, time: start))
                    try evidence.presented(presentation(2, time: end))
                    let report = try evidence.finish(at: end)
                    try require(report.distinctPresentationIntervalCount == 1 &&
                        report.onTimeDistinctPresentationIntervalCount == expectedOnTime,
                        "classify the exact rounded deadline without broad epsilon")
                    try require(report.distinctPresentationPolicyMet == (expectedOnTime == 1),
                        "immediately over deadline fails even with sufficient average FPS and bounded gap")
                    try require(!report.suppliedEvidenceMeetsDefinedSessionPolicy,
                        "interval acceptance cannot replace independent session gates")
                }
            }
        }
        try test("exact-ninety-nine-percent-boundary-uses-integer-interval-counts") {
            // Binary-exact increments avoid hiding the ratio boundary behind
            // timestamp rounding. Slow intervals still satisfy the old gap cap.
            for (count, late, expected) in [(100, 1, true), (100, 2, false),
                                          (99, 1, false), (199, 1, true), (199, 2, false)] {
                var evidence = try session()
                var time = origin
                try evidence.presented(presentation(1, time: time))
                for index in 1...count {
                    time += index <= late ? 9.0 / 1024.0 : 1.0 / 128.0
                    try evidence.presented(presentation(index + 1, time: time))
                }
                let report = try evidence.finish(at: time)
                try require(report.distinctPresentationIntervalCount == UInt64(count) &&
                    report.onTimeDistinctPresentationIntervalCount == UInt64(count - late),
                    "retain the full interval denominator and exact numerator")
                try require((report.distinctFPSAcrossWholeSession ?? 0) >= 120 &&
                    report.longestPresentationGapSeconds <= report.policy.maximumPresentationGapSeconds,
                    "old average and gap gates independently satisfied")
                try require(report.distinctPresentationPolicyMet == expected,
                    "99 percent accepted, lower exact ratios rejected")
            }
        }
        try test("average-and-maximum-gap-cannot-hide-half-late-distinct-intervals") {
            var evidence = try session()
            try evidence.presented(presentation(1, time: origin))
            // Each pair totals 1/60 second: 8ms then about 8.667ms. The
            // average exceeds 120 counted outputs/s and every gap is below
            // the old 9.167ms cap, yet only half meet the 120Hz deadline.
            for index in 1...200 {
                let time = origin + Double(index / 2) / 60.0 + (index % 2 == 1 ? 0.008 : 0)
                try evidence.presented(presentation(index + 1, time: time))
            }
            let report = try evidence.finish(at: origin + 100.0 / 60.0)
            try require((report.distinctFPSAcrossWholeSession ?? 0) >= 120 &&
                report.longestPresentationGapSeconds < report.policy.maximumPresentationGapSeconds,
                "old acceptance predicate would admit the alternating cadence")
            try require(report.distinctPresentationIntervalCount == 200 &&
                report.onTimeDistinctPresentationIntervalCount == 100 &&
                report.onTimeDistinctPresentationIntervalPercent == 50 &&
                !report.distinctPresentationPolicyMet,
                "count actual slow distinct intervals instead of inferring from averages")
        }
        let result: [String: Any] = [
            "status": "OWNED_STRICT_120HZ_INTERVAL_EVIDENCE_V2_CHECKED_NOT_GAMEPLAY",
            "scope": "Unintegrated alternative V2 supplied-evidence validator fixtures only; no game, phone, GPU instrument or thermal run",
            "version2ProductionIntegrated": false,
            "strictIntervalDeadlineSeconds": 1.0 / 120.0,
            "requiredOnTimeIntervalPercent": 99,
            "exactAndNextRepresentableDeadlineChecked": true,
            "integerNinetyNinePercentBoundaryChecked": true,
            "averageCadenceCounterexampleRejected": true,
            "checks": checks, "count": checks.count,
            "actualOriginalGameRun": false, "actualPhoneUsed": false,
            "actual10PercentHardwareResult": false, "actual120FPSGameplay": false,
            "actualFiveHourThermalResult": false
        ]
        let bytes = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
        print(String(decoding: bytes, as: UTF8.self))
    }
}
