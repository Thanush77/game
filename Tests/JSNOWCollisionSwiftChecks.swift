import Foundation

// Exercise the actual C ABI from Swift using the prepared original solids.
// This runs on the build Mac; iOS compilation is a separate evidence gate.
precondition(CommandLine.arguments.count == 3)
let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
let queries = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
precondition(MemoryLayout<JSCHit>.size == 72)
precondition(!queries.isEmpty && queries.count % 48 == 0)
var message = [CChar](repeating: 0, count: 128)
let handle = data.withUnsafeBytes { bytes in
    jsc_world_create(bytes.baseAddress, bytes.count, &message, 128)
}
guard let handle else { fatalError(String(cString: message)) }
defer { jsc_world_destroy(handle) }
var hits = 0
for offset in stride(from: 0, to: queries.count, by: 48) {
    let coordinates: [Double] = (0..<6).map { i in
        let bits = queries.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: offset + i * 8, as: UInt64.self) }
        return Double(bitPattern: UInt64(littleEndian: bits))
    }
    let from = Array(coordinates[0..<3]), to = Array(coordinates[3..<6])
    var hit = JSCHit()
    let ok = from.withUnsafeBufferPointer { a in
        to.withUnsafeBufferPointer { b in
            jsc_world_segment(handle, a.baseAddress, b.baseAddress, &hit, &message, 128)
        }
    }
    precondition(ok == 1 && message[0] == 0 && hit.reserved == 0)
    precondition(hit.fraction.isFinite && hit.fraction >= 0 && hit.fraction <= 1)
    if hit.hit != 0 { hits += 1 }
}
print("{\"status\":\"SWIFT_C_ABI_QUERIES_COMPLETED\",\"queries\":\(queries.count / 48),\"hits\":\(hits),\"shapes\":\(jsc_world_shapes(handle)),\"phoneRun\":false,\"gameplayQualified\":false}")
