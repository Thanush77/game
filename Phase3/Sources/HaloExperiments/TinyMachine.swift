// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public enum HaloMachineError: Error, Equatable {
    case invalidProgram, invalidRegister, memoryBounds, branchBounds, budgetExhausted
}

/// An original, deliberately small guest ISA; not x86, Windows or Direct3D.
/// Interpreter and software rasterizer execute on the actual host CPU, without JIT.
public struct HaloGuestProgram: Codable, Equatable, Sendable {
    public var schema: Int
    public var width, height, memoryBytes: Int
    public var initialRegisters: [Int32]
    public var code: Data
    public init(schema: Int = 1, width: Int = 160, height: Int = 90,
                memoryBytes: Int = 256, initialRegisters: [Int32], code: Data) {
        self.schema = schema; self.width = width; self.height = height
        self.memoryBytes = memoryBytes; self.initialRegisters = initialRegisters; self.code = code
    }
    public func validate() throws {
        guard schema == 1, (64...320).contains(width), (36...180).contains(height),
              (1...65_536).contains(memoryBytes), initialRegisters.count == 8,
              !code.isEmpty, code.startIndex == 0, code.count <= 16_384, code.count % 4 == 0 else { throw HaloMachineError.invalidProgram }
        for i in stride(from: 0, to: code.count, by: 4) {
            let op = code[i], a = code[i+1], b = code[i+2], c = code[i+3]
            guard op <= 9 else { throw HaloMachineError.invalidProgram }
            if (1...7).contains(op), a >= 8 { throw HaloMachineError.invalidRegister }
            if [2,3,4,5,9].contains(op), b >= 8 { throw HaloMachineError.invalidRegister }
            if op == 9, a >= 8 { throw HaloMachineError.invalidRegister }
            if op == 6, b > 1 { throw HaloMachineError.invalidProgram }
            if op == 8, a >= 4 { throw HaloMachineError.invalidProgram }
            if op == 9, c >= 4 { throw HaloMachineError.invalidProgram }
        }
    }
    public static let originalGame = HaloGuestProgram(initialRegisters: [20,20,0,0,0,0,0,0], code: Data([
        6,2,0,0, 6,3,1,0, 2,0,2,0, 2,1,3,0,
        1,4,152,0, 5,0,4,0, 1,4,82,0, 5,1,4,0,
        8,0,0,0, 9,0,1,1, 4,0,7,0, 0,0,0,0,
    ]))
}

public struct HaloTinyMachine: Sendable {
    public let program: HaloGuestProgram
    public private(set) var registers: [Int32]
    public private(set) var memory: [UInt8]
    public private(set) var pixels: [UInt8]
    public private(set) var frames = 0
    public private(set) var instructions = 0
    public static let palette: [[UInt8]] = [[24,12,8,255], [250,180,70,255], [170,240,130,255], [80,70,240,255]]
    public init(program: HaloGuestProgram) throws {
        try program.validate(); self.program = program; registers = program.initialRegisters
        memory = .init(repeating: 0, count: program.memoryBytes)
        pixels = .init(repeating: 0, count: program.width * program.height * 4)
    }
    @discardableResult public mutating func frame(x: Int, y: Int, budget: Int = 256) throws -> Int {
        guard (1...4096).contains(budget) else { throw HaloMachineError.invalidProgram }
        var pc = 0, spent = 0
        // Instruction fuel alone would allow thousands of full-screen clears.
        // Charge pixel work separately so a tiny guest cannot stall the UI that way.
        var pixelBudget = program.width * program.height * 2
        // A failed guest frame cannot partially publish its state.
        let oldRegisters = registers, oldMemory = memory, oldPixels = pixels
        do {
            while spent < budget {
                guard pc >= 0, pc < program.code.count / 4 else { throw HaloMachineError.branchBounds }
                let base = pc * 4, op = program.code[base], a = Int(program.code[base+1])
                let b = Int(program.code[base+2]), c = Int(program.code[base+3])
                pc += 1; spent += 1
                switch op {
                case 0: frames += 1; instructions += spent; return spent
                case 1: registers[a] = Int32(Int16(bitPattern: UInt16(b | c << 8)))
                case 2: registers[a] = registers[a] &+ registers[b]
                case 3, 4:
                    let address = Int(registers[b])
                    guard memory.indices.contains(address) else { throw HaloMachineError.memoryBounds }
                    if op == 3 { registers[a] = Int32(memory[address]) }
                    else { memory[address] = UInt8(truncatingIfNeeded: registers[a]) }
                case 5: registers[a] = min(max(0, registers[a]), max(0, registers[b]))
                case 6: registers[a] = Int32(min(1, max(-1, b == 0 ? x : y)))
                case 7: if registers[a] != 0 { pc += Int(Int16(bitPattern: UInt16(b | c << 8))) }
                case 8:
                    let cost = program.width * program.height
                    guard pixelBudget >= cost else { throw HaloMachineError.budgetExhausted }
                    pixelBudget -= cost
                    let color = Self.palette[a]
                    for p in stride(from: 0, to: pixels.count, by: 4) {
                        for channel in 0..<4 { pixels[p+channel] = color[channel] }
                    }
                case 9:
                    let px = Int(registers[a]), py = Int(registers[b]), color = Self.palette[c]
                    // Clip before adding extents, including malicious Int32 coordinates.
                    let x0 = max(0, px), x1 = min(program.width, px + 8)
                    let y0 = max(0, py), y1 = min(program.height, py + 8)
                    if x0 < x1, y0 < y1 {
                        let cost = (x1-x0)*(y1-y0)
                        guard pixelBudget >= cost else { throw HaloMachineError.budgetExhausted }
                        pixelBudget -= cost
                        for row in y0..<y1 { for col in x0..<x1 {
                            let p = (row * program.width + col) * 4
                            for channel in 0..<4 { pixels[p+channel] = color[channel] }
                        } }
                    }
                default: throw HaloMachineError.invalidProgram
                }
            }
            throw HaloMachineError.budgetExhausted
        } catch {
            registers = oldRegisters; memory = oldMemory; pixels = oldPixels
            throw error
        }
    }
}
