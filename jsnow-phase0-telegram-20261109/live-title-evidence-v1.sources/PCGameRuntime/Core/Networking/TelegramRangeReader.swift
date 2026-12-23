import Foundation

/// TDLib owns its file cache. Range availability must come from a prefix query,
/// never from downloaded_size (an aggregate progress counter).
public protocol TelegramRangeTransport: Sendable {
    /// Claims the file-read lease without starting a download. A failed claim
    /// must leave any other owner's lease intact.
    func beginRange(fileID: Int32) async throws
    func downloadRange(fileID: Int32, offset: Int64, length: Int64) async throws
    func downloadedPrefix(fileID: Int32, offset: Int64) async throws -> Int64
    func readDownloadedRange(fileID: Int32, offset: Int64, length: Int64) async throws -> Data
    func finishRange(fileID: Int32) async
}

public actor TelegramRangeReader {
    public static let maximumReadBytes: Int64 = 8 * 1024 * 1024
    public enum Failure: Error, Equatable { case invalidRange, busy, unavailable, shortRead }
    private let transport: any TelegramRangeTransport
    private var reading = false

    public init(transport: any TelegramRangeTransport) { self.transport = transport }

    public func read(fileID: Int32, fileSize: Int64, offset: Int64, length: Int64) async throws -> Data {
        // TDLib int53 values must survive JSON numeric conversion exactly.
        let maximumInt53: Int64 = 9_007_199_254_740_991
        guard fileID > 0, fileSize > 0, fileSize <= maximumInt53,
              offset >= 0, offset <= fileSize, length >= 0,
              length <= Self.maximumReadBytes, length <= fileSize - offset else { throw Failure.invalidRange }
        try Task.checkCancellation()
        if length == 0 { return Data() }
        // One request at a time: a new downloadFile offset can cancel a previous
        // range. The native cloud cache already serializes its fetch callback.
        guard !reading else { throw Failure.busy }
        reading = true
        defer { reading = false }
        var leased = false
        do {
            try await transport.beginRange(fileID: fileID)
            leased = true
            try Task.checkCancellation()
            var available = try await transport.downloadedPrefix(fileID: fileID, offset: offset)
            if available < length {
                try Task.checkCancellation()
                try await transport.downloadRange(fileID: fileID, offset: offset, length: length)
                try Task.checkCancellation()
                available = try await transport.downloadedPrefix(fileID: fileID, offset: offset)
            }
            guard available >= length else { throw Failure.unavailable }
            let bytes = try await transport.readDownloadedRange(fileID: fileID, offset: offset, length: length)
            try Task.checkCancellation()
            guard bytes.count == length else { throw Failure.shortRead }
            await transport.finishRange(fileID: fileID)
            return bytes
        } catch {
            if leased { await transport.finishRange(fileID: fileID) }
            throw error
        }
    }
}
