// JSNOW preparation on the GPU (Mac check tool for the same code the iPhone app uses, Sources/Prepare.swift).
//   prepare_mac level CONTENT_DIR LEVEL OUT.jsnw      whole pipeline in Swift: read the game's files, find where a player can stand,
//                                                     draw the stored views on the GPU, write the package. The game is not run.
//   prepare_mac level CONTENT_DIR LEVEL OUT.jsnw baked    the earlier behaviour (doors and buttons stored closed), to compare with the Python reference.
//   prepare_mac JOB.jsnp OUT.cells                    only the drawing, for pack.py --gpu (the Python reader does the rest).
// OUT.cells: for every lattice point in job order: u32 colour bytes, u32 distance bytes, then both blobs (raw deflate).
import Foundation
import Metal

func fail(_ m: String) -> Never { FileHandle.standardError.write((m + "\n").data(using: .utf8)!); exit(1) }
let args = CommandLine.arguments
guard let device = MTLCreateSystemDefaultDevice() ?? MTLCopyAllDevices().first else { fail("no GPU available (run outside the sandbox)") }
do {
    if args.count == 4, args[1] == "count" {
        // Only count the places a player can be, by sort: prepare_mac count CONTENT_DIR LEVEL
        let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { URL(fileURLWithPath: args[2]).appendingPathComponent($0) })
        guard let raw = files.read("maps/\(args[3]).bsp") else { fail("no level named \(args[3])") }
        var line = args[3]
        for live in [false, true] {
            let lv = try LevelFile(raw: raw, liveMovers: live)
            guard let start = lv.entities.first(where: { $0["classname"] == "info_player_start" }), let so = start["origin"]?.split(separator: " ").compactMap({ Double($0) }), so.count == 3 else { fail("no start point") }
            let keys = lv.reachableLattice(eye: SIMD3(so[0], so[1], so[2] + 22), grid: SIMD3(128, 128, 32))
            line += live ? " -> \(keys.count) \(lv.reachCounts.sorted { $0.key < $1.key }.map { "\($0.key) \($0.value)" }.joined(separator: ", ")), moving pieces \(lv.movers.count)" : ": before \(keys.count)"
        }
        print(line); exit(0)
    }
    if args.count == 5 || (args.count == 6 && args[5] == "baked"), args[1] == "level" {
        let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { URL(fileURLWithPath: args[2]).appendingPathComponent($0) })
        let report = try GodsEye.prepare(device: device, files: files, level: args[3], to: URL(fileURLWithPath: args[4]), liveMovers: args.count == 5)
        print(String(data: try JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]), encoding: .utf8)!); exit(0)
    }
    guard args.count == 3 else { fail("usage: prepare_mac level CONTENT_DIR LEVEL OUT.jsnw | prepare_mac JOB.jsnp OUT.cells") }
    let job = try Data(contentsOf: URL(fileURLWithPath: args[1]), options: .mappedIfSafe)
    guard job.count > 12, job.prefix(4) == Data("JSNP".utf8) else { fail("not a preparation job file") }
    let base = 12 + Int(job.subdata(in: 8..<12).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) })
    guard base <= job.count, let h = try JSONSerialization.jsonObject(with: job.subdata(in: 12..<base)) as? [String: Any] else { fail("bad job header") }
    func ints(_ v: Any?) -> [Int] { (v as? [NSNumber] ?? []).map { $0.intValue } }
    func blob(_ v: Any?) -> Data {
        let r = ints(v); guard r.count == 2, r[0] >= 0, r[1] >= 0, base + r[0] + r[1] <= job.count else { fail("job file is cut off") }
        return job.subdata(in: (base + r[0])..<(base + r[0] + r[1]))
    }
    func floats(_ d: Data) -> [Float] { d.withUnsafeBytes { p in (0..<(d.count / 4)).map { p.loadUnaligned(fromByteOffset: 4 * $0, as: Float.self) } } }
    guard let n = (h["face"] as? NSNumber)?.intValue, let tex = h["textures"] as? [String: Any], let lm = h["lightmaps"] as? [String: Any] else { fail("job header fields missing") }
    let ts = ints(tex["size"]), ls = ints(lm["size"]); guard ts.count == 2, ls.count == 2 else { fail("job sheet sizes missing") }
    let cells = floats(blob(h["cells"]))
    let preparer = try ViewPreparer(device: device, face: n, corners: floats(blob(h["vertices"])), faces: floats(blob(h["faces"])),
                                    textureSheet: (ts[0], ts[1], [UInt8](blob(tex["blob"]))), lightSheet: (ls[0], ls[1], floats(blob(lm["blob"]))))
    FileManager.default.createFile(atPath: args[2], contents: nil)
    guard let out = FileHandle(forWritingAtPath: args[2]) else { fail("cannot write \(args[2])") }
    let started = Date()
    for c in 0..<(cells.count / 3) {
        let v = try preparer.views(at: SIMD3(cells[3 * c], cells[3 * c + 1], cells[3 * c + 2])); let a = try deflateRaw(v.colour), b = try deflateRaw(v.inverseDistance)
        var sizes = [UInt32(a.count), UInt32(b.count)]; out.write(Data(bytes: &sizes, count: 8)); out.write(a); out.write(b)
    }
    out.closeFile()
    print(String(format: "{\"device\": \"%@\", \"latticePoints\": %d, \"triangles\": %d, \"seconds\": %.2f, \"gpuSeconds\": %.2f}", device.name, cells.count / 3, preparer.cornerCount / 3, Date().timeIntervalSince(started), preparer.gpuSeconds))
} catch { fail("ERROR \(error)") }
