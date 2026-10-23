import Foundation

/// Bounded experimental transport messages. TLS and session authorization are
/// supplied by the endpoints; this framing layer alone is not encryption.
public struct HallowStreamMessage: Codable, Sendable {
    public enum Kind: String, Codable, Sendable { case hello, input, pause, resume, frame, audio, bye, error }
    public let kind: Kind
    public var sequence: UInt64 = 0
    public var inputSequence: UInt64 = 0
    public var sentAt: Double = 0
    public var pts: Double = 0
    public var x: Int = 0
    public var y: Int = 0
    public var width: Int = 0
    public var height: Int = 0
    public var data: Data = Data()
    public var sps: Data = Data()
    public var pps: Data = Data()
    public var token: String = ""
    public init(kind: Kind) { self.kind = kind }
    public func validate() throws {
        guard sentAt.isFinite, sentAt >= 0, pts.isFinite, pts >= 0,
              sps.count <= 1024, pps.count <= 1024, data.count <= 2_097_152 else { throw HallowStreamFailure.invalidMessage }
        switch kind {
        case .hello:
            guard token.utf8.count == 64, token.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }), data.isEmpty else { throw HallowStreamFailure.invalidMessage }
        case .input:
            guard (-1000...1000).contains(x), (-1000...1000).contains(y), data.isEmpty, token.isEmpty else { throw HallowStreamFailure.invalidMessage }
        case .pause, .resume:
            guard sequence > 0, x == 0, y == 0, data.isEmpty, token.isEmpty else { throw HallowStreamFailure.invalidMessage }
        case .frame:
            guard [320, 640, 1280, 1920].contains(width), height == width * 9 / 16,
                  data.count > 4, token.isEmpty else { throw HallowStreamFailure.invalidMessage }
        case .audio:
            guard data.count > 0, data.count <= 15_360, data.count % 4 == 0, token.isEmpty else { throw HallowStreamFailure.invalidMessage }
        case .bye, .error:
            guard data.isEmpty, token.isEmpty else { throw HallowStreamFailure.invalidMessage }
        }
    }
}
public struct HallowStreamTimingSummary: Sendable {
    public let count: Int
    public let median: Double
    public let p95: Double
    public init(_ milliseconds: [Double]) {
        let sorted = milliseconds.filter { $0.isFinite && $0 >= 0 }.sorted()
        count = sorted.count
        guard !sorted.isEmpty else { median = 0; p95 = 0; return }
        median = sorted.count % 2 == 0
            ? (sorted[sorted.count / 2 - 1] + sorted[sorted.count / 2]) / 2
            : sorted[sorted.count / 2]
        p95 = sorted[max(0, Int(ceil(Double(sorted.count) * 0.95)) - 1)]
    }
}
public enum HallowStreamFailure: Error { case invalidLength, invalidMessage }
public struct HallowStreamFramer: Sendable {
    public static let maximumPacket = 3_000_000
    private var buffer = Data()
    public init() {}
    public var bufferedBytes: Int { buffer.count }
    public static func encode(_ message: HallowStreamMessage) throws -> Data {
        try message.validate()
        let encoded = try JSONEncoder().encode(message)
        guard encoded.count <= maximumPacket else { throw HallowStreamFailure.invalidLength }
        var length = UInt32(encoded.count).bigEndian
        var packet = Swift.withUnsafeBytes(of: &length) { Data($0) }; packet.append(encoded)
        return packet
    }
    public mutating func receive(_ data: Data) throws -> [HallowStreamMessage] {
        guard data.count <= Self.maximumPacket + 4,
              buffer.count <= Self.maximumPacket + 4,
              buffer.count + data.count <= 2 * Self.maximumPacket + 8 else { throw HallowStreamFailure.invalidLength }
        buffer.append(data)
        var messages: [HallowStreamMessage] = []
        var consumed = 0
        while buffer.count - consumed >= 4 {
            let start = buffer.startIndex + consumed
            let size = (0..<4).reduce(0) { ($0 << 8) | Int(buffer[start + $1]) }
            guard (1...Self.maximumPacket).contains(size) else { throw HallowStreamFailure.invalidLength }
            guard buffer.count - consumed - 4 >= size else { break }
            let message = try JSONDecoder().decode(HallowStreamMessage.self, from: buffer[(start + 4)..<(start + 4 + size)])
            try message.validate(); messages.append(message); consumed += size + 4
        }
        if consumed > 0 { buffer.removeFirst(consumed) }
        return messages
    }
}
