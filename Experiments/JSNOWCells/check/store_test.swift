// Runs the carrying of SALTLINE's files (Sources/Store.swift) on a Mac, with a folder in place of Telegram: usage: store_test LEVELFOLDER LIST-MADE-BY-PYTHON.json WORK OUT-OF-tg_send_test.py
import Foundation
import CryptoKit

final class FolderRemote: SLRemote {
    let at: URL; let lock = NSLock(); var puts = 0, gets = 0, failPutAfter = Int.max, failGetAfter = Int.max, spoilOnce: Set<Int> = [], silent = 0
    init(_ u: URL) { at = u; try! FileManager.default.createDirectory(at: u, withIntermediateDirectories: true) }
    private func file(_ n: String) -> URL { return at.appendingPathComponent(n.replacingOccurrences(of: "/", with: "~")) }
    func names(_ prefix: String, _ done: @escaping ([String: Int]?) -> Void) {
        lock.lock(); let s = silent > 0; if s { silent -= 1 }; lock.unlock(); if s { done(nil); return }
        var o: [String: Int] = [:]; for n in (try? FileManager.default.contentsOfDirectory(atPath: at.path)) ?? [] { let m = n.replacingOccurrences(of: "~", with: "/"); if m.hasPrefix(prefix) { o[m] = SLFiles.size(at.appendingPathComponent(n)) } }; done(o)
    }
    func put(_ f: URL, _ n: String, _ done: @escaping (Bool) -> Void) {
        lock.lock(); puts += 1; let ok = puts <= failPutAfter; lock.unlock()
        DispatchQueue.global().async { [self] in if ok { try? FileManager.default.removeItem(at: file(n)); try! FileManager.default.copyItem(at: f, to: file(n)) }; done(ok) }
    }
    func get(_ n: String, to: URL, _ done: @escaping (Bool) -> Void) {
        lock.lock(); gets += 1; let k = gets, ok = gets <= failGetAfter; lock.unlock()
        DispatchQueue.global().async { [self] in
            guard ok, var d = try? Data(contentsOf: file(n)) else { done(false); return }
            if spoilOnce.contains(k), d.count > 10 { d[d.count / 2] ^= 1 }; done((try? d.write(to: to)) != nil)
        }
    }
}
/// Telegram's own way with several wishes: one at a time, the last one asked for first.
final class LastFirst: SLRemote {
    let inner: FolderRemote; let lock = NSLock(); var pile: [() -> Void] = [], busy = false; init(_ r: FolderRemote) { inner = r }
    func names(_ p: String, _ d: @escaping ([String: Int]?) -> Void) { inner.names(p, d) }
    func put(_ f: URL, _ n: String, _ d: @escaping (Bool) -> Void) { inner.put(f, n, d) }
    private func next() { lock.lock(); guard !busy, let f = pile.popLast() else { lock.unlock(); return }; busy = true; lock.unlock(); DispatchQueue.global().asyncAfter(deadline: .now() + 0.02) { f() } }
    func get(_ n: String, to: URL, _ d: @escaping (Bool) -> Void) { lock.lock(); pile.append { self.inner.get(n, to: to) { ok in d(ok); DispatchQueue.global().asyncAfter(deadline: .now() + 0.01) { self.lock.lock(); self.busy = false; self.lock.unlock(); self.next() } } }; lock.unlock(); next() }
}
/// Saved Messages as the Mac's sender left them (check/standin/telethon): read page by page, the newest first, by SLMessage, as TelegramLink.kept does it.
final class SavedMessages: SLRemote {
    let at: URL; var all: [[String: Any]]; let lock = NSLock(); var file: [String: Int] = [:], puts = 0
    init(_ u: URL) { at = u; all = ((try? JSONSerialization.jsonObject(with: Data(contentsOf: u.appendingPathComponent("messages.json")))) as? [[String: Any]]) ?? [] }
    var packs: Int { return Set(all.compactMap { SLMessage.document($0, "saltlinetest.store/")?.name }.filter { $0.hasSuffix(".pack") }).count }
    func names(_ prefix: String, _ done: @escaping ([String: Int]?) -> Void) {
        lock.lock(); var o: [String: Int] = [:]; file = [:]; for m in all.reversed() { if let d = SLMessage.document(m, prefix), o[d.name] == nil { o[d.name] = d.bytes; file[d.name] = d.file } }; lock.unlock(); done(o)
    }
    func put(_ f: URL, _ n: String, _ done: @escaping (Bool) -> Void) {
        lock.lock(); puts += 1; let id = 100_000 + puts; try! FileManager.default.copyItem(at: f, to: at.appendingPathComponent("\(id).bin"))
        all.append(["content": ["@type": "messageDocument", "caption": ["text": SLMessage.mark + n], "document": ["document": ["id": id, "size": SLFiles.size(f) ?? 0]]]]); lock.unlock(); done(true)
    }
    func get(_ n: String, to: URL, _ done: @escaping (Bool) -> Void) {
        lock.lock(); let k = file[n]; lock.unlock(); guard let k = k else { done(false); return }
        DispatchQueue.global().async { [self] in try? FileManager.default.removeItem(at: to); done((try? FileManager.default.copyItem(at: at.appendingPathComponent("\(k).bin"), to: to)) != nil) }
    }
}
var failures = 0
func check(_ ok: Bool, _ what: String) { print(ok ? "ok      " : "FAILED  ", what); if !ok { failures += 1 } }
func fault(_ f: () throws -> Void) -> String { do { try f(); return "" } catch { return "\(error)" } }

