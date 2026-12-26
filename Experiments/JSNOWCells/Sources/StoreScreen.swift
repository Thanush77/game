// SALTLINE's files and the player's Telegram: the screen for it, and where the game takes its files from (25 December 2026; Store.swift does the carrying).
// The player signs in himself, here: phone number, code, and the password if he has set one go straight into Telegram's own library and are kept nowhere else.
//   -no-store     none of this: no screen, and the files only from where the Mac put them, as before
//   -store        the screen at the start, also when the files are here
//   -store-send   sends by itself as soon as Telegram is signed in; -store-fetch: fetches by itself (for a run watched from the Mac: Documents/store-status.json)
//   -store-telegram   the Mac's copy on this iPhone counts for nothing (it stays where it is): the game takes only the files that came from Telegram, and FETCH brings every pack.
//                 To prove the way through Telegram without removing anything; it needs the room of the game a second time (7 GB)
import SwiftUI
import Combine
import UIKit

/// Where a level's files are: what the Mac copied (Documents/games), or what came from Telegram (Application Support/saltline-store).
enum SLWhere {
    static let on: Bool = LaunchArgs.all.contains("-drive") && !LaunchArgs.all.contains("-no-store")
    static let onlyTelegram: Bool = LaunchArgs.all.contains("-store-telegram")
    static let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    static let home: URL = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("saltline-store", isDirectory: true)
    static func copied(_ level: String) -> URL { return documents.appendingPathComponent("games/" + level + ".stream") }
    static func fetched(_ level: String) -> URL { return home.appendingPathComponent(level + ".stream") }
    private static func has(_ u: URL, _ p: String) -> Bool { return FileManager.default.fileExists(atPath: u.appendingPathComponent(p).path) }
    /// For drive-status.json: whose files the game is running on.
    static let from: String = { let l: String = Game.owGameName(LaunchArgs.all); guard let f = folder(l) else { return "neither copy is whole" }; return f == copied(l) ? "copied from the Mac" : "fetched from Telegram" }()
    /// The game runs on files from Telegram of which some are still to come: the pictures round the car, further along the road.
    static func partly(_ level: String) -> Bool { guard let f = folder(level) else { return false }; return f == fetched(level) && !has(f, SLCourier.mark) }
    static func whole(_ u: URL) -> Bool { return has(u, "base.jsnw") && has(u, "playback/index.json") }
    /// The folder the game is to use, or nil: neither is whole (then the app looks where it always did).
    static func folder(_ level: String) -> URL? {
        guard on else { return nil }
        if !onlyTelegram, whole(copied(level)) { return copied(level) }
        let f = fetched(level); return (has(f, SLCourier.mark) || SLCourier.started(f)) && whole(f) ? f : nil
    }
}

final class SLTelegram: SLRemote {
    private var kept: [String: TelegramLink.Kept] = [:]; private let lock = NSLock()
    func names(_ prefix: String, _ done: @escaping ([String: Int]?) -> Void) {
        TelegramLink.shared.kept(prefix: prefix) { [weak self] k in
            guard let me = self, let k = k else { done(nil); return }
            me.lock.lock(); me.kept = k; me.lock.unlock(); done(k.mapValues { $0.bytes })
        }
    }
    func put(_ file: URL, _ name: String, _ done: @escaping (Bool) -> Void) { TelegramLink.shared.uploadOne(file: file, name: name, completion: done) }
    func get(_ name: String, to: URL, _ done: @escaping (Bool) -> Void) {
        lock.lock(); let k = kept[name]; lock.unlock()
        if let k = k { TelegramLink.shared.bring(k, to: to, completion: done) } else { done(false) }
    }
}

