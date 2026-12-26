// SALTLINE's files in the player's own Telegram (25 December 2026). About ten thousand small files are laid end to end, in the order of one list (path, bytes, sha256), and that run of bytes is cut
// into packs of 64 MB: a hundred messages instead of ten thousand. A pack is named after what is in it, so a pack that is there already is never sent again, and a list goes last: where a list is, its packs are.
// Fetching: only packs that hold something this iPhone lacks; every pack and every file is checked by sha256; after a break it goes on where it was.
// This file knows nothing of Telegram or of the screen (StoreScreen.swift has both), so that check/store_test.swift can run it on a Mac: whole, broken off, with damaged packs and with files that are there already.
// saltline_store.py has the same rules for the Mac's side.
import Foundation
import CryptoKit

struct SLStoreError: Error, CustomStringConvertible { let description: String; init(_ d: String) { description = d } }

enum SLFiles {
    static let groups = ["small", "car", "playback", "ring"], packBytes = 64 << 20
    private static let small: Set<String> = ["manifest.json", "base.jsnw", "openworld-poses.json", "openworld-extras.json", "openworld.rules", "prefetch-order.json", "sky.jpg", "sky.json"]
    struct File: Equatable { let path: String; let bytes: Int; let sha: String; let group: String; init(path: String, bytes: Int, sha: String) { self.path = path; self.bytes = bytes; self.sha = sha; group = SLFiles.group(path) ?? "" } }
    struct Pack: Equatable { let name: String; let group: String; let offset: Int; let bytes: Int; let sha: String }
    struct List { var level: String; var files: [File]; var packs: [Pack] = []; var packBytes = SLFiles.packBytes; var total: Int { return files.reduce(0) { $0 + $1.bytes } } }
    /// A piece of a file that lies in a pack: `from` in the file, `at` in the pack.
    struct Span { let file: Int; let from: Int; let at: Int; let bytes: Int }

    /// Which part of the game a path belongs to; nil: none of the game's files (marks of the fetching, half files, the car's old pictures that the cut ones replace).
    static func group(_ path: String) -> String? {
        let bits = path.split(separator: "/", omittingEmptySubsequences: false).map(String.init); guard let name = bits.last, !name.isEmpty, !bits.contains("..") else { return nil }
        if name.hasPrefix(".") || name.hasPrefix("got-") || name.hasSuffix(".part") || name == "km-run.txt" || name == "index.fetching.json" { return nil }
        if bits.count == 1 { return small.contains(name) ? "small" : nil }
        guard bits.count == 2 else { return nil }
        switch bits[0] {
        case "car": return "small"
        case "playback-car": return "car"
        case "playback-ring": return "ring"
        case "playback":
            if name.hasPrefix("k"), name.hasSuffix(".astc"), name.count > 6, name.dropFirst().dropLast(5).allSatisfy({ $0.isASCII && $0.isNumber }) { return nil }
            return "playback"
        default: return nil
        }
    }
    static func ordered(_ f: [File]) -> [File] { return groups.flatMap { g in f.filter { $0.group == g }.sorted { $0.path.utf8.lexicographicallyPrecedes($1.path.utf8) } } }

    static func size(_ u: URL) -> Int? { return ((try? FileManager.default.attributesOfItem(atPath: u.path))?[.size] as? NSNumber)?.intValue }
    static func hex<D: Sequence>(_ d: D) -> String where D.Element == UInt8 { return d.map { String(format: "%02x", $0) }.joined() }
    static func sha(_ u: URL) throws -> String {
        let h = try FileHandle(forReadingFrom: u); defer { try? h.close() }; var s = SHA256()
        while try autoreleasepool(invoking: { () throws -> Bool in guard let d = try h.read(upToCount: 1 << 20), !d.isEmpty else { return false }; s.update(data: d); return true }) {}
        return hex(s.finalize())
    }

    /// Every file of the game in a level folder, each read once for its sha256.
    static func scan(_ folder: URL, level: String, say: (Int) -> Void = { _ in }, stop: () -> Bool = { false }) throws -> List {
        var out: [File] = [], done = 0; let fm = FileManager.default
        for d in ["", "car", "playback-car", "playback", "playback-ring"] {
            for n in ((try? fm.contentsOfDirectory(atPath: folder.appendingPathComponent(d).path)) ?? []) {
                let p: String = d.isEmpty ? n : d + "/" + n; var dir: ObjCBool = false; let u = folder.appendingPathComponent(p)
                guard group(p) != nil, fm.fileExists(atPath: u.path, isDirectory: &dir), !dir.boolValue, let b = size(u) else { continue }
                if stop() { throw SLStoreError("stopped") }
                out.append(File(path: p, bytes: b, sha: try sha(u))); done += b; say(done)
            }
        }
        return List(level: level, files: ordered(out))
    }

