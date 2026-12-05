// Owns a prepared cloud cache for one WebKit file host. Neither copied guest
// addresses nor account credentials are exposed through this boundary.
import Foundation

final class WebKitCloudReadLease: @unchecked Sendable {
    private final class Resources: @unchecked Sendable {
        let cache: OpaquePointer
        let owner: AnyObject
        init(_ cache: OpaquePointer, _ owner: AnyObject) { self.cache = cache; self.owner = owner }
    }
    private let resources: Resources
    private let onDestroyed: (() -> Void)?
    private var adopted = false
    // Borrow until the host's fd initialization succeeds, then adopt exactly
    // once before publishing it to its serial service queue.
    init(cache: OpaquePointer, fetchOwner: AnyObject, onDestroyed: (() -> Void)? = nil) {
        resources = Resources(cache, fetchOwner); self.onDestroyed = onDestroyed
    }
    func adopt() { precondition(!adopted); adopted = true }
    func read(fd: Int32, offset: UInt64, into buffer: UnsafeMutableRawBufferPointer) -> (UInt32, Int) {
        guard adopted else { return (0xc0000128, 0) } // STATUS_FILE_CLOSED
        guard fd >= 0, !offset.addingReportingOverflow(UInt64(buffer.count)).overflow else { return (0xc000000d, 0) }
        var count = 0
        let status = pc_cloud_files_read(resources.cache, fd, offset, buffer.baseAddress, buffer.count, &count)
        return (status, count)
    }
    func stats() -> PCCloudFilesStats {
        var value = PCCloudFilesStats(); pc_cloud_files_stats(resources.cache, &value); return value
    }
    deinit {
        guard adopted else { return }
        let resources = self.resources
        let onDestroyed = self.onDestroyed
        // Last host reference disappears only after its queued reads finish.
        // Joining the prefetcher must not block the main actor that TDLib uses.
        DispatchQueue.global(qos: .utility).async {
            pc_cloud_files_destroy(resources.cache)
            withExtendedLifetime(resources.owner) {}
            onDestroyed?()
        }
    }
}
