// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

// Version 2 alternative source, not compiled together with version 1. Its
// unchanged public names make source selection explicit; no production adapter
// or app build selects this version merely because this file exists.

// A bounded, serial session-evidence gate, not an execution engine or an oracle
// for title fidelity. Only trusted runtime/presentation/measurement adapters may
// supply these records. Fields saying “verified” require independent receipts;
// this type cannot establish their truth from a string or a frame counter.
// No present HALLOW title adapter is made playable by compiling this file.

enum WorldGameplayEvidenceError: Error, Equatable { case invalid(String) }

struct WorldGameplayIdentity: Codable, Equatable {
    let title: String
    let originalManifestSHA256: String
    let preparedPackageSHA256: String
    let engineBuildSHA256: String
    let titleProfileSHA256: String
    let workloadSHA256: String
    let graphicsSettingsSHA256: String

    fileprivate var valid: Bool {
        !title.isEmpty && title.utf8.count <= 160 &&
        !title.unicodeScalars.contains(where: { CharacterSet.controlCharacters.contains($0) }) &&
        [originalManifestSHA256, preparedPackageSHA256, engineBuildSHA256,
         titleProfileSHA256, workloadSHA256, graphicsSettingsSHA256].allSatisfy(wgeHash)
    }
}

struct WorldGameplayContext {
    enum Platform: String, Codable { case physicalIPhone, simulator, mac, ownedFixture }
    let platform: Platform
    let deviceModel: String
    let osBuild: String
    let identity: WorldGameplayIdentity
    // A signed adapter supporting this exact original build and workload, not
    // just successful upload, PE inspection, or a hand-written imitation.
    let originalTitleQualificationReceiptSHA256: String?
    let currentTelegramManifestVerified: Bool
    let requestedSettingsVerified: Bool
}

struct WorldGameplayEvidencePolicy: Codable, Equatable {
    var targetDistinctFPS = 120.0
    var maximumPresentationGapSeconds = 1.0 / 120.0 * 1.1
    var maximumCPUPercentOfLogicalTime = 10.0
    var maximumGPUBusyTimePercent = 10.0
    var minimumSessionSeconds = 5.0 * 60 * 60
    var minimumCPUWindowSeconds = 1.0
    var maximumMeasurementWindowSeconds = 2.0
    // Compare timer endpoints only. This does not forgive measured frame gaps,
    // failed windows or CPU/GPU values above their declared policy.
    var endpointToleranceSeconds = 0.000_001

    fileprivate var valid: Bool {
        let numbers = [targetDistinctFPS, maximumPresentationGapSeconds,
            maximumCPUPercentOfLogicalTime, maximumGPUBusyTimePercent,
            minimumSessionSeconds, minimumCPUWindowSeconds,
            maximumMeasurementWindowSeconds, endpointToleranceSeconds]
        return numbers.allSatisfy { $0.isFinite && $0 > 0 } &&
            targetDistinctFPS <= 1000 && maximumCPUPercentOfLogicalTime <= 100 &&
            maximumGPUBusyTimePercent <= 100 &&
            maximumMeasurementWindowSeconds >= minimumCPUWindowSeconds &&
            endpointToleranceSeconds <= 0.001
    }
}

struct WorldGameplayPresentation {
    enum Callback: String { case actuallyPresentedDrawable, submitted, decoderOutput, displayLink }
    enum Output: String { case newOriginalTitleRender, repeatedOutput, prerecorded, generatedInterpolation, fixture }
    let identity: WorldGameplayIdentity
    let uptimeSeconds: Double
    // Assigned by the renderer to a newly produced output, preserved unchanged
    // if that same output is displayed again. Never assign from displayLink.
    let renderedOutputSequence: UInt64
    let committedWorldStep: UInt64
    let callback: Callback
    let output: Output
}

struct WorldGameplayGPUWindow {
    enum Scope: String, Codable {
        // A measurement adapter must supply elapsed union-of-busy-time from a
        // real instrument. Sum of overlapping Metal command durations is not it.
        case wholeDeviceBusyTime
        case wholeAppBusyTimeIncludingComposition
        case submittedCommandDurationsOnly
        case unavailable
    }
    let startUptime: Double
    let endUptime: Double
    let busySeconds: Double?
    let scope: Scope
    let instrument: String
    let rawMeasurementReceiptSHA256: String?
}

