// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

/// The executable interpreter stays in the reviewed app. This envelope contains
/// an original guest program, never a downloaded replacement native engine.
public struct HaloGuestCapsule: Codable, Sendable {
    public let schema: Int
    public let runtime: String
    public let runtimeVersion: Int
    public let contentKind: String
    public let version: Int
    public let sha256: String
    public let program: Data
    public init(program: HaloGuestProgram, version: Int = 1) throws {
        try program.validate()
        let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
        let data = try encoder.encode(program)
        self.schema = 1; runtime = "halo-tiny-vm"; runtimeVersion = 1
        contentKind = "original-guest-program"; self.version = version
        self.sha256 = Self.digest(data); self.program = data
    }
    public static func digest(_ data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }
    public static func open(_ data: Data) throws -> HaloGuestProgram {
        guard data.count <= 65_536 else { throw HaloMachineError.invalidProgram }
        let c = try JSONDecoder().decode(Self.self, from: data)
        guard c.schema == 1, c.runtime == "halo-tiny-vm", c.runtimeVersion == 1,
              c.contentKind == "original-guest-program", c.version >= 1,
              c.program.count <= 32_768, c.sha256.count == 64,
              c.sha256 == digest(c.program) else { throw HaloMachineError.invalidProgram }
        let p = try JSONDecoder().decode(HaloGuestProgram.self, from: c.program)
        try p.validate(); return p
    }
}