final class SLStore: ObservableObject {
    static let shared = SLStore()
    @Published var open: Bool = LaunchArgs.all.contains("-store") && SLWhere.on
    @Published var busy = false; @Published var note = ""; @Published var trouble = ""; @Published var good = ""; @Published var share = 0.0
    @Published var here = SLStore.playable; @Published var partly = SLWhere.on && SLWhere.partly(Game.owGameName(LaunchArgs.all)); private var watch: AnyCancellable?
    private let remote = SLTelegram(), lock = NSLock(); private var halt = false; private var said = 0.0, began = false
    let level: String = Game.owGameName(LaunchArgs.all)
    static var playable: Bool { return !SLWhere.on || SLWhere.folder(Game.owGameName(LaunchArgs.all)) != nil }
    /// No pictures of the coast anywhere on this iPhone: the store's screen instead of the game. (A level built into the app, or a run from the Mac without pictures, is not held up.)
    static var needed: Bool {
        guard SLWhere.on, LaunchArgs.all.contains("-playback"), !LaunchArgs.all.contains("-autodrive"), !LaunchArgs.all.contains("-telegram"), !LaunchArgs.all.contains("-keep-level") else { return false }
        return !playable && !FileManager.default.fileExists(atPath: SLWhere.documents.appendingPathComponent("playback/index.json").path)
    }
    private var awake = false
    private var stopped: Bool { lock.lock(); defer { lock.unlock() }; return halt }
    private func says(_ t: String, _ x: Double) {
        lock.lock(); let now = CACurrentMediaTime(), show: Bool = now - said > 0.2 || x >= 1; if show { said = now }; lock.unlock(); if !show { return }
        DispatchQueue.main.async { self.note = t; self.share = x; self.status() }
    }
    private func status() {
        guard LaunchArgs.all.contains("-store-send") || LaunchArgs.all.contains("-store-fetch") else { return }
        let o: [String: Any] = ["note": note, "trouble": trouble, "done": good, "share": share, "busy": busy, "telegram": "\(TelegramLink.shared.step)", "playable": SLStore.playable]
        if let d = try? JSONSerialization.data(withJSONObject: o, options: [.prettyPrinted, .sortedKeys]) { try? d.write(to: SLWhere.documents.appendingPathComponent("store-status.json"), options: .atomic) }
    }
    private func courier() -> SLCourier {
        let c = SLCourier(level: level, remote: remote, root: SLWhere.fetched(level), tmp: FileManager.default.temporaryDirectory.appendingPathComponent("saltline-store", isDirectory: true),
                          say: { [weak self] t, x in self?.says(t, x) }, stop: { [weak self] in self?.stopped ?? true }); return c
    }
    private func run(_ done: String, _ f: @escaping (SLCourier) throws -> Void) {
        guard !busy, TelegramLink.shared.step == .ready else { return }
        lock.lock(); halt = false; lock.unlock(); busy = true; trouble = ""; good = ""; note = ""; share = 0; awake = UIApplication.shared.isIdleTimerDisabled; UIApplication.shared.isIdleTimerDisabled = true; let c = courier()
        try? FileManager.default.createDirectory(at: SLWhere.home, withIntermediateDirectories: true); var r = URLResourceValues(); r.isExcludedFromBackup = true; var h = SLWhere.home; try? h.setResourceValues(r)          // (7 GB that can be fetched again: not into the iPhone's backup)
        DispatchQueue.global(qos: .userInitiated).async {
            var fault = ""; do { try f(c) } catch { fault = (error as? SLStoreError)?.description ?? error.localizedDescription }
            NSLog("CELLS STORE %@ sent=%lld fetched=%lld kept=%lld", fault.isEmpty ? "done" : fault, Int64(c.sent), Int64(c.got), Int64(c.kept))
            DispatchQueue.main.async {
                self.busy = false; self.note = ""; self.share = 0; UIApplication.shared.isIdleTimerDisabled = self.awake; self.trouble = fault == "stopped" ? "Stopped. It goes on from here next time." : fault
                self.good = fault.isEmpty ? done : ""; self.here = SLStore.playable; self.partly = SLWhere.partly(self.level); self.status()
            }
        }
    }
    func stop() { lock.lock(); halt = true; lock.unlock(); note = "Stopping when the packs under way are through" }
    /// The list that the Mac laid beside the files (run_saltline.sh, saltline_store.py): what the game is made of. Without one the app makes its own of what lies there.
    private var known: SLFiles.List? {
        guard let u = SLWhere.folder(level)?.appendingPathComponent("saltline-store.json"), let d = try? Data(contentsOf: u), let l = SLFiles.read(d), l.level == level else { return nil }; return l
    }
    func send() {
        guard let f = SLWhere.folder(level) else { trouble = "SALTLINE's files are not on this iPhone, so there is nothing to send."; return }
        let k = known; run("All of SALTLINE is in your Telegram, and two packs were fetched back and checked.") { c in try c.send(from: f, known: k) }
    }
    func fetch(behind: Bool = false) {
        let b: URL? = SLWhere.onlyTelegram ? nil : SLWhere.copied(level)
        run("SALTLINE is on this iPhone.") { c in
            if behind { c.quality = .utility; c.abreast = 2 }
            try c.fetch(beside: b, behind: behind, at: { Playback.placeNow }, ready: { DispatchQueue.main.async { self.here = SLStore.playable; self.partly = SLWhere.partly(self.level); self.status() } })
        }
    }
    /// What earlier versions of SALTLINE left on this iPhone (levels of 17 to 22 December, some 7 GB): nothing reads them any more. Andrew said yes on 26 December, 11:32. Only folders of the game's own levels, never the one in use. -keep-old: they stay
    func tidy() {
        guard SLWhere.on, !LaunchArgs.all.contains("-keep-old"), level == "saltline047c416" else { return }; let mine = level
        DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 20) {
            let fm = FileManager.default; var gone: [String] = []
            for place in ["games", "streamed"] {
                let u = SLWhere.documents.appendingPathComponent(place)
                for n in (try? fm.contentsOfDirectory(atPath: u.path)) ?? [] {
                    let name = n.hasSuffix(".stream") ? String(n.dropLast(7)) : n; guard name.hasPrefix("saltline"), name != mine, name.count <= 15 else { continue }
                    if (try? fm.removeItem(at: u.appendingPathComponent(n))) != nil { gone.append(place + "/" + n) }
                }
            }
            if !gone.isEmpty { NSLog("CELLS STORE old levels removed: %@", gone.joined(separator: " ")); try? gone.joined(separator: "\n").write(to: SLWhere.documents.appendingPathComponent("tidied.txt"), atomically: true, encoding: .utf8) }
        }
    }
    /// The game was begun before all of it was here: the rest goes on coming while it is played, without a touch.
    func goOn() {
        guard partly, !busy, watch == nil else { return }; TelegramLink.shared.start()
        watch = TelegramLink.shared.$step.receive(on: DispatchQueue.main).sink { [weak self] s in guard let me = self, s == .ready, me.partly, !me.busy else { return }; me.watch = nil; DispatchQueue.main.async { me.fetch(behind: true) } }
    }
    /// The iPhone's copy goes; only after Telegram has shown that it holds every pack of the newest list, and that the list is of what lies here.
    func free() {
        let l = level, known = self.known
        run("The files are only in your Telegram now. They come back with one touch.") { c in
            guard let t = try c.newest() else { throw SLStoreError("The files are not in your Telegram yet. Nothing was removed.") }
            guard let f = SLWhere.folder(l) else { throw SLStoreError("There is nothing on this iPhone to remove.") }
            for x in t.files where SLFiles.size(f.appendingPathComponent(x.path)) != x.bytes { throw SLStoreError("What is in Telegram is not what is on this iPhone (\(x.path)). Send it first. Nothing was removed.") }
            if let k = known, k.files != t.files { throw SLStoreError("Telegram holds an older SALTLINE than this iPhone. Send it first. Nothing was removed.") }
            try c.confirm(t, samples: 3); var left: [String] = []
            for u in [SLWhere.fetched(l), SLWhere.copied(l)] where FileManager.default.fileExists(atPath: u.path) { do { try FileManager.default.removeItem(at: u) } catch { left.append(error.localizedDescription) } }
            if !left.isEmpty { throw SLStoreError("iOS did not let the game remove the copy that came from the Mac (\(left[0])).") }
        }
    }
    /// For runs watched from the Mac: also while nobody has signed in yet.
    func tell() { if !busy { status() } }
    func signedIn() { if began { return }; began = true; if LaunchArgs.all.contains("-store-send") { send() } else if LaunchArgs.all.contains("-store-fetch") { fetch() } }
}