struct WorldGameplayEvidenceReport: Codable {
    let identity: WorldGameplayIdentity
    let platform: String
    let deviceModel: String
    let osBuild: String
    let policy: WorldGameplayEvidencePolicy
    let originalTitleQualificationReceiptSHA256: String?
    let durationSeconds: Double
    let newlyPresentedOriginalFrames: UInt64
    let distinctFPSAcrossWholeSession: Double?
    let longestPresentationGapSeconds: Double
    // Consecutive accepted, distinct, actually presented outputs only. Startup
    // and trailing gaps remain covered independently by the maximum-gap gate.
    let distinctPresentationIntervalCount: UInt64
    let onTimeDistinctPresentationIntervalCount: UInt64
    let distinctPresentationIntervalDeadlineSeconds: Double
    let onTimeDistinctPresentationIntervalPercent: Double?
    let rejectedPresentations: UInt64
    let cpuWindowCount: UInt64
    let maximumCPUPercentOfOneCore: Double?
    let maximumCPUPercentOfLogicalTime: Double?
    let logicalCPUCount: Int?
    let gpuWindowCount: UInt64
    let maximumGPUBusyTimePercent: Double?
    let gpuScope: String?
    let gpuInstrument: String?
    let gpuMeasurementReceiptSHA256: String?
    let thermalSampleCount: UInt64
    let nonNominalThermalSamples: UInt64
    let minimumDurationMet: Bool
    let fiveHourContinuousDurationMet: Bool
    let originalGameAndBuildEvidenceSupplied: Bool
    let distinctPresentationPolicyMet: Bool
    let cpuTimePolicyMet: Bool
    let measuredGPUBusyTimePolicyMet: Bool
    let nominalSystemThermalStatePolicyMet: Bool
    let controlDrivenInteractionConfirmed: Bool
    let humanComfortObservationSupplied: Bool
    let humanComfortObservedUptime: Double?
    let fiveHourComfortObservationConfirmed: Bool
    let suppliedEvidenceMeetsDefinedSessionPolicy: Bool
    let unmet: [String]
    let limitations: [String]
}

struct WorldGameplayEvidence {
    enum ThermalState: String { case nominal, fair, serious, critical, unknown }

    let context: WorldGameplayContext
    let policy: WorldGameplayEvidencePolicy
    let startedAt: Double
    private var latestEventTime: Double
    private var frames: UInt64 = 0, rejectedFrames: UInt64 = 0
    private var lastPresentation: Double?, lastOutput: UInt64 = 0, lastStep: UInt64 = 0
    private var longestGap = 0.0
    private var onTimePresentationIntervals: UInt64 = 0
    // Fixed original 120 Hz goal, even if a caller supplies a lower average-FPS
    // policy. Average FPS and maximum gap cannot establish this distribution.
    private static let presentationIntervalDeadlineSeconds = 1.0 / 120.0
    private var cpuCount: UInt64 = 0, cpuLastEnd: Double?, cpuLastSeconds: Double?
    private var logicalCores: Int?, cpuMaximumOne: Double?, cpuMaximumLogical: Double?
    private var cpuInvalid = false
    private var gpuCount: UInt64 = 0, gpuLastEnd: Double?, gpuMaximum: Double?
    private var gpuScope: WorldGameplayGPUWindow.Scope?, gpuInvalid = false
    private var gpuInstrument: String?, gpuReceipt: String?
    private var thermalCount: UInt64 = 0, thermalLast: Double?, thermalFirst: Double?
    private var thermalBad: UInt64 = 0, thermalInvalid = false
    private var controlConfirmed = false, comfortObservedAt: Double?, interrupted = false
    private var finished = false

    init(context: WorldGameplayContext, startedAt: Double,
         policy: WorldGameplayEvidencePolicy = WorldGameplayEvidencePolicy()) throws {
        try wgeRequire(context.identity.valid, "identity")
        try wgeRequire(!context.deviceModel.isEmpty && context.deviceModel.utf8.count <= 160 &&
            !context.osBuild.isEmpty && context.osBuild.utf8.count <= 160, "device")
        if let receipt = context.originalTitleQualificationReceiptSHA256 {
            try wgeRequire(wgeHash(receipt), "title-receipt")
        }
        try wgeRequire(startedAt.isFinite && startedAt >= 0 && policy.valid, "policy-or-clock")
        self.context = context; self.policy = policy; self.startedAt = startedAt
        latestEventTime = startedAt
    }

