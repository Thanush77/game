import Foundation

public enum ImportMode: String, Codable, Sendable { case copy, reference }

public struct GameContainer: Codable, Sendable {
    public let schemaVersion: Int
    public let id: UUID
    public let importedAt: Date
    public let mode: ImportMode
    public let bookmark: Data?
    public let inspection: GameInspection
    public let settings: GTA5Settings

    public func withGameAccess<T>(containerRoot: URL, _ body: (URL) throws -> T) throws -> T {
        if mode == .copy { return try body(containerRoot.appendingPathComponent("drive_c/GTA5")) }
        guard let bookmark else { throw RuntimeFailure("CONTAINER", "BOOKMARK_MISSING", "mount", "Game folder bookmark is missing.") }
        var stale = false
        #if os(macOS)
        let options: URL.BookmarkResolutionOptions = [.withSecurityScope, .withoutUI]
        #else
        let options: URL.BookmarkResolutionOptions = [.withoutUI]
        #endif
        let url = try URL(resolvingBookmarkData: bookmark, options: options, relativeTo: nil, bookmarkDataIsStale: &stale)
        guard !stale else { throw RuntimeFailure("CONTAINER", "BOOKMARK_STALE", "mount", "External folder permission has expired; import a local copy or renew access.") }
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        guard FileManager.default.isReadableFile(atPath: url.path) else {
            throw RuntimeFailure("CONTAINER", "SOURCE_UNAVAILABLE", "mount", "Referenced storage is disconnected or permission was lost.")
        }
        return try body(url)
    }
}

public struct ContainerStore: Sendable {
    public let root: URL
    public init(root: URL) { self.root = root }
    public var gameRoot: URL { root.appendingPathComponent("GTA5", isDirectory: true) }
    public func load() throws -> GameContainer? {
        let manifest = gameRoot.appendingPathComponent("config/container.json")
        guard FileManager.default.fileExists(atPath: manifest.path) else { return nil }
        let decoder = JSONDecoder(); decoder.dateDecodingStrategy = .iso8601
        let container = try decoder.decode(GameContainer.self, from: Data(contentsOf: manifest))
        guard container.schemaVersion == 1 else {
            throw RuntimeFailure("CONTAINER", "SCHEMA_VERSION", "load", "Unsupported container version.")
        }
        return container
    }
}
