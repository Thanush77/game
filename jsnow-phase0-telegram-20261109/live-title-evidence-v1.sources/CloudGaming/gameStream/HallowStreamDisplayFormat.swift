// SPDX-License-Identifier: GPL-3.0-or-later
import CoreMedia
import CoreVideo

/// Keeps one description, never a pixel buffer. Matching includes the common
/// format extensions/image attachments, so color or layout changes invalidate it.
final class HallowStreamDisplayFormat {
    private var cached: CMVideoFormatDescription?
    private(set) var creationCount = 0
    func description(for image: CVImageBuffer) -> CMVideoFormatDescription? {
        if let cached, CMVideoFormatDescriptionMatchesImageBuffer(cached, imageBuffer: image) { return cached }
        var result: CMVideoFormatDescription?
        guard CMVideoFormatDescriptionCreateForImageBuffer(allocator: nil, imageBuffer: image,
            formatDescriptionOut: &result) == noErr, let result else { cached = nil; return nil }
        cached = result; creationCount += 1
        return result
    }
    func reset() { cached = nil }
}
