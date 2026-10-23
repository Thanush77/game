import Foundation

public struct DiagnosticEvent: Codable, Sendable {
    public let time: Date
    public let component: String
    public let code: String
    public let stage: String
    public let message: String
    public init(_ component: String, _ code: String, _ stage: String, _ message: String) {
        time = Date(); self.component = component; self.code = code; self.stage = stage; self.message = message
    }
}

public struct DiagnosticReport: Codable, Sendable {
    public let schemaVersion: Int
    public let generatedAt: Date
    public let environment: String
    public let device: String
    public let architecture: String
    public let osVersion: String
    public let metalDevice: String
    public let metrics: HostMetrics
    public let gameStatus: String
    public let containerMode: String?
    public let executableArchitecture: String?
    public let peImportCount: Int?
    public let stage: String
    public let lastError: RuntimeFailure?
    public let capabilities: [RuntimeCapability]
    public let metalTest: MetalTestResult?
    public let controller: String
    public let events: [DiagnosticEvent]

    // Explicit allowlist: no paths, bookmarks, environment variables, game data, arbitrary logs or credentials.
    public init(device: String, metalDevice: String, status: GameStatus, container: GameContainer?, stage: String,
                error: RuntimeFailure?, metalTest: MetalTestResult?, controller: String, events: [DiagnosticEvent],
                capabilities: [RuntimeCapability] = RuntimeCoordinator.capabilities) {
        schemaVersion = 1; generatedAt = Date()
        environment = HostMetrics.testEnvironment; self.device = device; architecture = HostMetrics.architecture
        osVersion = ProcessInfo.processInfo.operatingSystemVersionString; self.metalDevice = metalDevice
        metrics = HostMetrics.sample(); gameStatus = status.rawValue; containerMode = container?.mode.rawValue
        executableArchitecture = container?.inspection.pe.architecture; peImportCount = container?.inspection.pe.imports.count
        self.stage = stage; lastError = error; self.capabilities = capabilities
        self.metalTest = metalTest; self.controller = controller; self.events = events
    }
    public var text: String {
        var lines = ["PCGameRuntime diagnostics", environment, "Device: \(device)", "CPU: \(architecture)",
            "OS: \(osVersion)", "Metal: \(metalDevice)", "Status: \(gameStatus)", "Stage: \(stage)",
            "Container: \(containerMode ?? "not imported")", "Thermal: \(metrics.thermalState)",
            "Memory bytes: \(metrics.physicalFootprintBytes.map(String.init) ?? "unavailable")", "Controller: \(controller)"]
        lines += capabilities.map { "\($0.component): \($0.status) — \($0.detail)" }
        if let lastError { lines.append(lastError.errorDescription ?? lastError.code) }
        if let metalTest { lines.append("Native Metal triangle: \(metalTest.passed ? "PASS" : "FAIL") (\(environment))") }
        lines += events.map { "[\($0.component)] \($0.code) \($0.stage): \($0.message)" }
        return lines.joined(separator: "\n")
    }
}
