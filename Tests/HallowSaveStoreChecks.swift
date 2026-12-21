// App save storage tested with an isolated folder and fake Telegram transport.
// The runner prepends the unmodified SaveGame/SaveStore source except folder URL.
import Foundation
import CryptoKit
struct PackError: Error, CustomStringConvertible { let description: String }
final class TelegramLink {
    static let shared = TelegramLink()
    var index: [String: Int] = [:]
    var downloads: [String: URL] = [:]
    var uploads: [(URL, String)] = []
    var uploadOK = false
    func uploadOne(file: URL, name: String, completion: @escaping (Bool) -> Void) { uploads.append((file, name)); completion(uploadOK) }
    func fetch(name: String, completion: @escaping (URL?) -> Void) { completion(downloads[name]) }
}
// INSERT_SAVE_STORE_SOURCE
func rejected(_ block: () throws -> Void) { do { try block(); fatalError("expected rejection") } catch {} }
func newest(_ name: String) -> Result<SaveGame?, Error> {
    var answer: Result<SaveGame?, Error>?
    SaveStore.newest(name) { answer = $0 }
    let end = Date().addingTimeInterval(3)
    while answer == nil && Date() < end { _ = RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.01)) }
    guard let result = answer else { fatalError("save callback missing") }; return result
}
let runtime = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
let digest = SHA256.hash(data: runtime).map { String(format: "%02x", $0) }.joined()
var s = SaveGame(game: "world-fixture", eye: [0, 0, 64], yaw: 0.5, pitch: 0.2, playSeconds: 60, savedAt: 1_800_000_000.125,
                 marks: [[1, 2, 3, 20, 0.5]], revision: 1, worldState: runtime, worldSHA256: digest, verticalVelocity: -3, onGround: false, safeEye: [0,0,64])
try SaveStore.write(s, toTelegram: true)
assert(SaveStore.local(s.game)?.worldState == runtime)
assert(FileManager.default.fileExists(atPath: TelegramLink.shared.uploads.last!.0.path)) // failed cloud send keeps data
let roundtrip = try JSONEncoder().encode(try newest(s.game).get()!)
let decoded = try SaveStore.decode(roundtrip, game: s.game); assert(decoded.worldState == runtime)
s.savedAt += 1;TelegramLink.shared.uploadOK = true;try SaveStore.write(s, toTelegram: true)
assert(!FileManager.default.fileExists(atPath: TelegramLink.shared.uploads.last!.0.path))
assert(SaveStore.local(s.game)?.savedAt == s.savedAt)
var old=s;old.savedAt-=10;rejected { try SaveStore.write(old,toTelegram:false) }
assert(SaveStore.local(s.game)?.savedAt == s.savedAt)
rejected { _ = try SaveStore.decode(roundtrip,game:"other-world") }
var invalid=s;invalid.worldSHA256="incorrect";rejected { try invalid.validate(for:s.game) }
invalid=s;invalid.revision=2;rejected { try invalid.validate(for:s.game) }
invalid=s;invalid.worldState=nil;rejected { try invalid.validate(for:s.game) }
invalid=s;invalid.eye=[Float.nan,0,0];rejected { try invalid.validate(for:s.game) }
invalid=s;invalid.game="../escape";rejected { try SaveStore.write(invalid,toTelegram:false) }
invalid=s;invalid.marks=[[1,2]];rejected { try invalid.validate(for:s.game) }
invalid=s;invalid.savedAt=Double.infinity;rejected { try invalid.validate(for:s.game) }
invalid=s;invalid.safeEye=[0];rejected { try invalid.validate(for:s.game) }
invalid=s;invalid.verticalVelocity=Float.infinity;rejected { try invalid.validate(for:s.game) }
rejected { _ = try SaveStore.decode(Data(repeating:32,count:SaveStore.maximumBytes+1),game:s.game) }
var legacy=s;legacy.revision=nil;legacy.worldState=nil;legacy.worldSHA256=nil
let legacyData=try JSONEncoder().encode(legacy);let decodedLegacy=try SaveStore.decode(legacyData,game:s.game);assert(decodedLegacy.worldState == nil)
// Cloud choice and errors cannot silently replace the current local save.
var remote=s;remote.savedAt+=50
let name="\(s.game).save/\(remote.savedAt).json"
let remoteURL=URL(fileURLWithPath:CommandLine.arguments[1]).appendingPathComponent("remote.json")
try JSONEncoder().encode(remote).write(to:remoteURL)
TelegramLink.shared.index[name]=1;TelegramLink.shared.downloads[name]=remoteURL
let fetched = try newest(s.game).get();assert(fetched?.savedAt == remote.savedAt)
try Data("broken".utf8).write(to:remoteURL)
rejected { _ = try newest(s.game).get() };assert(SaveStore.local(s.game)?.savedAt == s.savedAt)
TelegramLink.shared.downloads=[:];rejected { _ = try newest(s.game).get() }
let localURL=SaveStore.folder.appendingPathComponent(s.game+".json");try Data("broken local".utf8).write(to:localURL)
rejected { _ = try newest(s.game).get() }
rejected { try SaveStore.write(s, toTelegram:false) }
let damaged = try Data(contentsOf:localURL);assert(damaged == Data("broken local".utf8))
print("SAVE_STORE_PASS native_checkpoint_roundtrip=true legacy_read=true invalid_rejected=true cloud_failure_retained=true")
