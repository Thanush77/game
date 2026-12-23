import Foundation

/// One clock from the actual Play action to presentation. A runtime/desktop
/// frame is deliberately recorded separately from an identified game screen.
public struct GameLaunchTimeline: Codable, Sendable {
    public enum Phase: String, Codable, Sendable {
        case playTapped, localFilesReady, waitingForPreparation
        case sessionCreated, processCreated, processResumed, gameEntryReached
        case graphicsReady, runtimeFramePresented, gameStartScreenPresented
        case gameWorldReady, cancelled, failed
    }

    public struct Event: Codable, Sendable, Equatable {
        public let phase: Phase
        public let elapsedMilliseconds: Double
        public let processID: UInt32?
        public let executable: String?
    }

    public let runID: UUID
    public let backend: String
    public let startedUptime: Double
    public private(set) var events: [Event]
    public private(set) var terminal = false

    public init?(backend: String, uptime: Double = ProcessInfo.processInfo.systemUptime,
                 runID: UUID = UUID()) {
        guard !backend.isEmpty, backend.utf8.count <= 128, uptime.isFinite, uptime >= 0 else { return nil }
        self.runID = runID
        self.backend = backend
        startedUptime = uptime
        events = [Event(phase: .playTapped, elapsedMilliseconds: 0, processID: nil, executable: nil)]
    }

    /// Serialized by the session/UI owner. Invalid or backwards timestamps
    /// leave the record untouched. The bounded log cannot grow with polling.
    @discardableResult
    public mutating func record(_ phase: Phase, uptime: Double = ProcessInfo.processInfo.systemUptime,
                                processID: UInt32? = nil, executable: String? = nil) -> Bool {
        let ending = phase == .failed || phase == .cancelled
        // Reserve the final slot for failure/cancellation so a full diagnostic
        // log cannot discard the reason a launch stopped.
        guard !terminal, phase != .playTapped, events.count < (ending ? 128 : 127),
              uptime.isFinite, uptime >= startedUptime,
              executable.map({ !$0.isEmpty && $0.utf8.count <= 1024 }) ?? true else { return false }
        let elapsed = (uptime - startedUptime) * 1000
        guard elapsed.isFinite, elapsed >= (events.last?.elapsedMilliseconds ?? 0) else { return false }
        if phase == .processCreated || phase == .processResumed || phase == .gameEntryReached ||
            phase == .gameStartScreenPresented || phase == .gameWorldReady {
            guard let processID, processID > 0, let executable, !executable.isEmpty else { return false }
        }
        events.append(Event(phase: phase, elapsedMilliseconds: elapsed, processID: processID, executable: executable))
        terminal = ending
        return true
    }

    /// This is a recorded endpoint, not offline/distribution qualification.
    /// The presenter must identify the real game process and visible frame;
    /// .runtimeFramePresented cannot populate this value.
    public var gameStartScreenMilliseconds: Double? {
        events.first(where: { $0.phase == .gameStartScreenPresented })?.elapsedMilliseconds
    }
}
