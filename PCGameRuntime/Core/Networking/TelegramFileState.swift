import Foundation
import CoreFoundation

/// Server metadata is separate from verified local availability. A progress
/// counter or remote file identifier never proves that a file is downloaded.
public struct TelegramFileState: Identifiable, Equatable, Sendable {
    public let id: Int32
    public let size: Int64
    public let expectedSize: Int64
    public let downloadedBytes: Int64
    public let downloadActive: Bool
    public let downloadComplete: Bool
    public let canDownload: Bool
    public let localPath: String

    public init?(json: [String: Any]) {
        guard json["@type"] as? String == "file",
              let identifier = Self.integer(json["id"]), identifier > 0, identifier <= Int32.max,
              let size = Self.integer(json["size"]), size >= 0,
              let expected = Self.integer(json["expected_size"]), expected >= 0,
              let local = json["local"] as? [String: Any],
              let downloaded = Self.integer(local["downloaded_size"]), downloaded >= 0,
              let active = Self.boolean(local["is_downloading_active"]),
              let complete = Self.boolean(local["is_downloading_completed"]),
              let canDownload = Self.boolean(local["can_be_downloaded"]),
              let path = local["path"] as? String, !path.contains("\0") else { return nil }
        self.id = Int32(identifier); self.size = size; self.expectedSize = expected
        self.downloadedBytes = downloaded; self.downloadActive = active
        self.downloadComplete = complete; self.canDownload = canDownload; self.localPath = path
    }

    public var progress: Double? {
        let total = size > 0 ? size : expectedSize
        guard total > 0 else { return nil }
        return min(1, Double(downloadedBytes) / Double(total))
    }

    /// TDLib's path must remain within our file cache, including after symlink
    /// resolution. Check the real file length before exposing a local URL.
    public func verifiedLocalURL(cacheRoot: URL, manager: FileManager = .default) -> URL? {
        guard downloadComplete, !localPath.isEmpty, downloadedBytes == size else { return nil }
        let root = cacheRoot.standardizedFileURL.resolvingSymlinksInPath()
        let file = URL(fileURLWithPath: localPath).standardizedFileURL.resolvingSymlinksInPath()
        guard file.path.hasPrefix(root.path + "/"),
              let attributes = try? manager.attributesOfItem(atPath: file.path),
              attributes[.type] as? FileAttributeType == .typeRegular,
              (attributes[.size] as? NSNumber)?.int64Value == size else { return nil }
        return file
    }

    public static func integer(_ value: Any?) -> Int64? {
        if let string = value as? String { return Int64(string) }
        guard let number = value as? NSNumber,
              CFGetTypeID(number) != CFBooleanGetTypeID() else { return nil }
        let text = number.stringValue
        return Int64(text)
    }

    private static func boolean(_ value: Any?) -> Bool? {
        guard let number = value as? NSNumber, CFGetTypeID(number) == CFBooleanGetTypeID() else { return nil }
        return number.boolValue
    }
}
