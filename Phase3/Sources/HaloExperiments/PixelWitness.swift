// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// A diagnostic in-band video stamp. It proves decoded pixels carry a frame/input
/// lineage; it does not measure screen photons or establish that a game used input.
public enum HaloPixelWitness {
    public struct Stamp: Equatable, Sendable {
        public let frame: UInt16, input: UInt16
        public init(frame: UInt16, input: UInt16) { self.frame = frame; self.input = input }
    }
    private static func crc(_ value: UInt32) -> UInt16 {
        var crc: UInt16 = 0xffff
        for i in 0..<4 {
            crc ^= UInt16((value >> (i*8)) & 255) << 8
            for _ in 0..<8 { crc = (crc & 0x8000) != 0 ? (crc &<< 1) ^ 0x1021 : crc &<< 1 }
        }
        return crc
    }
    public static func bits(frame: UInt64, input: UInt64) -> UInt64 {
        let value = UInt32(truncatingIfNeeded: frame) & 0xffff | (UInt32(truncatingIfNeeded: input) & 0xffff) << 16
        return UInt64(value) | UInt64(crc(value)) << 32 | UInt64(0xa57e) << 48
    }
    public static func decode(bits: UInt64) -> Stamp? {
        let value = UInt32(truncatingIfNeeded: bits)
        guard bits >> 48 == 0xa57e, UInt16(truncatingIfNeeded: bits >> 32) == crc(value) else { return nil }
        return .init(frame: UInt16(truncatingIfNeeded: value), input: UInt16(truncatingIfNeeded: value >> 16))
    }
    public static func decode(width: Int, height: Int, luma: (Int, Int) -> UInt8) -> Stamp? {
        guard width >= 320, height >= 180, width <= 8192, height <= 8192 else { return nil }
        var bits: UInt64 = 0
        for i in 0..<64 {
            let x = (16 + (i % 8) * 8 + 4) * width / 1280
            let y = (16 + (i / 8) * 8 + 4) * height / 720
            if luma(x,y) > 128 { bits |= 1 << i }
        }
        return decode(bits: bits)
    }
}