@main struct StoreTest {
    static func main() throws {
        let a = CommandLine.arguments, level = URL(fileURLWithPath: a[1]), work = URL(fileURLWithPath: a[3]), fm = FileManager.default, name = "saltlinetest"
        var known = SLFiles.read(try Data(contentsOf: URL(fileURLWithPath: a[2])))!; let mine = try SLFiles.scan(level, level: name)
        check(known.files == mine.files, "Python's list and the app's own are the same (\(mine.files.count) files, \(mine.total) bytes, order and sha256)")
        known.level = name; known.packBytes = 1 << 20
        func courier(_ r: SLRemote, _ root: String, stop: @escaping () -> Bool = { false }) -> SLCourier { let c = SLCourier(level: name, remote: r, root: work.appendingPathComponent(root), tmp: work.appendingPathComponent("tmp"), stop: stop); c.pause = 0.01; c.tries = 2; return c }
        func same(_ root: String) -> Bool { return known.files.allSatisfy { SLFiles.size(work.appendingPathComponent(root + "/" + $0.path)) == $0.bytes && (try? SLFiles.sha(work.appendingPathComponent(root + "/" + $0.path))) == $0.sha } }
        // sending
        let r = FolderRemote(work.appendingPathComponent("remote")); r.failPutAfter = 5; var c = courier(r, "x")
        check(fault { _ = try c.send(from: level, known: known) }.contains("did not take"), "sending broken off after 5 packs says so")
        let early = try fm.contentsOfDirectory(atPath: r.at.path); check(!early.contains { $0.contains("list-") }, "no list while packs are missing")
        check(fault { try courier(r, "early").fetch(beside: nil) }.contains("not in this Telegram"), "nothing to fetch before the list is there")
        r.failPutAfter = .max; r.silent = 1; c = courier(r, "x"); let l = try c.send(from: level, known: known); print("        packs", l.packs.count, "sent now", c.sent)
        check(c.sent == l.packs.count - 5, "the second try sends only what was missing")
        c = courier(r, "x"); try c.send(from: level, known: known); let lists = try fm.contentsOfDirectory(atPath: r.at.path).filter { $0.contains("list-") }.count; check(c.sent == 0 && lists == 1, "a third time sends nothing at all")
        var wrong = known; wrong.files[3] = SLFiles.File(path: known.files[3].path, bytes: known.files[3].bytes, sha: String(repeating: "0", count: 64)); let before = r.puts
        check(fault { _ = try courier(r, "x").send(from: level, known: wrong) }.contains("not the right ones") && r.puts == before, "a wrong file on the phone: nothing is sent")
        // fetching
        c = courier(r, "all"); try c.fetch(beside: nil); check(same("all") && c.got == l.packs.count, "everything fetched, every file the same")
        c = courier(r, "all"); try c.fetch(beside: nil); check(c.got == 0 && c.kept == known.files.count, "fetched again: nothing is loaded")
        c = courier(r, "beside"); try c.fetch(beside: level); check(same("beside") && c.got == 0, "all files on the phone already: nothing is loaded")
        try fm.removeItem(at: work.appendingPathComponent("beside")); let part = work.appendingPathComponent("part"); try fm.copyItem(at: level, to: part)
        for f in known.files.filter({ $0.group == "ring" }).dropFirst(3).prefix(4) { try fm.removeItem(at: part.appendingPathComponent(f.path)) }
        c = courier(r, "beside"); try c.fetch(beside: part); check(same("beside") && c.got > 0 && c.got < l.packs.count, "four files missing: only their packs are loaded (\(c.got) of \(l.packs.count))")
        r.failGetAfter = r.gets + 7; c = courier(r, "broken"); check(fault { try c.fetch(beside: nil) }.contains("did not come back"), "fetching broken off says so"); let first = c.got
        check(!fm.fileExists(atPath: work.appendingPathComponent("broken/" + SLCourier.mark).path), "a half fetched game is not marked as whole")
        r.failGetAfter = .max; c = courier(r, "broken"); try c.fetch(beside: nil); check(same("broken") && c.got == l.packs.count - first && first > 0, "it goes on from there: \(first) before, \(c.got) after")
        check(fm.fileExists(atPath: work.appendingPathComponent("broken/" + SLCourier.mark).path) && !fm.enumerator(at: work.appendingPathComponent("broken"), includingPropertiesForKeys: nil)!.contains { ($0 as! URL).path.hasSuffix(".part") }, "marked as whole, no half files left")
        r.spoilOnce = [r.gets + 3, r.gets + 4]; c = courier(r, "spoilt"); try c.fetch(beside: nil); check(same("spoilt"), "two packs damaged on the way: fetched again")
        // the start first, then ahead of the car: ready() comes once, when all that the game starts with is there and right; from then on the pictures come by their place on the road
        do {
            let at = work.appendingPathComponent("ahead"), g0 = r.gets; var calls = 0, whole = false, gotThen = 0, order: [Int] = []; c = courier(r, "ahead"); c.abreast = 1
            try c.fetch(beside: nil, at: { 570_000 }, ready: { calls += 1; gotThen = r.gets - g0
                whole = known.files.allSatisfy { f in SLCourier.place(f.path) != nil || (SLFiles.size(at.appendingPathComponent(f.path)) == f.bytes && (try? SLFiles.sha(at.appendingPathComponent(f.path))) == f.sha) } })
            for p in l.packs { let s = SLFiles.spans(l, p.group, p.offset, p.bytes).compactMap { SLCourier.place(l.files[$0.file].path) }; if let m = s.min() { order.append(m) } }
            check(calls == 1 && whole && gotThen < l.packs.count, "the game can start after \(gotThen - 1) of \(l.packs.count) packs, all it starts with is right"); check(same("ahead") && SLCourier.started(at), "then the rest comes, every file the same")
            var first = 0; c = courier(r, "place"); c.abreast = 1; var seen = false
            r.failGetAfter = r.gets + gotThen + 1; _ = fault { try c.fetch(beside: nil, at: { 570_000 }, ready: { seen = true }) }; r.failGetAfter = .max; let here = work.appendingPathComponent("place")
            first = known.files.filter { SLCourier.place($0.path) != nil && SLFiles.size(here.appendingPathComponent($0.path)) == $0.bytes }.filter { abs((SLCourier.place($0.path) ?? 0) - 570_000) < 6000 }.count
            check(seen && first > 20, "the first pictures after the start are those where the car is (\(first) files there within 60 m of it, on a road of 900 m)")
            check(!fm.fileExists(atPath: here.appendingPathComponent(SLCourier.mark).path) && SLCourier.started(here), "broken off after that: it can be driven, and is not marked as whole")
            do { let slow = LastFirst(r), g1 = r.gets; var then = 0; c = courier(slow, "lastfirst"); c.patience = 60; try c.fetch(beside: nil, at: { 570_000 }, ready: { then = r.gets - g1 }); check(same("lastfirst") && then > 0 && then <= gotThen + 4, "a remote that serves the last wish first: the game can start after \(then - 1) packs (\(gotThen - 1) are needed)") }
            var again = 0; c = courier(r, "place"); try c.fetch(beside: nil, behind: true, ready: { again += 1 }); check(same("place") && again == 1 && fm.fileExists(atPath: here.appendingPathComponent(SLCourier.mark).path), "while it is played the rest comes, and it is whole")
        }
        // a later version: one file changed, the store keeps both, the newest list counts
        let next = work.appendingPathComponent("next"); try fm.copyItem(at: level, to: next); let f = known.files.first { $0.path == "playback-car/envs.json" }!; try Data("changed".utf8).write(to: next.appendingPathComponent(f.path)); Thread.sleep(forTimeInterval: 1.1)
        c = courier(r, "all"); let k2 = try { () -> SLFiles.List in var s = try SLFiles.scan(next, level: name); s.packBytes = 1 << 20; return s }(); try c.send(from: next, known: k2); check(c.sent > 0 && c.sent < l.packs.count, "a changed file: only its group is sent again from there on (\(c.sent) packs)")
        c = courier(r, "all"); try c.fetch(beside: nil); check((try? Data(contentsOf: work.appendingPathComponent("all/" + f.path))) == Data("changed".utf8) && c.kept == known.files.count - 1, "the new version is fetched, the other files stay")
        let sizes = r.gets; c = courier(r, "ahead"); check(fault { try c.fetch(beside: nil, behind: true) }.contains("newer SALTLINE") && same("ahead"), "a newer version while the game is played: nothing is taken away (\(r.gets - sizes) list read)")
        var n = 0; c = courier(r, "stopped", stop: { n += 1; return n > 40 }); check(fault { try c.fetch(beside: nil) } == "stopped", "stopping stops")
        // what the Mac's sender put into Telegram (tg_send_test.py: messages as TDLib shows them), found and taken by the phone's own code
        if a.count > 4 {
            let tg = SavedMessages(URL(fileURLWithPath: a[4]).appendingPathComponent("telegram")), sentBy = SLFiles.read(try Data(contentsOf: URL(fileURLWithPath: a[4]).appendingPathComponent("list.json")))!
            c = courier(tg, "frommac"); let newest = try c.newest(); check(newest?.files == sentBy.files && (newest?.packs.count ?? 0) == tg.packs, "the Mac's list is found among \(tg.all.count) messages: \(newest?.packs.count ?? 0) packs")
            c = courier(tg, "frommac"); try c.fetch(beside: nil); check(same("frommac") && c.got == tg.packs, "all \(c.got) packs the Mac sent are taken, every file the same by sha256")
            c = courier(tg, "x"); try c.send(from: level, known: sentBy); check(c.sent == 0 && tg.puts == 0, "the phone sending the same game sends nothing: names, cuts and the list are the same to the byte")
            c = courier(tg, "x"); try c.send(from: next, known: { () -> SLFiles.List in var s = try SLFiles.scan(next, level: name); s.packBytes = 1 << 20; return s }()); check(c.sent > 0, "a later version from the phone goes on top (\(c.sent) packs)")
        } else { check(false, "no messages from the Mac's sender") }
        for bad in ["../x", "playback/../../x", "car/a/b", "Library/x", "playback/k540000.astc", "playback-ring/got-1.json"] { check(SLFiles.group(bad) == nil, "not one of the game's files: \(bad)") }
        print(failures == 0 ? "STORE TEST OK" : "STORE TEST: \(failures) FAILED"); exit(failures == 0 ? 0 : 1)
    }
}