    // All calls, including callbacks from other queues, must first be serialized
    // by the session owner. No pixel hashing, frame storage or growing event log.
    mutating func presented(_ record: WorldGameplayPresentation) throws {
        try open()
        guard record.identity == context.identity,
              record.uptimeSeconds.isFinite, record.uptimeSeconds >= startedAt,
              record.callback == .actuallyPresentedDrawable,
              record.output == .newOriginalTitleRender,
              record.renderedOutputSequence > lastOutput, record.committedWorldStep > 0,
              record.committedWorldStep >= lastStep,
              lastPresentation.map({ record.uptimeSeconds > $0 }) ?? true else {
            rejectedFrames += 1
            throw WorldGameplayEvidenceError.invalid("presentation-not-new-original-output")
        }
        if let previous = lastPresentation {
            // Classify the supplied quantized Double timestamps against the
            // correctly rounded absolute deadline. No endpoint tolerance or
            // jitter allowance applies: the deadline's nextUp is already late.
            if record.uptimeSeconds <= previous + Self.presentationIntervalDeadlineSeconds {
                onTimePresentationIntervals += 1
            }
        }
        longestGap = max(longestGap, record.uptimeSeconds - (lastPresentation ?? startedAt))
        frames += 1; lastOutput = record.renderedOutputSequence; lastStep = record.committedWorldStep
        lastPresentation = record.uptimeSeconds
        latestEventTime = max(latestEventTime, record.uptimeSeconds)
    }

    // Map the existing whole-app getrusage samples directly. Every interval must
    // be present, starting at session origin; missing/invalid data cannot become0.
    mutating func recordCPU(start: WorldCPUSample, end: WorldCPUSample) throws {
        try open()
        do {
            let value = try WorldCPUUsage.evaluate(start: start, end: end,
                maximumPercent: policy.maximumCPUPercentOfLogicalTime,
                minimumWindowSeconds: policy.minimumCPUWindowSeconds,
                maximumWindowSeconds: policy.maximumMeasurementWindowSeconds)
            try wgeRequire(close(start.uptimeSeconds, cpuLastEnd ?? startedAt) &&
                (logicalCores.map { $0 == start.logicalCPUCount } ?? true) &&
                (cpuLastSeconds.map { abs($0 - start.processCPUSeconds) <= 0.000_001 } ?? true) &&
                value.percentOfLogicalCPUTime <= 100.001, "cpu-coverage-or-counter")
            logicalCores = start.logicalCPUCount; cpuLastEnd = end.uptimeSeconds
            cpuLastSeconds = end.processCPUSeconds; cpuCount += 1
            cpuMaximumLogical = max(cpuMaximumLogical ?? 0, value.percentOfLogicalCPUTime)
            cpuMaximumOne = max(cpuMaximumOne ?? 0,
                value.percentOfLogicalCPUTime * Double(start.logicalCPUCount))
            latestEventTime = max(latestEventTime, end.uptimeSeconds)
        } catch { cpuInvalid = true; throw error }
    }

    mutating func recordGPU(_ window: WorldGameplayGPUWindow) throws {
        try open()
        do {
            let duration = window.endUptime - window.startUptime
            try wgeRequire(window.startUptime.isFinite && window.endUptime.isFinite &&
                close(window.startUptime, gpuLastEnd ?? startedAt) &&
                duration >= policy.minimumCPUWindowSeconds &&
                duration <= policy.maximumMeasurementWindowSeconds, "gpu-window-or-coverage")
            try wgeRequire(window.scope == .wholeDeviceBusyTime ||
                window.scope == .wholeAppBusyTimeIncludingComposition, "gpu-metric-not-utilization")
            try wgeRequire(gpuScope.map { $0 == window.scope } ?? true, "gpu-scope-changed")
            try wgeRequire(!window.instrument.isEmpty && window.instrument.utf8.count <= 160 &&
                window.rawMeasurementReceiptSHA256.map(wgeHash) == true, "gpu-instrument-or-receipt")
            try wgeRequire(gpuInstrument.map { $0 == window.instrument } ?? true,
                "gpu-instrument-changed")
            try wgeRequire(gpuReceipt.map { $0 == window.rawMeasurementReceiptSHA256 } ?? true,
                "gpu-receipt-changed")
            guard let busy = window.busySeconds, busy.isFinite, busy >= 0, busy <= duration else {
                throw WorldGameplayEvidenceError.invalid("gpu-unavailable-or-invalid")
            }
            let percent = busy / duration * 100
            gpuMaximum = max(gpuMaximum ?? 0, percent); gpuScope = window.scope
            gpuInstrument = window.instrument; gpuReceipt = window.rawMeasurementReceiptSHA256
            gpuLastEnd = window.endUptime; gpuCount += 1
            latestEventTime = max(latestEventTime, window.endUptime)
        } catch { gpuInvalid = true; throw error }
    }

