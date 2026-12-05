// Retains access granted by the user's earlier Files folder selection. This
// does not grant access to any other application container or cloud account.
import Foundation

final class WebKitGameFolderAccess {
    let url: URL
    let bookmarkWasStale: Bool
    private let scoped: Bool
    init(bookmark: Data) throws {
        var stale = false
        let url = try URL(resolvingBookmarkData: bookmark, options: [.withoutUI], relativeTo: nil,
                          bookmarkDataIsStale: &stale)
        guard url.isFileURL else { throw NSError(domain: "Saved game folder is not a file URL", code: 1) }
        self.url = url; bookmarkWasStale = stale; scoped = url.startAccessingSecurityScopedResource()
    }
    deinit { if scoped { url.stopAccessingSecurityScopedResource() } }
}
