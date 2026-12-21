// MARK: - Importing a game the player owns, on the phone (Experiments/W3Import): the GOG installer is read in place, the
// game's own archives are taken out and checked. First target: The Witcher 3 (GOG offline installer, Inno Setup).
import UniformTypeIdentifiers

/// Reads the player's GOG installer from a folder they pick in the Files app (the .exe and whichever -N.bin parts they have
/// downloaded), lists the game's archives, and takes out the ones asked for into the app's own folder, every checksum checked.
final class GameImport: ObservableObject {
    struct Archive: Identifiable { let id: Int32; let path: String; let size: UInt64; let parts: [UInt32] }
    @Published var lines: [String] = []
    @Published var archives: [Archive] = []
    @Published var busy = false
    @Published var progress = ""
    @Published var folderName = ""
    /// The part the importer is waiting for (downloading one part at a time), or nil.
    @Published var waitingFor: String?
    /// Delete each installer part once everything in it has been taken out (for phones with little free space).
    @Published var deleteAfterUse = false
    fileprivate let partReady = DispatchSemaphore(value: 0); fileprivate var stopWaiting = false
    private var installer: OpaquePointer?
    private var folder: URL?
    private let queue = DispatchQueue(label: "hallow.import", qos: .userInitiated)
    private let bookmarkKey = "hallow.import.folder"
    let output = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("imports/witcher3")

    init() {
        if let d = UserDefaults.standard.data(forKey: bookmarkKey) {
            var stale = false
            if let url = try? URL(resolvingBookmarkData: d, bookmarkDataIsStale: &stale) { open(folder: url, remember: stale) }
        }
    }

    private func say(_ s: String) { DispatchQueue.main.async { self.lines.append(s); if self.lines.count > 60 { self.lines.removeFirst() } }; NSLog("CELLS IMPORT %@", s) }

    /// The folder the player picked (security-scoped: access is asked for while it is read).
    func open(folder url: URL, remember: Bool = true) {
        if remember, url.startAccessingSecurityScopedResource() {
            if let b = try? url.bookmarkData(options: [], includingResourceValuesForKeys: nil, relativeTo: nil) { UserDefaults.standard.set(b, forKey: bookmarkKey) }
            url.stopAccessingSecurityScopedResource()
        }
        folder = url; DispatchQueue.main.async { self.folderName = url.lastPathComponent; self.archives = []; self.lines = [] }
        busy = true
        queue.async { [self] in
            defer { DispatchQueue.main.async { self.busy = false } }
            let scoped = url.startAccessingSecurityScopedResource(); defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            let files = (try? FileManager.default.contentsOfDirectory(at: url, includingPropertiesForKeys: [.fileSizeKey])) ?? []
            guard let exe = files.filter({ $0.pathExtension.lowercased() == "exe" && $0.lastPathComponent.lowercased().hasPrefix("setup") }).sorted(by: { $0.lastPathComponent < $1.lastPathComponent }).first
                    ?? files.first(where: { $0.pathExtension.lowercased() == "exe" }) else {
                say("No setup_*.exe in \(url.lastPathComponent). Pick the folder holding the GOG installer files."); return
            }
            if let old = installer { w3_inno_close(old); installer = nil }
            let t0 = CACurrentMediaTime()
            guard let inst = w3_inno_open(exe.path) else { say("Cannot read \(exe.lastPathComponent): \(String(cString: w3_inno_error()))"); return }
            installer = inst
            let n = w3_inno_file_count(inst); var total: UInt64 = 0; var found: [Archive] = []
            for i in 0..<n {
                var f = W3InnoFile(); guard w3_inno_file(inst, i, &f) == 1 else { continue }
                let path = withUnsafePointer(to: &f.path) { $0.withMemoryRebound(to: CChar.self, capacity: 1024) { String(cString: $0) } }
                total += f.size
                if path.lowercased().hasSuffix(".bundle") || path.lowercased().hasSuffix(".cache") || path.lowercased().hasSuffix("metadata.store") {
                    var idx = Int32(i); var parts = [UInt32](repeating: 0, count: 64)
                    let k = Int(w3_inno_slices_for(inst, &idx, 1, &parts, 64))
                    found.append(Archive(id: Int32(i), path: path, size: f.size, parts: Array(parts.prefix(min(k, 64)))))
                }
            }
            let slices = Int(w3_inno_slice_count(inst))
            let have = (0..<slices).filter { s in var b = [CChar](repeating: 0, count: 512); w3_inno_slice_name(inst, UInt32(s), &b, 512); let name = String(cString: b).lowercased(); return name.isEmpty || files.contains { $0.lastPathComponent.lowercased() == name } }
            say(String(format: "%@ (%@): %lld files, %.1f GB, read in %.2f s", String(cString: w3_inno_app_name(inst)), String(cString: w3_inno_version(inst)), Int64(n), Double(total) / 1_073_741_824, CACurrentMediaTime() - t0))
            say("Installer parts here: \(have.count) of \(slices)" + (have.count < slices ? " (missing: " + (0..<slices).filter { !have.contains($0) }.map { "\($0 + 1)" }.joined(separator: ", ") + ")" : ""))
            let w = String(cString: w3_inno_warnings(inst)); if !w.isEmpty { say("Notes while reading: " + w.split(separator: "\n").prefix(3).joined(separator: " | ")) }
            say("Game archives: \(found.count)")
            DispatchQueue.main.async { self.archives = found.sorted { $0.size < $1.size } }
        }
    }

