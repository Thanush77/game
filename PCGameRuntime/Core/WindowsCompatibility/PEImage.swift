import Foundation

public struct PEMappedImage: Codable, Sendable {
    public let report: PEReport
    public let bytes: Data
}

public enum PEImageLoader {
    // Guest memory only. Never maps PE code as executable host memory.
    // Preferred-base loading only until relocation/TLS support is implemented.
    public static func load(data: Data, maxBytes: Int = 64 * 1024 * 1024) throws -> PEMappedImage {
        let report = try PEInspector.inspect(data: data)
        guard report.architecture == "x86-64", report.format == "PE32+", !report.hasTLS,
              report.entryPointRVA != 0,
              report.sections.contains(where: { s in
                  s.characteristics & 0x20000000 != 0 && report.entryPointRVA >= s.virtualAddress &&
                  UInt64(report.entryPointRVA) < UInt64(s.virtualAddress) + UInt64(s.rawSize)
              }) else {
            throw RuntimeFailure("PE", "LOAD_UNSUPPORTED", "load", "Loader requires an x86-64 PE32+ entry point and no TLS callbacks.")
        }
        guard Int(report.imageSize) <= maxBytes else {
            throw RuntimeFailure("PE", "IMAGE_LIMIT", "load", "Guest image exceeds configured memory budget.")
        }
        var image = Data(count: Int(report.imageSize))
        image.replaceSubrange(0..<Int(report.headersSize), with: data.prefix(Int(report.headersSize)))
        for s in report.sections where s.rawSize > 0 {
            image.replaceSubrange(Int(s.virtualAddress)..<Int(s.virtualAddress) + Int(s.rawSize),
                                  with: data[Int(s.rawOffset)..<Int(s.rawOffset) + Int(s.rawSize)])
        }
        return PEMappedImage(report: report, bytes: image)
    }
}