    // MARK: the list as a file
    static func read(_ data: Data) -> List? {
        guard let j = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any], j["format"] as? String == "saltline-store-1", let level = j["level"] as? String, let rows = j["files"] as? [[Any]],
              let pb = (j["packBytes"] as? NSNumber)?.intValue, pb > 0 else { return nil }
        var files: [File] = []; files.reserveCapacity(rows.count)
        for r in rows { guard r.count >= 3, let p = r[0] as? String, let b = (r[1] as? NSNumber)?.intValue, b >= 0, let h = r[2] as? String, h.count == 64, group(p) != nil else { return nil }; files.append(File(path: p, bytes: b, sha: h)) }
        var l = List(level: level, files: ordered(files)); l.packBytes = pb
        for r in (j["packs"] as? [[String: Any]]) ?? [] {
            guard let n = r["name"] as? String, let g = r["group"] as? String, let o = (r["offset"] as? NSNumber)?.intValue, let b = (r["bytes"] as? NSNumber)?.intValue, let h = r["sha256"] as? String else { return nil }
            l.packs.append(Pack(name: n, group: g, offset: o, bytes: b, sha: h))
        }
        return l
    }
    static func write(_ l: List) throws -> Data {
        let rows: [[Any]] = l.files.map { [$0.path, $0.bytes, $0.sha] }, packs: [[String: Any]] = l.packs.map { ["name": $0.name, "group": $0.group, "offset": $0.offset, "bytes": $0.bytes, "sha256": $0.sha] }
        return try JSONSerialization.data(withJSONObject: ["format": "saltline-store-1", "level": l.level, "packBytes": l.packBytes, "files": rows, "packs": packs] as [String: Any], options: [.sortedKeys])
    }

    // MARK: cutting and joining
    /// Where the packs of a group begin, and how long each is.
    static func cuts(_ l: List, _ g: String) -> [(offset: Int, bytes: Int)] {
        let all: Int = l.files.reduce(0) { $1.group == g ? $0 + $1.bytes : $0 }
        return stride(from: 0, to: all, by: l.packBytes).map { (offset: $0, bytes: min(l.packBytes, all - $0)) }
    }
    static func spans(_ l: List, _ g: String, _ offset: Int, _ bytes: Int) -> [Span] {
        var out: [Span] = [], at = 0
        for (k, f) in l.files.enumerated() where f.group == g {
            let a: Int = max(at, offset), b: Int = min(at + f.bytes, offset + bytes)
            if b > a { out.append(Span(file: k, from: a - at, at: a - offset, bytes: b - a)) }
            at += f.bytes; if at >= offset + bytes { break }
        }
        return out
    }
    private static func pour(_ from: FileHandle, _ n: Int, _ each: (Data) throws -> Void) throws {
        var left = n
        while left > 0 { try autoreleasepool { guard let d = try from.read(upToCount: min(left, 1 << 20)), !d.isEmpty else { throw SLStoreError("a file ended too early") }; try each(d); left -= d.count } }
    }
    /// One pack, written to `to`; its sha256.
    static func cut(_ l: List, _ g: String, _ offset: Int, _ bytes: Int, from folder: URL, to: URL) throws -> String {
        try? FileManager.default.removeItem(at: to); guard FileManager.default.createFile(atPath: to.path, contents: nil) else { throw SLStoreError("no room for a pack") }
        let o = try FileHandle(forWritingTo: to); defer { try? o.close() }; var h = SHA256()
        for s in spans(l, g, offset, bytes) {
            let i = try FileHandle(forReadingFrom: folder.appendingPathComponent(l.files[s.file].path)); defer { try? i.close() }
            try i.seek(toOffset: UInt64(s.from)); try pour(i, s.bytes) { d in h.update(data: d); try o.write(contentsOf: d) }
        }
        return hex(h.finalize())
    }
    static func half(_ root: URL, _ f: File) -> URL { return root.appendingPathComponent(f.path + ".part") }
    /// The files of a pack that are still wanted, written into their half files.
    static func lay(_ l: List, _ p: Pack, _ pack: URL, into root: URL, wanted: Set<Int>) throws {
        let i = try FileHandle(forReadingFrom: pack); defer { try? i.close() }; let fm = FileManager.default
        for s in spans(l, p.group, p.offset, p.bytes) where wanted.contains(s.file) {
            let t = half(root, l.files[s.file]); try fm.createDirectory(at: t.deletingLastPathComponent(), withIntermediateDirectories: true)
            if !fm.fileExists(atPath: t.path) { guard fm.createFile(atPath: t.path, contents: nil) else { throw SLStoreError("no room for \(l.files[s.file].path)") } }
            let o = try FileHandle(forWritingTo: t); defer { try? o.close() }
            try i.seek(toOffset: UInt64(s.at)); try o.seek(toOffset: UInt64(s.from)); try pour(i, s.bytes) { d in try o.write(contentsOf: d) }
        }
    }
}

