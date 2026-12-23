import Foundation

public struct WindowsPathMapper: Sendable {
    public let driveC: URL
    public let gameRoot: URL
    public init(driveC: URL, gameRoot: URL) { self.driveC = driveC; self.gameRoot = gameRoot }

    public func resolve(_ path: String, forWrite: Bool = false) throws -> URL {
        let normalized = path.replacingOccurrences(of: "\\", with: "/")
        guard normalized.lowercased().hasPrefix("c:/"), !normalized.contains("\0") else { throw rejected() }
        let parts = normalized.dropFirst(3).split(separator: "/", omittingEmptySubsequences: true).map(String.init)
        guard parts.allSatisfy({ part in
            part != "." && part != ".." && !part.contains(":") && !part.hasSuffix(".") && !part.hasSuffix(" ") &&
            !part.contains(where: { "<>\"|?*".contains($0) || $0.asciiValue.map { $0 < 32 } == true }) &&
            !Self.reserved.contains(part.split(separator: ".").first?.uppercased() ?? "")
        }) else { throw rejected() }
        let isGame = parts.first?.lowercased() == "gta5"
        guard !(isGame && forWrite) else {
            throw RuntimeFailure("FS", "READ_ONLY_GAME", "resolve", "Game files are mounted read-only; use the container saves directory.")
        }
        let root = (isGame ? gameRoot : driveC).standardizedFileURL.resolvingSymlinksInPath()
        var result = root
        for part in isGame ? Array(parts.dropFirst()) : parts {
            // Case-insensitive lookup, but never silently pick an ambiguous host filename.
            if FileManager.default.fileExists(atPath: result.path) {
                let children = try FileManager.default.contentsOfDirectory(at: result, includingPropertiesForKeys: nil)
                let matches = children.filter { $0.lastPathComponent.caseInsensitiveCompare(part) == .orderedSame }
                guard matches.count <= 1 else { throw rejected() }
                result = matches.first ?? result.appendingPathComponent(part)
            } else { result.appendPathComponent(part) }
            let resolved = result.standardizedFileURL.resolvingSymlinksInPath()
            guard resolved.path == root.path || resolved.path.hasPrefix(root.path + "/") else { throw rejected() }
            result = resolved
        }
        return result
    }
    private static let reserved = Set(["CON", "PRN", "AUX", "NUL"] + (1...9).flatMap { ["COM\($0)", "LPT\($0)"] })
    private func rejected() -> RuntimeFailure {
        RuntimeFailure("FS", "UNSAFE_PATH", "resolve", "Path is outside the supported isolated C: drive or is ambiguous.")
    }
}
