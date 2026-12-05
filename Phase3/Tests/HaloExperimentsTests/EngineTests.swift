import XCTest
@testable import HaloExperiments

final class EngineTests: XCTestCase {
    func testFullScreenRasterWorkHasIndependentFuelAndRollsBack() throws {
        let p = HaloGuestProgram(width: 320, height: 180,
            initialRegisters: .init(repeating: 0, count: 8), code: Data([8,0,0,0,8,1,0,0,8,2,0,0,0,0,0,0]))
        var vm = try HaloTinyMachine(program: p)
        XCTAssertThrowsError(try vm.frame(x: 0, y: 0)) { XCTAssertEqual($0 as? HaloMachineError, .budgetExhausted) }
        XCTAssertTrue(vm.pixels.allSatisfy { $0 == 0 })
        XCTAssertEqual(vm.frames, 0)
    }
    func testGuestProducesKnownPixelsAndPersistentMemory() throws {
        var vm = try HaloTinyMachine(program: .originalGame)
        XCTAssertEqual(try vm.frame(x: 1, y: -1), 12)
        XCTAssertEqual(vm.registers[0], 21); XCTAssertEqual(vm.registers[1], 19)
        XCTAssertEqual(vm.memory[0], 21)
        let offset = (19 * 160 + 21) * 4
        XCTAssertEqual(Array(vm.pixels[offset..<offset+4]), HaloTinyMachine.palette[1])
        XCTAssertEqual(Array(vm.pixels[0..<4]), HaloTinyMachine.palette[0])
        for _ in 0..<400 { try vm.frame(x: -1, y: 1) }
        XCTAssertEqual(vm.registers[0], 0); XCTAssertEqual(vm.registers[1], 82)
    }
    func testMalformedGuestsAndRegistersAreRejectedBeforeExecution() {
        for bytes: [UInt8] in [[1], [255,0,0,0], [2,8,0,0], [3,0,255,0], [9,0,1,255], [6,0,2,0]] {
            let p = HaloGuestProgram(initialRegisters: .init(repeating: 0, count: 8), code: Data(bytes))
            XCTAssertThrowsError(try HaloTinyMachine(program: p))
        }
        var p = HaloGuestProgram.originalGame; p.width = Int.max
        XCTAssertThrowsError(try HaloTinyMachine(program: p))
    }
    func testGuestFaultRollsBackAndInfiniteLoopCannotEscapeFuel() throws {
        let p = HaloGuestProgram(initialRegisters: [1,0,0,0,0,0,0,0], code: Data([2,0,0,0, 7,0,255,255]))
        var vm = try HaloTinyMachine(program: p)
        XCTAssertThrowsError(try vm.frame(x: 0, y: 0, budget: 16)) { XCTAssertEqual($0 as? HaloMachineError, .budgetExhausted) }
        XCTAssertEqual(vm.registers, p.initialRegisters); XCTAssertEqual(vm.frames, 0)
        var bad = p; bad.code = Data([1,1,255,255, 4,0,1,0, 0,0,0,0])
        var fault = try HaloTinyMachine(program: bad)
        XCTAssertThrowsError(try fault.frame(x: 0, y: 0)) { XCTAssertEqual($0 as? HaloMachineError, .memoryBounds) }
        XCTAssertEqual(fault.registers, bad.initialRegisters)
    }
    func testCapsuleRejectsCorruptionAndNativeRuntimeReplacement() throws {
        let encoder = JSONEncoder(); let bytes = try encoder.encode(HaloGuestCapsule(program: .originalGame))
        XCTAssertEqual(try HaloGuestCapsule.open(bytes), .originalGame)
        var object = try JSONSerialization.jsonObject(with: bytes) as! [String: Any]
        object["sha256"] = String(repeating: "0", count: 64)
        XCTAssertThrowsError(try HaloGuestCapsule.open(JSONSerialization.data(withJSONObject: object)))
        object["runtime"] = "downloaded-native-engine"
        XCTAssertThrowsError(try HaloGuestCapsule.open(JSONSerialization.data(withJSONObject: object)))
        XCTAssertThrowsError(try HaloGuestCapsule.open(Data(repeating: 0, count: 65_537)))
    }
    func testInputPacerKeepsChangesAndReleaseWhileBoundingSilence() {
        var pacer = HaloInputPacer(); var emitted: [(Double, Int)] = []
        for i in 0..<1800 {
            let time = Double(i) / 30, x = i >= 300 && i < 600 ? 1000 : 0
            if pacer.shouldSend(x: x, y: 0, now: time) { emitted.append((time,x)) }
        }
        XCTAssertLessThan(emitted.count, 130)
        XCTAssertTrue(emitted.contains { $0.0 == 10 && $0.1 == 1000 })
        XCTAssertTrue(emitted.contains { $0.0 == 20 && $0.1 == 0 })
        for (a,b) in zip(emitted,emitted.dropFirst()) { XCTAssertLessThanOrEqual(b.0-a.0, 0.500001) }
        XCTAssertFalse(pacer.shouldSend(x: 1, y: 0, now: .nan))
        XCTAssertFalse(pacer.shouldSend(x: 1, y: 0, now: -1))
        XCTAssertFalse(pacer.shouldSend(x: 1, y: 0, now: 0))
        pacer.reset(); XCTAssertTrue(pacer.shouldSend(x: 0, y: 0, now: 0))
    }
    func testPixelWitnessDetectsCorruptionAndMetadataMismatch() {
        let bits = HaloPixelWitness.bits(frame: 99, input: 42)
        XCTAssertEqual(HaloPixelWitness.decode(bits: bits), .init(frame: 99, input: 42))
        for i in 0..<64 { XCTAssertNil(HaloPixelWitness.decode(bits: bits ^ (1 << i))) }
        XCTAssertNotEqual(HaloPixelWitness.decode(bits: bits), .init(frame: 100, input: 42))
        XCTAssertEqual(HaloPixelWitness.decode(bits: HaloPixelWitness.bits(frame: 65536, input: 65537)), .init(frame: 0, input: 1))
        let value = HaloPixelWitness.decode(width: 1280, height: 720) { x,y in
            let index = ((y-16)/8)*8 + (x-16)/8
            return (bits >> index) & 1 == 1 ? 230 : 30
        }
        XCTAssertEqual(value, .init(frame: 99, input: 42))
    }
}
