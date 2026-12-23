import Foundation

public enum GameStatus: String, Codable, Sendable {
    case notInstalled = "NOT INSTALLED", imported = "IMPORTED", ready = "READY", running = "RUNNING", error = "ERROR"
}

public struct RuntimeCapability: Codable, Sendable {
    public let component: String
    public let status: String
    public let detail: String
    public init(_ component: String, _ status: String, _ detail: String) {
        self.component = component; self.status = status; self.detail = detail
    }
}

public enum RuntimeCoordinator {
    /// Describes linked components, not a verdict for any imported game. The
    /// application selects this only when built with the native Wine host.
    public static let wineCapabilities: [RuntimeCapability] = [
        .init("PE loader", "WINE INTEGRATED", "Wine maps guest images, imports, relocations and TLS; coverage depends on the executable."),
        .init("Windows compatibility", "WINE INTEGRATED", "Original Windows console and D3D11 workloads passed on the development iPhone."),
        .init("x86-64 engine", "FEX INTEGRATED", "Guest x86-64 execution is translated within this app process."),
        .init("ARM64 backend", "DEVICE TESTED", "Original fixture workloads executed on the development iPhone."),
        .init("JIT", "MAC PREPARATION REQUIRED", "Each process launch needs a debugger-prepared executable pool; phone-only preparation is unavailable."),
        .init("Graphics translator", "DXMT INTEGRATED", "Original D3D11 pixel-readback and 300-frame presentation tests passed. Game rendering remains unverified."),
        .init("Audio / input", "GAME TEST REQUIRED", "Guest audio and controls have not been validated with an imported game."),
        .init("Registry", "WINE PREFIX", "The host creates a Wine prefix for the launched executable."),
        .init("Networking / authentication", "NOT TESTED", "Launcher and authentication paths are unvalidated."),
        .init("GTA V boot / menu / gameplay", "NOT VERIFIED", "Fixture passes do not establish GTA compatibility or performance.")
    ]
    public static let capabilities: [RuntimeCapability] = [
        .init("PE loader", "IMPLEMENTED", "Inspection and bounded preferred-base guest image mapping; TLS and relocations not implemented."),
        .init("Windows compatibility", "NOT READY", "No iOS Wine backend is integrated."),
        .init("x86-64 engine", "NOT READY", "Host conformance harness is separate; no CPU engine is linked into this app."),
        .init("ARM64 backend", "NOT TESTED", "Requires physical ARM64 validation."),
        .init("JIT", "NOT TESTED", "No executable-memory permission is inferred from development signing."),
        .init("Graphics translator", "NOT READY", "Direct3D translation is not integrated."),
        .init("Audio", "NOT READY", "Windows audio backend is not integrated."),
        .init("Registry", "NOT READY", "Container directory exists; Windows registry semantics require Wine."),
        .init("Networking / authentication", "NOT TESTED", "Legitimate launcher and authentication paths are unvalidated."),
        .init("GTA V boot / menu / gameplay", "NOT READY", "No game execution has been observed.")
    ]
    public static func blockers(for container: GameContainer?) -> [String] {
        var result: [String] = []
        if container == nil { result.append("Import a legitimate GTA V Windows installation.") }
        if let container, !container.inspection.structurallyValid { result.append("Installation structure is incomplete.") }
        result += ["An iOS Windows compatibility backend is required.", "An iOS x86-64 execution backend must pass device tests.",
                   "Direct3D, audio and legitimate launcher integration are incomplete."]
        return result
    }
    public static func launch(_ container: GameContainer?) throws {
        throw RuntimeFailure("RUNTIME", "BACKEND_UNAVAILABLE", "preflight", blockers(for: container).joined(separator: " "))
    }
}
