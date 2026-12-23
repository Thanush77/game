import Foundation

/// Export into a fresh directory, never interpreting a remote filename as a
/// relative path and never replacing a user's existing file.
public enum TelegramDownloadExport {
    public enum Failure: Error { case invalidSource, invalidName, changedFile }

    public static func safeName(_ supplied: String) throws -> String {
        let forbidden = CharacterSet.controlCharacters.union(CharacterSet(charactersIn: "/\\:"))
        let name = supplied.unicodeScalars.map { forbidden.contains($0) ? "_" : String($0) }.joined()
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty, name != ".", name != "..", name.utf8.count <= 240 else { throw Failure.invalidName }
        return name
    }

    public static func save(source: URL, name: String, downloadsRoot: URL,
                            manager: FileManager = .default) throws -> URL {
        let filename = try safeName(name)
        let before = try manager.attributesOfItem(atPath: source.path)
        guard before[.type] as? FileAttributeType == .typeRegular,
              let length = before[.size] as? NSNumber else { throw Failure.invalidSource }
        let directory = downloadsRoot.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try manager.createDirectory(at: directory, withIntermediateDirectories: true)
        let target = directory.appendingPathComponent(filename, isDirectory: false)
        do {
            try manager.copyItem(at: source, to: target)
            let after = try manager.attributesOfItem(atPath: target.path)
            guard after[.type] as? FileAttributeType == .typeRegular,
                  (after[.size] as? NSNumber) == length else { throw Failure.changedFile }
            return target
        } catch {
            try? manager.removeItem(at: directory)
            throw error
        }
    }
}
