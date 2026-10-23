import XCTest
@testable import RuntimeCore

final class HallowStreamProtocolTests: XCTestCase {
    func testControlMessagesAndSmallSamplePercentiles() throws {
        for kind: HallowStreamMessage.Kind in [.pause, .resume] {
            var control = HallowStreamMessage(kind: kind); control.sequence = 5
            var parser = HallowStreamFramer()
            XCTAssertEqual(try parser.receive(HallowStreamFramer.encode(control)).first?.kind, kind)
            control.x = 1; XCTAssertThrowsError(try control.validate())
        }
        let pair = HallowStreamTimingSummary([250, 100])
        XCTAssertEqual(pair.count, 2); XCTAssertEqual(pair.median, 175); XCTAssertEqual(pair.p95, 250)
        XCTAssertEqual(HallowStreamTimingSummary([]).count, 0)
        XCTAssertEqual(HallowStreamTimingSummary([.nan, .infinity, -1, 5]).median, 5)
        XCTAssertEqual(HallowStreamTimingSummary((1...100).map(Double.init)).p95, 95)
    }
    func frame() -> HallowStreamMessage {
        var result = HallowStreamMessage(kind: .frame); result.sequence = 42
        result.width = 1280; result.height = 720; result.data = Data(repeating: 7, count: 1000)
        return result
    }
    func testEveryNetworkSplitAndCombinedPacketsReassembleExactly() throws {
        let encoded = try HallowStreamFramer.encode(frame())
        for split in 0...encoded.count {
            var parser = HallowStreamFramer()
            let messages = try parser.receive(Data(encoded.prefix(split))) + parser.receive(Data(encoded.dropFirst(split)))
            XCTAssertEqual(messages.count, 1); XCTAssertEqual(messages[0].sequence, 42)
            XCTAssertEqual(messages[0].data, frame().data); XCTAssertEqual(parser.bufferedBytes, 0)
        }
        var parser = HallowStreamFramer()
        XCTAssertEqual(try parser.receive(encoded + encoded).count, 2)
    }
    func testOversizedAndZeroHeadersAndUntrustedInputAreRejected() throws {
        for bytes: [UInt8] in [[0, 0, 0, 0], [255, 255, 255, 255]] {
            var parser = HallowStreamFramer(); XCTAssertThrowsError(try parser.receive(Data(bytes)))
        }
        var input = HallowStreamMessage(kind: .input); input.x = Int.max
        XCTAssertThrowsError(try HallowStreamFramer.encode(input))
        var packet = frame(); packet.data = Data(repeating: 0, count: 2_097_153)
        XCTAssertThrowsError(try HallowStreamFramer.encode(packet))
        packet = frame(); packet.sentAt = .nan; XCTAssertThrowsError(try packet.validate())
        var hello = HallowStreamMessage(kind: .hello); hello.token = "wrong"
        XCTAssertThrowsError(try hello.validate())
    }
    func testPartialPayloadDoesNotPublishAFrame() throws {
        let encoded = try HallowStreamFramer.encode(frame())
        var parser = HallowStreamFramer()
        XCTAssertTrue(try parser.receive(Data(encoded.dropLast())).isEmpty)
        XCTAssertGreaterThan(parser.bufferedBytes, 0)
        XCTAssertEqual(try parser.receive(Data(encoded.suffix(1))).count, 1)
    }
}
