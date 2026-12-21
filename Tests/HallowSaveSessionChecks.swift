// Production save/Exit methods with controlled scheduling at the native boundary.
import Foundation
import CryptoKit
import QuartzCore
struct PackError: Error, CustomStringConvertible { let description: String }
enum LaunchArgs { static let all = [String]() }
final class TelegramLink {
    static let shared=TelegramLink(); enum Step { case ready }; var step=Step.ready
    var index:[String:Int]=[:]
    func uploadOne(file:URL,name:String,completion:@escaping(Bool)->Void) { completion(false) }
    func fetch(name:String,completion:@escaping(URL?)->Void) { completion(nil) }
}
// INSERT_SAVE_STORE_SOURCE
final class WorldBoundary {
    var pending: ((Result<Data,PackError>)->Void)?
    func checkpoint(completion:@escaping(Result<Data,PackError>)->Void) { assert(pending==nil);pending=completion }
    func complete(_ data:Data) { let done=pending!;pending=nil;done(.success(data)) }
}
final class ViewState { var isPaused=false }
final class SoundState { func stop() {} }
final class HostState { func save()->Bool { true } }
func jn_title_close()->Int { 0 }
struct Camera { var eye=SIMD3<Float>(0,0,64);var yaw:Float=0;var pitchUp:Float=0 }
final class Game {
    static func owGameName(_ args:[String])->String { "world-fixture" }
    var freePlay=true,freeLoading=false,failed=false,freeSaving=false,freeSaveTelegram=false,freeNeedsReload=false,freeSessionClosed=false
    // INSERT_CALLBACK_TYPE
    var freeStart=CACurrentMediaTime(),freeVz:Float=0,freeOnGround=false
    var camera=Camera();var freeSafe:SIMD3<Float>?
    var worldMarks:[(place:SIMD4<Float>,strength:Float)]=[]
    var openWorld:WorldBoundary?=WorldBoundary();var hud=""
    var sound:SoundState?=SoundState();var saves:Int?;var host:HostState?
    var paused=false,gameMode=false,savedOnExit=false,fire=false,jump=false
    var view:ViewState?=ViewState();var move=SIMD2<Float>(0,0);var onExit:(()->Void)?
    func clearInput() { fire=false;jump=false;move = .zero }
// INSERT_SAVE_FREE_METHOD
// INSERT_EXIT_METHOD
}
let state=try Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[2]))
let g=Game();var exits=0
// Exit during autosave joins the one immutable state boundary and waits for disk.
g.onExit={ assert(SaveStore.local("world-fixture")?.worldState == state);exits+=1 }
g.saveFree(toTelegram:false);g.exit();assert(exits==0)
g.openWorld!.complete(state);assert(exits==1 && !g.freeSaving)
// Disk corruption is visible to the user and must not dismiss their live world.
let path=SaveStore.folder.appendingPathComponent("world-fixture.json")
try Data("damaged".utf8).write(to:path)
let h=Game();h.onExit={ exits+=1 };h.exit();h.openWorld!.complete(state)
assert(exits==1,"Exit must wait for a successful local save")
assert(h.hud.hasPrefix("Save failed:"));let stillDamaged=try Data(contentsOf:path);assert(stillDamaged==Data("damaged".utf8))
// A session/account closure during capture cannot write its state to another account.
try FileManager.default.removeItem(at:path)
let closed=Game();closed.saveFree(toTelegram:false);closed.failed=true;closed.openWorld!.complete(state)
assert(!FileManager.default.fileExists(atPath:path.path))
print("SAVE_SESSION_PASS coalesced_exit_waits=true write_failure_retains_session=true closed_session_cancelled=true")