    mutating func recordThermal(uptimeSeconds: Double, state: ThermalState) throws {
        try open()
        guard uptimeSeconds.isFinite, uptimeSeconds >= startedAt,
              thermalLast.map({ uptimeSeconds > $0 }) ?? true else {
            thermalInvalid = true; throw WorldGameplayEvidenceError.invalid("thermal-clock")
        }
        if let last = thermalLast {
            if uptimeSeconds - last > policy.maximumMeasurementWindowSeconds + policy.endpointToleranceSeconds {
                thermalInvalid = true
            }
        } else {
            thermalFirst = uptimeSeconds
            if !close(uptimeSeconds, startedAt) { thermalInvalid = true }
        }
        if state != .nominal { thermalBad += 1 }
        thermalLast = uptimeSeconds; thermalCount += 1
        latestEventTime = max(latestEventTime, uptimeSeconds)
    }

    // Confirm only after observing fresh user input affect this original title,
    // not after merely receiving a touch or incrementing an input counter.
    mutating func confirmControlDrivenOriginalInteraction() throws { try open(); controlConfirmed = true }

    // This is a separate human observation. A nominal OS thermal state does not
    // establish comfortable skin temperature or a “no heat” guarantee.
    mutating func confirmLongSessionComfort(uptimeSeconds: Double) throws {
        try open()
        try wgeRequire(uptimeSeconds.isFinite && uptimeSeconds >= startedAt, "comfort-clock")
        comfortObservedAt = uptimeSeconds
        latestEventTime = max(latestEventTime, uptimeSeconds)
    }

    // Backgrounding, pausing or loss of active title coverage invalidates this
    // continuous workload run; start a new run after an interruption.
    mutating func recordInterruption() throws { try open(); interrupted = true }