/// How a pack is known in Saved Messages: a document whose caption is "HALLOW · <name>". Written by the phone (TelegramLink.uploadOne) and by the Mac (saltline_telegram.py); read here alone, so that the test reads what the Mac wrote with the phone's own eyes.
enum SLMessage {
    static let mark = "HALLOW · "
    /// name, Telegram's number of the file, bytes; m: a message as TDLib gives it.
    static func document(_ m: [String: Any], _ prefix: String) -> (name: String, file: Int, bytes: Int)? {
        guard m["sending_state"] == nil, let c = m["content"] as? [String: Any], c["@type"] as? String == "messageDocument", let cap = (c["caption"] as? [String: Any])?["text"] as? String, cap.hasPrefix(mark + prefix),
              let d = (c["document"] as? [String: Any])?["document"] as? [String: Any], let id = (d["id"] as? NSNumber)?.intValue, let n = (d["size"] as? NSNumber)?.intValue else { return nil }
        return (name: String(cap.dropFirst(mark.count)), file: id, bytes: n)
    }
}

/// Where the packs are kept (Telegram; a folder in the test). The calls come back on any thread.
protocol SLRemote: AnyObject {
    func names(_ prefix: String, _ done: @escaping ([String: Int]?) -> Void)          // what is there: name, bytes; nil: could not be asked
    func put(_ file: URL, _ name: String, _ done: @escaping (Bool) -> Void)
    func get(_ name: String, to: URL, _ done: @escaping (Bool) -> Void)
}

/// Carries the files there and back. Everything here waits for its answers: call it off the main thread.
final class SLCourier {
    let level: String, remote: SLRemote, root: URL, tmp: URL; let say: (String, Double) -> Void; let stop: () -> Bool
    var tries = 6, pause = 4.0, abreast = 3, patience = 1800.0, quality = DispatchQoS.QoSClass.userInitiated
    private let lock = NSLock(); private(set) var sent = 0, got = 0, kept = 0          // (packs sent, packs fetched, files that were here already)
    /// root: the app's own folder for what is fetched; tmp: for one pack each of those under way.
    init(level: String, remote: SLRemote, root: URL, tmp: URL, say: @escaping (String, Double) -> Void = { _, _ in }, stop: @escaping () -> Bool = { false }) { self.level = level; self.remote = remote; self.root = root; self.tmp = tmp; self.say = say; self.stop = stop }
    private var prefix: String { return level + ".store/" }
    private final class Answer<T> { var v: T? }
    private func ask<T>(within most: Double = .infinity, _ f: (@escaping (T) -> Void) -> Void) -> T? {
        let s = DispatchSemaphore(value: 0), a = Answer<T>(); f { v in self.lock.lock(); a.v = v; self.lock.unlock(); s.signal() }
        guard s.wait(timeout: .now() + min(patience, most)) == .success else { return nil }; lock.lock(); defer { lock.unlock() }; return a.v
    }
    private func again(_ f: () throws -> Bool) rethrows -> Bool {
        for k in 0..<tries { if stop() { return false }; if try f() { return true }; if k + 1 < tries { Thread.sleep(forTimeInterval: pause * Double(k + 1)) } }; return false
    }
    private func there() throws -> [String: Int] {
        var r: [String: Int]?; _ = again { r = ask(within: 600) { self.remote.names(self.prefix, $0) } ?? nil; return r != nil }
        if stop() { throw SLStoreError("stopped") }; guard let r = r else { throw SLStoreError("Telegram did not answer. Is this iPhone online?") }; return r
    }
    /// Some at a time; the first fault ends it.
    private func each<T>(_ list: [T], pick: (([T]) -> Int)? = nil, _ f: @escaping (T) throws -> Void) throws {          // (pick: which of those left comes next)
        let gate = DispatchSemaphore(value: abreast), group = DispatchGroup(); var fault: Error?, left = list
        // (Telegram serves of several wishes the last one first: on 26 December, 11:09 one of the first packs waited behind every later one, and the game could not start after 2 GB. So nothing is asked for while one that was asked for `abreast` places before is still out)
        let turn = NSCondition(); var out = Set<Int>(), asked = 0
        while !left.isEmpty {
            gate.wait(); lock.lock(); let bad = fault != nil; lock.unlock(); if bad || stop() { gate.signal(); break }
            let n: Int = asked; asked += 1; turn.lock(); while let old = out.min(), n - old > abreast, !stop() { turn.wait(until: Date().addingTimeInterval(1)) }; out.insert(n); turn.unlock()
            let x: T = left.remove(at: pick?(left) ?? 0)
            DispatchQueue.global(qos: quality).async(group: group) { defer { turn.lock(); out.remove(n); turn.broadcast(); turn.unlock(); gate.signal() }; do { try f(x) } catch { self.lock.lock(); if fault == nil { fault = error }; self.lock.unlock() } }
        }
        group.wait(); if let e = fault { throw e }; if stop() { throw SLStoreError("stopped") }
    }
    private static func gb(_ n: Int) -> String { return String(format: "%.2f GB", Double(n) / 1e9) }