    /// Takes archives out of the installer and checks each by its own table of contents (Witcher 3 bundles: every entry is
    /// decompressed once and counted).
    func extract(_ chosen: [Archive]) {
        guard let inst = installer, let url = folder, !busy else { return }
        busy = true
        queue.async { [self] in
            defer { DispatchQueue.main.async { self.busy = false; self.progress = "" } }
            let scoped = url.startAccessingSecurityScopedResource(); defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            try? FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
            var ids = chosen.map { $0.id }; let t0 = CACurrentMediaTime()
            let box = ImportProgressBox(); box.owner = self
            w3_inno_set_slice_events(inst, { slice, event, user in
                guard let b = Unmanaged<ImportProgressBox>.fromOpaque(user!).takeUnretainedValue().owner else { return 0 }
                return b.sliceEvent(slice, event) ? 1 : 0
            }, Unmanaged.passUnretained(box).toOpaque())
            let n = w3_inno_extract(inst, &ids, Int32(ids.count), output.path, { done, total, name, user in
                let b = Unmanaged<ImportProgressBox>.fromOpaque(user!).takeUnretainedValue(); let now = CACurrentMediaTime()
                if now - b.last > 0.5 || done == total { b.last = now; let s = String(format: "%.0f of %.0f MB: %@", Double(done) / 1_048_576, Double(total) / 1_048_576, name.map { String(cString: $0) } ?? ""); DispatchQueue.main.async { b.owner?.progress = s } }
                return 1
            }, Unmanaged.passUnretained(box).toOpaque())
            w3_inno_set_slice_events(inst, nil, nil)
            let secs = CACurrentMediaTime() - t0; let mb = Double(chosen.reduce(0) { $0 + $1.size }) / 1_048_576
            if n < 0 { say("Taking out failed: \(String(cString: w3_inno_error()))"); return }
            say(String(format: "Took out %lld file(s), %.1f MB in %.1f s (%.1f MB/s), every checksum matched", Int64(n), mb, secs, mb / max(secs, 0.001)))
            for a in chosen where a.path.lowercased().hasSuffix(".bundle") { checkBundle(output.appendingPathComponent(a.path)) }
        }
    }

