import Foundation

public struct RuntimeFailure: Error, Codable, LocalizedError, Sendable, Equatable {
    public let component: String
    public let code: String
    public let stage: String
    public let message: String
    public let possibleCause: String

    public init(_ component: String, _ code: String, _ stage: String, _ message: String,
                cause: String = "Inspect the subsystem report.") {
        self.component = component; self.code = code; self.stage = stage
        self.message = message; self.possibleCause = cause
    }
    public var errorDescription: String? { "[\(component)] \(code) at \(stage): \(message)" }
}

public enum JSONReport {
    public static func data<T: Encodable>(_ value: T) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        encoder.dateEncodingStrategy = .iso8601
        return try encoder.encode(value)
    }
}