/// Started from HALLOW's library (its card opens saltline-game://start?from=hallow): the pause menu then has LIBRARY, which opens HALLOW again. The game stays paused behind it.
final class SLHome: ObservableObject {
    static let shared = SLHome(); @Published var fromHallow = false
    func opened(_ u: URL) { if u.scheme == "saltline-game", LaunchArgs.all.contains("-drive") { fromHallow = URLComponents(url: u, resolvingAgainstBaseURL: false)?.queryItems?.contains { $0.name == "from" && $0.value == "hallow" } ?? false } }
    func leave() { guard let u = URL(string: "hallow-library://back") else { return }; UIApplication.shared.open(u, options: [:]) { ok in if !ok { self.fromHallow = false } } }
}

struct SLStoreScreen: View {
    @ObservedObject var store: SLStore; @ObservedObject var tg = TelegramLink.shared; let size: CGSize; let side: CGFloat; var close = true
    @State private var phone = ""; @State private var code = ""; @State private var password = ""; @State private var sure = false; @FocusState private var typing: Bool
    var body: some View {
        let w: CGFloat = size.width - side * 2 - 8
        return ZStack(alignment: .topLeading) {
            SL.ink
            ScrollView(showsIndicators: false) {
                VStack(alignment: .leading, spacing: 14) {
                    HStack(alignment: .bottom) { Text("FILES IN TELEGRAM").font(SL.font(24, .heavy)).foregroundColor(SL.line); Spacer(); if close { SLButton(title: "DONE", main: store.busy == false, w: 112, h: 44) { typing = false; store.open = false; SLBeep.tap() } } }
                    Rectangle().fill(SL.line).frame(height: 3)
                    say(store.here && store.partly ? "SALTLINE can be driven. The pictures all round the car go on coming from your Telegram, ahead of the car." : store.here ? "SALTLINE's files are on this iPhone." : "SALTLINE's files, about 7 GB, are not on this iPhone. They come from your own Telegram, once; use Wi-Fi. After the first 2 GB you can drive.")
                    account
                    if store.busy {
                        Text(store.note).font(SL.font(13, .semibold)).foregroundColor(SL.line)
                        ZStack(alignment: .leading) { Rectangle().fill(SL.line.opacity(0.25)); Rectangle().fill(SL.line).frame(width: max(0, min(1, CGFloat(store.share))) * min(520, w)) }.frame(width: min(520, w), height: 4)
                        say("Leave SALTLINE open and the iPhone on the charger until it is done."); SLButton(title: "STOP", w: 160, h: 48) { store.stop() }
                    }
                    if !store.trouble.isEmpty { Text(store.trouble).font(SL.font(13, .semibold)).foregroundColor(SL.lamp).fixedSize(horizontal: false, vertical: true) }
                    if !store.good.isEmpty { Text(store.good).font(SL.font(13, .semibold)).foregroundColor(SL.sea).fixedSize(horizontal: false, vertical: true) }
                }.frame(width: w, alignment: .leading).padding(.leading, side + 4).padding(.vertical, 18)
            }
        }.frame(width: size.width, height: size.height).contentShape(Rectangle()).onAppear { tg.start(); store.tell(); if tg.step == .ready { store.signedIn() } }.onChange(of: tg.step) { s in store.tell(); if s == .ready { store.signedIn() } }
    }
    private func say(_ t: String) -> some View { return Text(t).font(SL.font(12.5, .semibold)).foregroundColor(SL.line.opacity(0.9)).fixedSize(horizontal: false, vertical: true) }
    private func field<F: View>(_ name: String, _ f: F, _ button: String, _ act: @escaping () -> Void) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(name).font(SL.font(12.5, .semibold)).foregroundColor(SL.line)
            HStack(spacing: 10) { f.focused($typing).font(.system(size: 17)).foregroundColor(SL.line).padding(.horizontal, 12).frame(width: 300, height: 48).background(Rectangle().fill(SL.line.opacity(0.12))).overlay(Rectangle().stroke(SL.line.opacity(0.5), lineWidth: 1)); SLButton(title: button, main: true, w: 170, h: 48) { typing = false; act() } }
        }
    }
    @ViewBuilder private var account: some View {
        switch tg.step {
        case .starting: say("Connecting to Telegram")
        case .phone: say(tg.status); field("Your phone number, with the country code", TextField("Phone number", text: $phone, prompt: Text("+91").foregroundColor(SL.line.opacity(0.45))).keyboardType(.phonePad).textContentType(.telephoneNumber), "SEND CODE") { tg.sendPhone(phone) }
        case .code: say(tg.status); field("The code Telegram sent you", TextField("", text: $code).keyboardType(.numberPad).textContentType(.oneTimeCode), "SIGN IN") { tg.sendCode(code); code = "" }
        case .password: say(tg.status); field("Your Telegram password (two-step verification)", SecureField("", text: $password), "SIGN IN") { tg.sendPassword(password); password = "" }
        case .failed: Text(tg.status.contains("keys") ? "This build has no Telegram app keys, so it cannot reach Telegram. Install SALTLINE again from the Mac with TelegramConfig.plist in place." : tg.status).font(SL.font(13, .semibold)).foregroundColor(SL.lamp).fixedSize(horizontal: false, vertical: true)
        case .ready:
            say("Signed in" + (tg.account.isEmpty ? "" : " as " + tg.account) + ". The files lie in your Saved Messages, where only you see them.")
            if !store.busy {
                HStack(spacing: 10) {
                    if store.partly { SLButton(title: "FETCH THE REST", main: true, w: 280, h: 52) { store.fetch(behind: true) } }
                    else if store.here {
                        SLButton(title: "SEND TO TELEGRAM", main: true, w: 280, h: 52) { store.send() }
                        SLButton(title: sure ? "TOUCH AGAIN TO REMOVE" : "REMOVE FROM IPHONE", w: 310, h: 52) { if sure { sure = false; store.free() } else { sure = true } }
                    } else if close { say("Close SALTLINE and open it again: it then asks for its files at the start.") }          // (the game that is running still looks for them where they were)
                    else { SLButton(title: "FETCH FROM TELEGRAM", main: true, w: 320, h: 52) { store.fetch() } }
                }
            }
        }
    }
}

/// At the start without files: the store's screen alone, then the game.
struct SLStoreGate<Inside: View>: View {
    @ObservedObject var store = SLStore.shared; @State private var play = !SLStore.needed && !SLStore.shared.open; @ViewBuilder let game: () -> Inside
    var body: some View {
        if play { game().onAppear { store.goOn(); store.tidy() } }
        else {
            GeometryReader { g in
                let e: EdgeInsets = g.safeAreaInsets, whole = CGSize(width: g.size.width + e.leading + e.trailing, height: g.size.height + e.top + e.bottom), side: CGFloat = max(20, max(e.leading, e.trailing))
                ZStack(alignment: .topTrailing) {
                    SLStoreScreen(store: store, size: whole, side: side, close: false)
                    if store.here, !store.busy || store.partly { SLButton(title: "PLAY", main: true, w: 130, h: 44) { store.open = false; play = true }.padding(.trailing, side + 4).padding(.top, 18) }
                }.offset(x: -e.leading, y: -e.top)
            }.background(SL.ink.ignoresSafeArea()).statusBarHidden(true)
        }
    }
}