    /// Before a part is read: wait until it is in the folder. After: delete it if asked to. (On the import thread.)
    fileprivate func sliceEvent(_ slice: UInt32, _ event: Int32) -> Bool {
        guard let inst = installer, let url = folder else { return false }
        var b = [CChar](repeating: 0, count: 512); w3_inno_slice_name(inst, slice, &b, 512); let name = String(cString: b)
        func find() -> URL? { ((try? FileManager.default.contentsOfDirectory(at: url, includingPropertiesForKeys: nil)) ?? []).first { $0.lastPathComponent.lowercased() == name.lowercased() } }
        if event == 1 {
            if deleteAfterUse, let f = find() { do { try FileManager.default.removeItem(at: f); say("Deleted \(name) (everything needed from it is out)") } catch { say("Could not delete \(name): \(error.localizedDescription)") } }
            return true
        }
        while find() == nil {
            say("Waiting for installer part \(slice + 1): \(name). Download it into \(url.lastPathComponent), then tap Continue.")
            stopWaiting = false; DispatchQueue.main.async { self.waitingFor = name }
            partReady.wait()
            DispatchQueue.main.async { self.waitingFor = nil }
            if stopWaiting { return false }
        }
        return true
    }
    func partArrived() { partReady.signal() }
    func stopImport() { stopWaiting = true; partReady.signal() }

    private func checkBundle(_ url: URL) {
        guard let b = w3_bundle_open(url.path) else { say("\(url.lastPathComponent): not readable: \(String(cString: w3_error()))"); return }
        defer { w3_bundle_close(b) }
        let count = w3_bundle_count(b); var codecs: [UInt32: Int] = [:]; var crc: [Int32: Int] = [:]; var failed = 0, bytes: UInt64 = 0; var samples: [String] = []
        var buf = [UInt8](); let t0 = CACurrentMediaTime()
        var cr2wFiles = 0, cr2wFailed = 0, propsRead = 0, propsFailed = 0; var classes: [String: Int] = [:]
        for i in 0..<count {
            var e = W3BundleEntry(); guard w3_bundle_entry(b, i, &e) == 1 else { continue }
            codecs[e.compression, default: 0] += 1
            if buf.count < Int(e.size) { buf = [UInt8](repeating: 0, count: Int(e.size)) }
            let got = buf.withUnsafeMutableBytes { w3_bundle_extract(b, i, $0.baseAddress, $0.count) }
            if got < 0 { failed += 1; if failed <= 3 { say("  entry \(i): \(String(cString: w3_error()))") } } else {
                bytes += UInt64(got); crc[w3_bundle_last_crc_status(b), default: 0] += 1
                // REDengine resources inside: read their structure (classes and the first object's properties)
                if got >= 4, buf[0] == 0x43, buf[1] == 0x52, buf[2] == 0x32, buf[3] == 0x57 {
                    cr2wFiles += 1
                    if let c = buf.withUnsafeBytes({ w3_cr2w_open($0.baseAddress, Int(got)) }) {
                        for k in 0..<w3_cr2w_export_count(c) { var x = W3Export(); if w3_cr2w_export(c, k, &x) == 1 { classes[String(cString: x.className), default: 0] += 1 } }
                        var x = W3Export(); var props = [W3Property](repeating: W3Property(), count: 64); var end: UInt32 = 0
                        if w3_cr2w_export(c, 0, &x) == 1 {
                            let k = w3_cr2w_properties(c, x.offset, x.size, &props, 64, &end)
                            if k >= 0 { propsRead += 1 } else { propsFailed += 1; if propsFailed <= 3 { say("  properties of \(String(cString: x.className)): \(String(cString: w3_cr2w_error()))") } }
                        }
                        w3_cr2w_close(c)
                    } else { cr2wFailed += 1; if cr2wFailed <= 3 { say("  CR2W entry \(i): \(String(cString: w3_cr2w_error()))") } }
                }
            }
            if samples.count < 4 { samples.append(withUnsafePointer(to: &e.name) { $0.withMemoryRebound(to: CChar.self, capacity: 257) { String(cString: $0) } }) }
        }
        let codecNames = codecs.sorted { $0.key < $1.key }.map { "\(["stored", "zlib", "snappy", "doboz", "lz4", "lz4hc"][min(Int($0.key), 5)])=\($0.value)" }.joined(separator: " ")
        say(String(format: "%@: %lld entries, %lld failed, %.1f MB unpacked in %.1f s | %@ | checksum crc32=%lld crc32c=%lld none=%lld neither=%lld", url.lastPathComponent, Int64(count), Int64(failed), Double(bytes) / 1_048_576, CACurrentMediaTime() - t0,
                   codecNames, Int64(crc[1] ?? 0), Int64(crc[2] ?? 0), Int64(crc[0] ?? 0), Int64(crc[-1] ?? 0)))
        say("  e.g. " + samples.joined(separator: ", "))
        say(String(format: "  REDengine files: %lld read, %lld not readable; first object's properties read in %lld, failed in %lld", Int64(cr2wFiles - cr2wFailed), Int64(cr2wFailed), Int64(propsRead), Int64(propsFailed)))
        say("  classes: " + classes.sorted { $0.value > $1.value }.prefix(10).map { "\($0.key) \($0.value)" }.joined(separator: ", "))
    }
}