    /// The files of `folder` into the store. `known`: the list that came with the app: every file must be here and right, or nothing is sent.
    @discardableResult func send(from folder: URL, known: SLFiles.List?) throws -> SLFiles.List {
        var l: SLFiles.List
        if let k = known {
            var bad: [String] = [], done = 0; let total = max(1, k.total)
            for f in k.files where SLFiles.size(folder.appendingPathComponent(f.path)) != f.bytes { bad.append(f.path) }
            if bad.isEmpty { for f in k.files { if stop() { throw SLStoreError("stopped") }; if try SLFiles.sha(folder.appendingPathComponent(f.path)) != f.sha { bad.append(f.path) }; done += f.bytes; say("Checking the files on this iPhone: \(SLCourier.gb(done)) of \(SLCourier.gb(total))", Double(done) / Double(total)) } }
            guard bad.isEmpty else { throw SLStoreError("\(bad.count) of \(k.files.count) files on this iPhone are missing or not the right ones (\(bad[0])). Install SALTLINE from the Mac once more, then try again. Nothing was sent.") }
            l = k; l.packs = []
        } else { l = try SLFiles.scan(folder, level: level, say: { self.say("Checking the files on this iPhone: \(SLCourier.gb($0))", 0) }, stop: stop) }
        guard l.files.contains(where: { $0.path == "playback/index.json" }) else { throw SLStoreError("SALTLINE's pictures are not on this iPhone, so there is nothing to send") }
        say("Looking at what is in Telegram already", 0); let have = try there()
        try FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true)
        var jobs: [(Int, String, Int, Int)] = []; for g in SLFiles.groups { for c in SLFiles.cuts(l, g) { jobs.append((jobs.count, g, c.offset, c.bytes)) } }
        var packs = [SLFiles.Pack?](repeating: nil, count: jobs.count); var done = 0; let total = max(1, l.total), plan = l
        try each(jobs) { j in
            let t = self.tmp.appendingPathComponent("send-\(j.0).pack"); defer { try? FileManager.default.removeItem(at: t) }
            let h = try SLFiles.cut(plan, j.1, j.2, j.3, from: folder, to: t), name = self.prefix + String(h.prefix(24)) + ".pack"
            if have[name] != j.3 {
                guard self.again({ self.ask { self.remote.put(t, name, $0) } ?? false }) else { throw SLStoreError(self.stop() ? "stopped" : "Telegram did not take a pack. What has arrived stays; try again and it goes on from here.") }
                self.lock.lock(); self.sent += 1; self.lock.unlock()
            }
            self.lock.lock(); packs[j.0] = SLFiles.Pack(name: name, group: j.1, offset: j.2, bytes: j.3, sha: h); done += j.3; let d = done; self.lock.unlock()
            self.say("In Telegram: \(SLCourier.gb(d)) of \(SLCourier.gb(total))", Double(d) / Double(total))
        }
        l.packs = packs.compactMap { $0 }
        // the list goes last, under its day and its own sha256
        let data = try SLFiles.write(l), mark = String(SLFiles.hex(SHA256.hash(data: data)).prefix(12))
        let newestThere: String = have.keys.filter { $0.hasPrefix(prefix + "list-") && $0.hasSuffix(".json") }.max() ?? ""          // (only the newest counts: an older list of the same files behind another one would never be read)
        if !newestThere.hasSuffix("-" + mark + ".json") {
            let day = DateFormatter(); day.locale = Locale(identifier: "en_US_POSIX"); day.timeZone = TimeZone(identifier: "UTC"); day.dateFormat = "yyyyMMddHHmmss"
            let t = tmp.appendingPathComponent("list.json"); try data.write(to: t); defer { try? FileManager.default.removeItem(at: t) }
            let name = prefix + "list-" + day.string(from: Date()) + "-" + mark + ".json"
            guard again({ ask { self.remote.put(t, name, $0) } ?? false }) else { throw SLStoreError(stop() ? "stopped" : "Telegram did not take the list. Try again; the packs stay.") }
        }
        try confirm(l, samples: 2); return l
    }
    /// All packs of the list are there with their sizes, and some, taken by chance, come back as they went.
    func confirm(_ l: SLFiles.List, samples: Int) throws {
        say("Checking what Telegram holds", 1); let have = try there()
        guard !l.packs.isEmpty, l.packs.allSatisfy({ have[$0.name] == $0.bytes }) else { throw SLStoreError("Not everything arrived in Telegram. Try again; it sends only what is missing.") }
        for p in l.packs.shuffled().prefix(samples) { let t = try bring(p); try? FileManager.default.removeItem(at: t) }
    }
    private func bring(_ p: SLFiles.Pack) throws -> URL {
        try FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true); let t = tmp.appendingPathComponent(UUID().uuidString + ".pack")
        let ok = again { () -> Bool in
            if ask({ self.remote.get(p.name, to: t, $0) }) ?? false, SLFiles.size(t) == p.bytes, (try? SLFiles.sha(t)) == p.sha { return true }
            try? FileManager.default.removeItem(at: t); return false
        }
        if !ok { throw SLStoreError(stop() ? "stopped" : "A pack did not come back whole from Telegram. Try again; it goes on from here.") }; return t
    }
    /// The newest list in the store; nil: there is none.
    func newest() throws -> SLFiles.List? {
        guard let name = try there().keys.filter({ $0.hasPrefix(prefix + "list-") && $0.hasSuffix(".json") }).sorted().last else { return nil }
        try FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true); let t = tmp.appendingPathComponent(UUID().uuidString + ".json"); defer { try? FileManager.default.removeItem(at: t) }
        var l: SLFiles.List?
        _ = again { () -> Bool in try? FileManager.default.removeItem(at: t); guard ask({ self.remote.get(name, to: t, $0) }) ?? false, let d = try? Data(contentsOf: t), String(SLFiles.hex(SHA256.hash(data: d)).prefix(12)) == String(name.dropLast(5).suffix(12)) else { return false }; l = SLFiles.read(d); return true }
        guard let r = l, r.level == level, !r.packs.isEmpty else { throw SLStoreError(stop() ? "stopped" : "The list in Telegram could not be read") }; return r
    }
    static let mark = ".complete", startMark = ".drivable"
    /// The place on the road (centimetres along it) that a picture taken round the car belongs to: playback-ring/r<way><six figures>. nil: a file the game needs from its first frame on.
    static func place(_ path: String) -> Int? {
        guard path.hasPrefix("playback-ring/r") else { return nil }; let n = path.dropFirst(15), d = n.prefix { $0.isASCII && $0.isNumber }; guard d.count == 7 else { return nil }; return Int(d.dropFirst())
    }
    /// The files the game can start with are all here, of the list `id` (""; whichever).
    static func started(_ root: URL, _ id: String = "") -> Bool { guard let d = try? Data(contentsOf: root.appendingPathComponent(startMark)), let t = String(data: d, encoding: .utf8), !t.isEmpty else { return false }; return id.isEmpty || t == id }
    /// The game out of the store into `root`. What lies in `beside` (a level folder the Mac copied) or in `root` already is used, not fetched.
    /// First what the game starts with (a third of it); then `ready` is called, and the pictures round the car come in the order in which the car will want them: `at` says where on the road it is (centimetres). Andrew, 26 December: "it should be ahead
    /// of time". behind: the game is being played meanwhile, so nothing that lies here may be taken away: a newer list waits until the player asks for it.
    func fetch(beside: URL?, behind: Bool = false, at: @escaping () -> Int = { 0 }, ready: @escaping () -> Void = {}) throws {
        try? FileManager.default.removeItem(at: tmp)          // (packs of a run that iOS ended)
        say("Looking in Telegram", 0); guard let l = try newest() else { throw SLStoreError("SALTLINE's files are not in this Telegram account yet") }
        let fm = FileManager.default; try fm.createDirectory(at: root, withIntermediateDirectories: true)
        // (a file under its own name was checked before it got it: its size is enough. A half file belongs to the list it was begun with)
        let id = SLFiles.hex(SHA256.hash(data: try SLFiles.write(l))), stateAt = root.appendingPathComponent(".laid.json"); var laid: Set<String> = []
        if behind, !SLCourier.started(root, id) { throw SLStoreError("There is a newer SALTLINE in your Telegram. Close the game, open it again and touch FETCH to get it.") }
        try? fm.removeItem(at: root.appendingPathComponent(SLCourier.mark))
        if !SLCourier.started(root, id) { try? fm.removeItem(at: root.appendingPathComponent(SLCourier.startMark)) }
        if let d = try? Data(contentsOf: stateAt), let j = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any], j["list"] as? String == id { laid = Set(j["packs"] as? [String] ?? []) }
        else { for f in l.files { try? fm.removeItem(at: SLFiles.half(root, f)); let u = root.appendingPathComponent(f.path); if fm.fileExists(atPath: u.path), SLFiles.size(u) != f.bytes || (try? SLFiles.sha(u)) != f.sha { try? fm.removeItem(at: u) } } }
        func remember() { if let d = try? JSONSerialization.data(withJSONObject: ["list": id, "packs": Array(laid).sorted()] as [String: Any]) { try? d.write(to: stateAt, options: .atomic) } }
        remember(); var want: Set<Int> = []
        for (k, f) in l.files.enumerated() {
            if stop() { throw SLStoreError("stopped") }
            if k % 200 == 0 { say("Looking at what is on this iPhone already", Double(k) / Double(l.files.count)) }
            let u = root.appendingPathComponent(f.path); if SLFiles.size(u) == f.bytes { kept += 1; continue }
            if let b = beside?.appendingPathComponent(f.path), SLFiles.size(b) == f.bytes, (try? SLFiles.sha(b)) == f.sha {
                try fm.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true); try? fm.removeItem(at: u)
                if (try? fm.linkItem(at: b, to: u)) != nil || (try? fm.copyItem(at: b, to: u)) != nil, SLFiles.size(u) == f.bytes { kept += 1; continue }
            }
            want.insert(k)
        }
        let whole = l; func holds(_ p: SLFiles.Pack) -> [Int] { return SLFiles.spans(whole, p.group, p.offset, p.bytes).map { $0.file } }
        var need = l.packs.filter { p in !laid.contains(p.name) && holds(p).contains { want.contains($0) } }
        let bytes: Int = need.reduce(0) { $0 + $1.bytes }
        if let v = (try? fm.attributesOfFileSystem(forPath: root.path))?[.systemFreeSize] as? NSNumber, v.intValue < bytes + 600_000_000 { throw SLStoreError("This iPhone needs \(SLCourier.gb(bytes + 600_000_000)) of free room; it has \(SLCourier.gb(v.intValue)).") }
        // which files a pack closes, which packs a file waits for; a file that is whole gets its name at once, so that the game can have it
        var waits: [Int: Int] = [:]; for p in l.packs where !laid.contains(p.name) { for k in holds(p) where want.contains(k) { waits[k, default: 0] += 1 } }
        func name(_ k: Int) -> Bool {
            let f = whole.files[k], h = SLFiles.half(root, f), u = root.appendingPathComponent(f.path); guard SLFiles.size(h) == f.bytes, (try? SLFiles.sha(h)) == f.sha else { return false }
            try? fm.removeItem(at: u); return (try? fm.moveItem(at: h, to: u)) != nil
        }
        let start: Set<String> = Set(l.packs.filter { p in holds(p).contains { SLCourier.place(whole.files[$0].path) == nil } }.map { $0.name }); var told = false
        func canStart() -> Bool { for (k, f) in whole.files.enumerated() where SLCourier.place(f.path) == nil && f.bytes > 0 { if want.contains(k) || SLFiles.size(root.appendingPathComponent(f.path)) != f.bytes { return false } }; return true }
        func tell() { if told || !canStart() { return }; for f in whole.files where f.bytes == 0 { let u = root.appendingPathComponent(f.path); if !fm.fileExists(atPath: u.path) { try? fm.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true); _ = fm.createFile(atPath: u.path, contents: nil) } }
            told = true; try? Data(id.utf8).write(to: root.appendingPathComponent(SLCourier.startMark), options: .atomic); ready() }
        var spots: [String: [Int]] = [:]; for p in l.packs { spots[p.name] = Set(holds(p).compactMap { SLCourier.place(whole.files[$0].path).map { $0 / 1000 } }).sorted() }          // (tens of metres)
        let known: [Int] = spots.values.flatMap { $0 }, first: Int = known.min() ?? 0, lap: Int = max(1, (known.max() ?? 0) - first + 1)
        func next(_ left: [SLFiles.Pack]) -> Int {          // (what the game starts with; then the pack that holds the place the car comes to soonest: the road is a round)
            if let k = left.firstIndex(where: { start.contains($0.name) }) { return k }; let here: Int = max(first, at() / 1000) - 2
            var best = 0, least = Int.max; for (k, p) in left.enumerated() { for s in spots[p.name] ?? [] { let d: Int = ((s - here) % lap + lap) % lap; if d < least { least = d; best = k } } }; return best
        }
        let fromStart: Int = need.reduce(0) { start.contains($1.name) ? $0 + $1.bytes : $0 }; tell()
        var done = 0; let began = Date()
        for round in 0..<3 {
            try each(need, pick: next) { p in
                let t = try self.bring(p); defer { try? FileManager.default.removeItem(at: t) }
                self.lock.lock(); defer { self.lock.unlock() }
                try SLFiles.lay(whole, p, t, into: self.root, wanted: want); laid.insert(p.name); remember(); self.got += 1; done += p.bytes
                if round == 0 { for k in holds(p) where want.contains(k) { waits[k, default: 1] -= 1; if waits[k] == 0, whole.files[k].bytes > 0, name(k) { want.remove(k) } }; if start.contains(p.name) { tell() } }
                let s = max(1, Date().timeIntervalSince(began)), rate = Double(done) / s, goal: Int = told ? bytes : fromStart, left = Double(max(0, goal - done)) / max(1, rate)
                self.say((told ? "From Telegram, ahead of the car: " : "From Telegram, to start with: ") + "\(SLCourier.gb(done)) of \(SLCourier.gb(goal))" + (round == 0 && s > 5 ? String(format: ", about %.0f min left", max(1, left / 60)) : ""), Double(done) / Double(max(1, goal)))
            }
            // every file whole: checked, then given its name
            say("Checking the files", 1); var bad: [Int] = []
            for k in want.sorted() {
                let f = l.files[k], h = SLFiles.half(root, f), u = root.appendingPathComponent(f.path); if stop() { throw SLStoreError("stopped") }
                if f.bytes == 0 { try fm.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true); _ = fm.createFile(atPath: u.path, contents: nil); want.remove(k); continue }
                if SLFiles.size(h) == f.bytes, (try? SLFiles.sha(h)) == f.sha { try? fm.removeItem(at: u); try fm.moveItem(at: h, to: u); want.remove(k) } else { try? fm.removeItem(at: h); bad.append(k) }
            }
            tell(); if bad.isEmpty { break }
            need = l.packs.filter { p in holds(p).contains { want.contains($0) } }; for p in need { laid.remove(p.name) }; remember()
            if round == 2 { throw SLStoreError("\(bad.count) files did not come whole. Try again; it goes on from here.") }
        }
        try Data(id.utf8).write(to: root.appendingPathComponent(SLCourier.mark), options: .atomic); try? fm.removeItem(at: stateAt)
    }
}
