import SwiftUI

struct HallowLaunchView: View {
    let onReveal: () -> Void
    let onFinished: () -> Void

    @State private var origin: Date?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var meter = HallowFrameMeter()

    var body: some View {
        TimelineView(.animation) { context in
            let start = reduceMotion ? HallowIntro.drop : 0
            let _ = meter.tick(context.date, origin: origin)
            HallowIntroScene(t: max(start, origin.map { context.date.timeIntervalSince($0) } ?? 0),
                             mark: Image("HallowMark"), silhouette: Image("HallowSilhouette"), shaders: .default, calm: reduceMotion)
        }
        .ignoresSafeArea()
        .task { await play() }
    }

    @MainActor
    private func play() async {
        let director = HallowIntroDirector.shared
        director.prepare()
        let lead = 0.15
        // Reduce Motion skips the devices, fusion and tunnel and opens on the logo.
        let from = reduceMotion ? HallowIntro.drop : 0
        director.start(after: lead, from: from)
        origin = Date().addingTimeInterval(lead - from)
        try? await Task.sleep(for: .seconds(lead + HallowIntro.exitStart - from))
        onReveal()
        try? await Task.sleep(for: .seconds(HallowIntro.exitDuration))
        director.finish()
        meter.report()
        onFinished()
    }
}

/// Measures how smoothly the intro actually renders on the device, per second of the timeline.
final class HallowFrameMeter {
    private var last: Date?
    private var gaps: [(at: Double, gap: Double)] = []

    func tick(_ date: Date, origin: Date?) {
        if let last, let origin { gaps.append((date.timeIntervalSince(origin), date.timeIntervalSince(last))) }
        last = date
    }

    func report() {
        guard !gaps.isEmpty else { return }
        let slow = gaps.filter { $0.gap > 0.025 }.map { String(format: "%.0fms@%.2fs", $0.gap * 1000, $0.at) }
        var line = String(format: "frames %d, slow frames: %@; fps by second:", gaps.count, slow.joined(separator: " "))
        for second in 0..<8 {
            let slice = gaps.filter { $0.at >= Double(second) && $0.at < Double(second + 1) }.map(\.gap)
            guard !slice.isEmpty else { continue }
            line += String(format: " %d:%.0f", second, Double(slice.count) / slice.reduce(0, +))
        }
        HallowIntroDirector.log(line)
    }
}