/// Carries the importer to the C progress callback (a C function cannot capture Swift values).
final class ImportProgressBox { var last = 0.0; weak var owner: GameImport? }

/// The import screen inside HALLOW.
struct ImportView: View {
    @StateObject var model = GameImport()
    @State private var picking = false
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    HStack { Text("Import a game you own").font(.title2.bold()).foregroundColor(.white); Spacer(); Button("Close") { dismiss() } }
                    Text("Download the GOG offline installer (Windows) in Safari, then pick the folder that holds setup_….exe and its .bin parts. Only your own copy is read; nothing is shared.").foregroundColor(.gray).font(.footnote)
                    Button(model.folderName.isEmpty ? "Pick the installer folder" : "Folder: \(model.folderName) (pick another)") { picking = true }.buttonStyle(.borderedProminent).disabled(model.busy)
                    Toggle("Delete each installer part once it has been read (saves space)", isOn: $model.deleteAfterUse).foregroundColor(.white).font(.footnote)
                    if model.busy { ProgressView().tint(.white) }
                    if let part = model.waitingFor {
                        Text("Download \(part) into the same folder, then continue.").foregroundColor(.yellow).font(.footnote)
                        HStack { Button("Continue") { model.partArrived() }.buttonStyle(.borderedProminent); Button("Stop") { model.stopImport() }.buttonStyle(.bordered) }
                    }
                    if !model.progress.isEmpty { Text(model.progress).foregroundColor(.white).font(.footnote) }
                    ForEach(Array(model.lines.enumerated()), id: \.offset) { Text($0.element).foregroundColor(.white).font(.footnote.monospaced()) }
                    if let small = model.archives.first(where: { $0.path.lowercased().hasSuffix(".bundle") }) {
                        Button("Test: take out the smallest archive (\(String(format: "%.1f MB", Double(small.size) / 1_048_576)), parts \(small.parts.map { "\($0 + 1)" }.joined(separator: ", ")))") { model.extract([small]) }
                            .buttonStyle(.bordered).disabled(model.busy)
                    }
                    ForEach(model.archives.prefix(200)) { a in
                        Text(String(format: "%8.1f MB  %@  (part %@)", Double(a.size) / 1_048_576, a.path, a.parts.map { "\($0 + 1)" }.joined(separator: ","))).foregroundColor(.gray).font(.caption2.monospaced())
                    }
                }.padding(24)
            }
        }
        .fileImporter(isPresented: $picking, allowedContentTypes: [.folder]) { result in if case .success(let url) = result { model.open(folder: url) } }
    }
}
