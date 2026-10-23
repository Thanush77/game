import Foundation
import XCTest
@testable import RuntimeCore

private actor RangeTransportFixture: TelegramRangeTransport {
    var prefix: Int64 = 4
    var payload = Data([1, 2, 3, 4])
    var calls: [String] = []
    var blockDownload = false
    var waiter: CheckedContinuation<Void, Never>?
    func configure(prefix: Int64, payload: Data = Data([1, 2, 3, 4]), blocked: Bool = false) {
        self.prefix = prefix; self.payload = payload; blockDownload = blocked
    }
    func unblock() { waiter?.resume(); waiter = nil }
    func recordedCalls() -> [String] { calls }
    func isWaiting() -> Bool { waiter != nil }
    func downloadRange(fileID: Int32, offset: Int64, length: Int64) async throws {
        calls.append("download:\(fileID):\(offset):\(length)")
        if blockDownload { await withCheckedContinuation { waiter = $0 } }
    }
    func downloadedPrefix(fileID: Int32, offset: Int64) async throws -> Int64 { calls.append("prefix"); return prefix }
    func readDownloadedRange(fileID: Int32, offset: Int64, length: Int64) async throws -> Data { calls.append("read"); return payload }
    func finishRange(fileID: Int32) async { calls.append("finish") }
}

final class TelegramRangeReaderTests: XCTestCase {
    func testLargeOffsetVerifiedBeforeReadAndExactBytesReturned() async throws {
        let transport = RangeTransportFixture(), offset: Int64 = 5 * 1024 * 1024 * 1024
        let reader = TelegramRangeReader(transport: transport)
        let data = try await reader.read(fileID: 7, fileSize: offset + 4, offset: offset, length: 4)
        XCTAssertEqual(data, Data([1, 2, 3, 4]))
        let calls = await transport.recordedCalls()
        XCTAssertEqual(calls, ["download:7:\(offset):4", "prefix", "read", "finish"])
    }
    func testUnavailablePrefixNeverReadsPartialOrSparseGarbage() async throws {
        let transport = RangeTransportFixture()
        await transport.configure(prefix: 3)
        let reader = TelegramRangeReader(transport: transport)
        do {
            _ = try await reader.read(fileID: 7, fileSize: 4, offset: 0, length: 4)
            XCTFail("Incomplete range accepted")
        } catch { XCTAssertEqual(error as? TelegramRangeReader.Failure, .unavailable) }
        let calls = await transport.recordedCalls()
        XCTAssertEqual(calls, ["download:7:0:4", "prefix", "finish"])
        // A failed read releases the lease; a subsequent read can succeed.
        await transport.configure(prefix: 4)
        let data = try await reader.read(fileID: 7, fileSize: 4, offset: 0, length: 4)
        XCTAssertEqual(data.count, 4)
    }
    func testShortReadFailsAndReleasesLease() async throws {
        let transport = RangeTransportFixture()
        await transport.configure(prefix: 4, payload: Data([1]))
        do {
            _ = try await TelegramRangeReader(transport: transport).read(fileID: 7, fileSize: 4, offset: 0, length: 4)
            XCTFail("Short read accepted")
        } catch { XCTAssertEqual(error as? TelegramRangeReader.Failure, .shortRead) }
        let calls = await transport.recordedCalls()
        XCTAssertEqual(calls.last, "finish")
    }
    func testInvalidAndEmptyRangesDoNotUseNetwork() async throws {
        let transport = RangeTransportFixture(), reader = TelegramRangeReader(transport: RangeTransportFixture())
        let checked = TelegramRangeReader(transport: transport)
        let invalid: [(Int32, Int64, Int64, Int64)] = [
            (0, 4, 0, 4), (7, 0, 0, 0), (7, 4, -1, 1), (7, 4, 3, 2),
            (7, Int64.max, 0, 1), (7, 20_000_000, 0, TelegramRangeReader.maximumReadBytes + 1),
            (7, 4, 0, -1), (7, 4, Int64.max, 4)]
        for (id, size, offset, length) in invalid {
            do { _ = try await checked.read(fileID: id, fileSize: size, offset: offset, length: length); XCTFail("Invalid range accepted") }
            catch { XCTAssertEqual(error as? TelegramRangeReader.Failure, .invalidRange) }
        }
        let empty = try await checked.read(fileID: 7, fileSize: 4, offset: 4, length: 0)
        XCTAssertTrue(empty.isEmpty)
        let calls = await transport.recordedCalls(); XCTAssertTrue(calls.isEmpty)
        _ = reader
    }
    func testConcurrentReadCannotReplaceActiveDownloadAndCancellationReleasesIt() async throws {
        let transport = RangeTransportFixture(); await transport.configure(prefix: 4, blocked: true)
        let reader = TelegramRangeReader(transport: transport)
        let first = Task { try await reader.read(fileID: 7, fileSize: 4, offset: 0, length: 4) }
        for _ in 0..<1000 {
            if await transport.isWaiting() { break }
            await Task.yield()
        }
        let waiting = await transport.isWaiting(); XCTAssertTrue(waiting)
        do { _ = try await reader.read(fileID: 8, fileSize: 4, offset: 0, length: 4); XCTFail("Overlapping range accepted") }
        catch { XCTAssertEqual(error as? TelegramRangeReader.Failure, .busy) }
        first.cancel(); await transport.unblock()
        do { _ = try await first.value; XCTFail("Cancellation ignored") } catch { XCTAssertTrue(error is CancellationError) }
        let calls = await transport.recordedCalls(); XCTAssertEqual(calls, ["download:7:0:4", "finish"])
        await transport.configure(prefix: 4)
        let data = try await reader.read(fileID: 8, fileSize: 4, offset: 0, length: 4)
        XCTAssertEqual(data.count, 4)
    }
}
