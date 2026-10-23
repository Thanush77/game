import XCTest
@testable import RuntimeCore

final class GameLaunchTimelineTests: XCTestCase {
    func testOneClockAcrossLauncherAndGame() throws {
        let id = UUID()
        var timeline = try XCTUnwrap(GameLaunchTimeline(backend: "blink-wine", uptime: 100, runID: id))
        XCTAssertTrue(timeline.record(.localFilesReady, uptime: 101))
        XCTAssertTrue(timeline.record(.processCreated, uptime: 110, processID: 1, executable: "PlayGTAV.exe"))
        XCTAssertTrue(timeline.record(.processCreated, uptime: 125, processID: 2, executable: "GTA5.exe"))
        XCTAssertTrue(timeline.record(.runtimeFramePresented, uptime: 130))
        XCTAssertNil(timeline.gameStartScreenMilliseconds)
        XCTAssertTrue(timeline.record(.gameStartScreenPresented, uptime: 159, processID: 2, executable: "GTA5.exe"))
        XCTAssertEqual(timeline.gameStartScreenMilliseconds, 59_000)
        XCTAssertEqual(timeline.startedUptime, 100)
        XCTAssertEqual(timeline.runID, id)
        XCTAssertTrue(timeline.record(.gameWorldReady, uptime: 190, processID: 2, executable: "GTA5.exe"))
        XCTAssertEqual(timeline.gameStartScreenMilliseconds, 59_000)
    }

    func testInvalidEventsCannotInventAStartScreen() throws {
        var timeline = try XCTUnwrap(GameLaunchTimeline(backend: "blink", uptime: 10))
        XCTAssertFalse(timeline.record(.playTapped, uptime: 20))
        XCTAssertFalse(timeline.record(.gameStartScreenPresented, uptime: 20))
        XCTAssertFalse(timeline.record(.gameStartScreenPresented, uptime: 20, processID: 0, executable: "GTA5.exe"))
        XCTAssertFalse(timeline.record(.gameStartScreenPresented, uptime: 20, processID: 1, executable: ""))
        XCTAssertFalse(timeline.record(.graphicsReady, uptime: .nan))
        XCTAssertFalse(timeline.record(.graphicsReady, uptime: .infinity))
        XCTAssertFalse(timeline.record(.graphicsReady, uptime: 9))
        XCTAssertTrue(timeline.record(.graphicsReady, uptime: 15))
        XCTAssertFalse(timeline.record(.sessionCreated, uptime: 14))
        XCTAssertNil(timeline.gameStartScreenMilliseconds)
        XCTAssertEqual(timeline.events.count, 2)
    }

    func testFailureAndCancellationRetainLastPhase() throws {
        for phase in [GameLaunchTimeline.Phase.failed, .cancelled] {
            var timeline = try XCTUnwrap(GameLaunchTimeline(backend: "test", uptime: 20))
            XCTAssertTrue(timeline.record(.localFilesReady, uptime: 21))
            XCTAssertTrue(timeline.record(phase, uptime: 22))
            XCTAssertTrue(timeline.terminal)
            XCTAssertFalse(timeline.record(.gameStartScreenPresented, uptime: 23, processID: 1, executable: "GTA5.exe"))
            XCTAssertEqual(timeline.events.last?.phase, phase)
            XCTAssertNil(timeline.gameStartScreenMilliseconds)
        }
    }

    func testReportRoundTripAndBoundedLog() throws {
        var timeline = try XCTUnwrap(GameLaunchTimeline(backend: "test", uptime: 0))
        for i in 1..<127 { XCTAssertTrue(timeline.record(.processResumed, uptime: Double(i), processID: 2, executable: "child.exe")) }
        XCTAssertFalse(timeline.record(.graphicsReady, uptime: 128))
        XCTAssertTrue(timeline.record(.failed, uptime: 128))
        XCTAssertEqual(timeline.events.count, 128)
        XCTAssertEqual(timeline.events.last?.phase, .failed)
        let data = try JSONEncoder().encode(timeline)
        let restored = try JSONDecoder().decode(GameLaunchTimeline.self, from: data)
        XCTAssertEqual(restored.events, timeline.events)
        XCTAssertEqual(restored.runID, timeline.runID)
        XCTAssertNil(restored.gameStartScreenMilliseconds)
        XCTAssertNil(GameLaunchTimeline(backend: "", uptime: 1))
        XCTAssertNil(GameLaunchTimeline(backend: "test", uptime: -.infinity))
        XCTAssertNil(GameLaunchTimeline(backend: "test", uptime: -1))
    }
}