    mutating func finish(at uptimeSeconds: Double) throws -> WorldGameplayEvidenceReport {
        try open()
        try wgeRequire(uptimeSeconds.isFinite && uptimeSeconds > startedAt &&
            uptimeSeconds + policy.endpointToleranceSeconds >= latestEventTime, "end-clock")
        finished = true
        let duration = uptimeSeconds - startedAt
        let gap = max(longestGap, uptimeSeconds - (lastPresentation ?? startedAt))
        let fps = frames > 0 ? Double(frames) / duration : nil
        let title = context.currentTelegramManifestVerified && context.requestedSettingsVerified &&
            context.originalTitleQualificationReceiptSHA256 != nil
        let physical = context.platform == .physicalIPhone
        let long = duration >= policy.minimumSessionSeconds
        let fiveHours = duration >= 5 * 60 * 60 && !interrupted
        let comfortPolicy = comfortObservedAt.map {
            $0 - startedAt >= policy.minimumSessionSeconds
        } == true
        let fiveHourComfort = comfortObservedAt.map { $0 - startedAt >= 5 * 60 * 60 } == true
        let intervalCount = frames > 0 ? frames - 1 : 0
        let lateIntervals = intervalCount - onTimePresentationIntervals
        // Exact >=99% test without a rounded percentage or UInt64 products.
        let intervalPolicy = intervalCount > 0 && lateIntervals <= intervalCount / 100
        let intervalPercent = intervalCount > 0 ?
            100.0 * Double(onTimePresentationIntervals) / Double(intervalCount) : nil
        let cadence = frames > 1 && intervalPolicy && rejectedFrames == 0 && !interrupted &&
            (fps.map { $0 >= policy.targetDistinctFPS } ?? false) &&
            gap <= policy.maximumPresentationGapSeconds
        let cpu = cpuCount > 0 && !cpuInvalid && !interrupted &&
            cpuLastEnd.map { close($0, uptimeSeconds) } == true &&
            cpuMaximumLogical.map { $0 <= policy.maximumCPUPercentOfLogicalTime } == true
        let gpu = gpuCount > 0 && !gpuInvalid && !interrupted &&
            gpuLastEnd.map { close($0, uptimeSeconds) } == true &&
            gpuMaximum.map { $0 <= policy.maximumGPUBusyTimePercent } == true
        let thermal = thermalCount > 1 && !thermalInvalid && thermalBad == 0 && !interrupted &&
            thermalFirst.map { close($0, startedAt) } == true &&
            thermalLast.map { close($0, uptimeSeconds) } == true
        var unmet: [String] = []
        if !physical { unmet.append("not-physical-iphone-evidence") }
        if !title { unmet.append("original-title-source-runtime-settings-not-qualified") }
        if !long { unmet.append("required-continuous-duration-not-reached") }
        if !cadence { unmet.append("distinct-presentation-cadence-not-qualified") }
        if !cpu { unmet.append("whole-app-cpu-time-budget-not-qualified") }
        if !gpu { unmet.append("separate-gpu-busy-time-budget-not-qualified") }
        if !thermal { unmet.append("continuous-nominal-system-thermal-evidence-missing") }
        if !controlConfirmed { unmet.append("original-control-driven-interaction-not-confirmed") }
        if !comfortPolicy || !long { unmet.append("human-long-session-comfort-not-qualified") }
        if interrupted { unmet.append("continuous-session-interrupted") }
        return WorldGameplayEvidenceReport(identity: context.identity, platform: context.platform.rawValue,
            deviceModel: context.deviceModel, osBuild: context.osBuild, policy: policy,
            originalTitleQualificationReceiptSHA256: context.originalTitleQualificationReceiptSHA256,
            durationSeconds: duration, newlyPresentedOriginalFrames: frames,
            distinctFPSAcrossWholeSession: fps, longestPresentationGapSeconds: gap,
            distinctPresentationIntervalCount: intervalCount,
            onTimeDistinctPresentationIntervalCount: onTimePresentationIntervals,
            distinctPresentationIntervalDeadlineSeconds: Self.presentationIntervalDeadlineSeconds,
            onTimeDistinctPresentationIntervalPercent: intervalPercent,
            rejectedPresentations: rejectedFrames, cpuWindowCount: cpuCount,
            maximumCPUPercentOfOneCore: cpuMaximumOne,
            maximumCPUPercentOfLogicalTime: cpuMaximumLogical, logicalCPUCount: logicalCores,
            gpuWindowCount: gpuCount, maximumGPUBusyTimePercent: gpuMaximum,
            gpuScope: gpuScope?.rawValue, gpuInstrument: gpuInstrument,
            gpuMeasurementReceiptSHA256: gpuReceipt, thermalSampleCount: thermalCount,
            nonNominalThermalSamples: thermalBad, minimumDurationMet: long,
            fiveHourContinuousDurationMet: fiveHours,
            originalGameAndBuildEvidenceSupplied: title, distinctPresentationPolicyMet: cadence,
            cpuTimePolicyMet: cpu, measuredGPUBusyTimePolicyMet: gpu,
            nominalSystemThermalStatePolicyMet: thermal,
            controlDrivenInteractionConfirmed: controlConfirmed,
            humanComfortObservationSupplied: comfortObservedAt != nil,
            humanComfortObservedUptime: comfortObservedAt,
            fiveHourComfortObservationConfirmed: fiveHourComfort && fiveHours && thermal,
            suppliedEvidenceMeetsDefinedSessionPolicy: unmet.isEmpty, unmet: unmet,
            limitations: [
                "Supplied evidence gate only; this model does not independently verify title fidelity or instrument provenance.",
                "No current original-title runtime or actual-presentation callback is integrated by this source file.",
                "At least 99 percent of consecutive accepted distinct presentation intervals must meet the 1/120-second deadline; average FPS or a percentile summary cannot substitute for these counts.",
                "Frame deadlines classify supplied Double timestamps at their recorded precision; no unrecorded finer clock precision is inferred and endpoint tolerance does not forgive frame lateness.",
                "CPU is whole-app user+system time divided by elapsed time and logical CPU count, not hardware power.",
                "GPU busy-time occupancy is a separate scoped metric, not GPU energy or total device power.",
                "This is not a claim that 10 percent of all iPhone hardware, battery or energy was used.",
                "Nominal system thermal state and human comfort do not guarantee zero temperature rise.",
                "Results apply only to the supplied device, build, title, settings, workload and observed duration; never every AAA game."
            ])
    }

    private func close(_ a: Double, _ b: Double) -> Bool {
        a.isFinite && b.isFinite && abs(a - b) <= policy.endpointToleranceSeconds
    }
    private func open() throws { try wgeRequire(!finished, "session-already-finished") }
}

private func wgeHash(_ value: String) -> Bool {
    value.utf8.count == 64 && value.utf8.allSatisfy { (48...57).contains($0) || (97...102).contains($0) }
}
private func wgeRequire(_ condition: Bool, _ code: String) throws {
    if !condition { throw WorldGameplayEvidenceError.invalid(code) }
}
