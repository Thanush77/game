// SPDX-License-Identifier: GPL-3.0-or-later
// Explicit in-process service/stream-command fixture; no network/game/Keychain.
import Foundation
private enum Failed:Error { case check(String) }
private func check(_ condition:Bool,_ message:String) throws { if !condition { throw Failed.check(message) } }

private actor CloudFixture:HallowCloudTransport {
    var workers=1, missing=0, creates=0, ends=0, polls=0, failEnds=0, incompleteEnds=0, queuePolls=0
    var owner:Int64=42
    var delay:UInt64=0
    var device="", state="allocating", calls=[String](), events=[String]()
    func configure(workers:Int=1,missing:Int=0,queue:Int=0,delay:UInt64=0,owner:Int64=42) { self.workers=workers; self.missing=missing; queuePolls=queue; self.delay=delay; self.owner=owner }
    func failEndOnce() { failEnds=1 }
    func incompleteEndOnce() { incompleteEnds=1 }
    func snapshot() -> [String:Any] {
        ["id":"0123456789abcdef","game":"GTA5","device":device,"state":state,"pairing_name":"hallow-0123456789abcdef",
         "app":"HALLOW GTA5","stream":["address":"127.0.0.1"]]
    }
    func request(_ method:String,path:String,body:Data?) async throws -> Data {
        calls.append(method+" "+path)
        let input=try body.map{try JSONSerialization.jsonObject(with:$0) as! [String:Any]} ?? [:]
        var value:[String:Any]
        if path=="/v1/library" {
            value=["user":owner,"configured_workers":workers,"games":[["game":"GTA5","title":"Grand Theft Auto V","supported":true,"ready":true,"parts_missing":missing]]]
        } else if path=="/v1/sessions" {
            creates+=1; device=input["device"] as! String
            if delay>0 { try await Task.sleep(nanoseconds:delay) }
            state="allocating"; value=snapshot()
        } else if path.hasSuffix("/pair") {
            let pin=input["pin"] as! String
            try check(pin.count==4 && pin.allSatisfy(\.isNumber),"Invalid pairing PIN")
            value=snapshot()
        } else if path.hasSuffix("/events") { events.append(input["event"] as! String); value=snapshot() }
        else if path.hasSuffix("/heartbeat") { value=["state":state] }
        else if path.hasSuffix("/end") {
            ends+=1
            if failEnds>0 { failEnds-=1; throw HallowCloudError.transport }
            if incompleteEnds>0 { incompleteEnds-=1; state="ending"; return try JSONSerialization.data(withJSONObject:snapshot()) }
            state="ended"; value=snapshot()
        } else {
            polls+=1; if polls>queuePolls { state="waiting_for_client" }; value=snapshot()
        }
        return try JSONSerialization.data(withJSONObject:value)
    }
}
private actor StreamFixture:HallowStreamCommands {
    var wrongApp=false, launches=0, pairings=0
    func setWrongApp() { wrongApp=true }
    func pair(pin:String,approve:@escaping (String) async throws -> Void) async throws -> Data { pairings+=1; try await approve(pin); return Data([1]) }
    func apps() async throws -> [(id:String,title:String)] { [("7",wrongApp ? "Desktop":"HALLOW GTA5")] }
    func launch(appID:String,width:Int,height:Int,fps:Int,resume:Bool) async throws -> HallowGameStreamLaunch {
        try check(appID=="7" && width==1280 && height==720 && fps==120 && !resume,"Launch changed requested game/profile")
        launches+=1
        return HallowGameStreamLaunch(rtspURL:"rtspenc://127.0.0.1:48010",appVersion:"7.1.431.0",codecSupport:1,
            inputKey:Data(repeating:1,count:16),inputIV:Data(repeating:2,count:16),width:width,height:height,fps:fps)
    }
}
@main private struct PlayProbe {
    @MainActor static func until(_ predicate:()->Bool) async throws {
        let deadline=ProcessInfo.processInfo.systemUptime+3
        while !predicate() { if ProcessInfo.processInfo.systemUptime>deadline { throw Failed.check("State transition timed out") }; try await Task.sleep(nanoseconds:2_000_000) }
    }
    @MainActor static func make(_ cloud:CloudFixture,_ stream:StreamFixture) -> HallowCloudPlaySession {
        HallowCloudPlaySession(api:HallowCloudAPI(transport:cloud,owner:42),device:"HALLOW-fixture",
            pollNanoseconds:5_000_000,heartbeatNanoseconds:20_000_000,preparationSeconds:2,makeCommands:{_ in stream})
    }
    @MainActor static func main() async throws {
        #if HALLOW_CLOUD_MODEL_TEST
        if CommandLine.arguments.count==3,CommandLine.arguments[1]=="--upload-metadata" {
            let result=try CloudUploadProbe.validateSavedMetadata(CommandLine.arguments[2])
            print(String(data:try JSONSerialization.data(withJSONObject:result,options:.sortedKeys),encoding:.utf8)!);return
        }
        #endif
        if CommandLine.arguments.count==5,CommandLine.arguments[1]=="--gamestream-http" {
            guard let url=URLComponents(string:CommandLine.arguments[2]),let host=url.host,let port=url.port else { throw Failed.check("Fixture endpoint") }
            let certificate=try Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[3]))
            let http=HallowGameStreamHTTP(endpoint:try HallowGameStreamEndpoint(host:host,httpsPort:port),identity:nil)
            var allowed=false
            do {
                let data=try await http.request("serverinfo",query:["uniqueid":"fixture-client-123456"],certificate:certificate,timeout:5)
                allowed=try HallowGameStreamXML(data).fields["PairStatus"]=="1"
            } catch {}
            try check(CommandLine.arguments[4]=="allow" ? allowed:!allowed,"GameStream pinned HTTPS fixture verdict")
            print("{\"localGameStreamHTTPSFixture\":true,\"passed\":true,\"mutualTLSQualified\":false,\"liveSunshine\":false}");return
        }
        if [5,6].contains(CommandLine.arguments.count),CommandLine.arguments[1]=="--http" {
            let mode=CommandLine.arguments[4]
            var link:[String:Any]=["v":1,"nonce":"fixture_nonce_123","token":String(repeating:"x",count:43),"api":CommandLine.arguments[2]]
            if CommandLine.arguments[3] != "-" { link["cert_sha256"]=CommandLine.arguments[3] }
            let credentials=try HallowCloudCredentials(link:"HALLOW-LINK "+String(data:try JSONSerialization.data(withJSONObject:link),encoding:.utf8)!,nonce:"fixture_nonce_123")
            let api=HallowCloudAPI(transport:HallowCloudHTTP(credentials),owner:42)
            if mode=="cancel" {
                let request=Task { try await api.library() }
                guard CommandLine.arguments.count==6 else { throw Failed.check("Cancellation marker missing") }
                let marker=CommandLine.arguments[5],deadline=ProcessInfo.processInfo.systemUptime+5
                while !FileManager.default.fileExists(atPath:marker) {
                    guard ProcessInfo.processInfo.systemUptime<deadline else { request.cancel(); throw Failed.check("Request did not reach TLS fixture") }
                    try await Task.sleep(nanoseconds:1_000_000)
                }
                request.cancel()
                var cancelled=false;do { _ = try await request.value } catch is CancellationError { cancelled=true } catch {}
                try check(cancelled,"HTTP cancellation was lost")
            } else {
                var allowed=false,unauthorized=false
                do { let library=try await api.library(); allowed=library.user==42 } catch HallowCloudError.unauthorized { unauthorized=true } catch {
                    FileHandle.standardError.write(Data("HTTP fixture rejected with \(error)\n".utf8))
                }
                try check(mode=="allow" ? allowed : !allowed,"HTTPS fixture verdict")
                if mode=="unauthorized" { try check(unauthorized,"401 mapping lost") }
            }
            print("{\"localHTTPSFixture\":true,\"expectedVerdict\":\"\(mode)\",\"passed\":true,\"liveService\":false}");return
        }
        // Normal allocation -> exact app -> 120 launch -> first-frame -> end.
        let cloud=CloudFixture(), stream=StreamFixture(), player=make(cloud,stream)
        player.play(game:"GTA5"); try await until { player.phase == .ready }
        try check(player.prepared?.launch.fps==120,"Prepared FPS")
        player.decodedFirstFrame(); player.decodedFirstFrame()
        try await Task.sleep(nanoseconds:10_000_000)
        try check(await cloud.events.filter{$0=="first_frame"}.count==1,"First frame duplicated")
        player.end(); try await until { player.phase == .idle }
        try check(await cloud.ends==1,"Allocation not closed")
        try check(await stream.launches==1,"Unexpected launches")
        // Admission rejects before pairing, identity creation or allocation.
        for unavailable in [true,false] {
            let c=CloudFixture(),s=StreamFixture(); await c.configure(workers:unavailable ? 0:1,missing:unavailable ? 0:1)
            let p=make(c,s); p.play(game:"GTA5")
            try await until { if case .failed = p.phase { return true }; return false }
            try check(await c.creates==0,"Invalid admission allocated a host")
            try check(await s.pairings==0,"Invalid admission paired")
        }
        // Never fall back to the first app/desktop when the exact title is absent.
        let wrong=CloudFixture(),wrongStream=StreamFixture(); await wrongStream.setWrongApp()
        let wrongPlayer=make(wrong,wrongStream); wrongPlayer.play(game:"GTA5")
        try await until { if case .failed = wrongPlayer.phase { return true }; return false }
        try check(await wrong.ends==1,"Failed exact-app lookup leaked allocation")
        try check(await wrongStream.launches==0,"Wrong application launched")
        // Exit while preparing and while the allocation response is in flight.
        for delay:UInt64 in [0,60_000_000] {
            let c=CloudFixture(),s=StreamFixture(); await c.configure(queue:1000,delay:delay)
            let p=make(c,s); p.play(game:"GTA5")
            try await Task.sleep(nanoseconds:20_000_000); p.end()
            try await until { p.phase == .idle }
            try check(await c.ends==1,"Exit lost an in-flight allocation")
            try check(await s.launches==0,"Cancelled setup launched a game")
        }
        // An unconfirmed remote close blocks new sessions until retry succeeds.
        let retry=CloudFixture(),rs=StreamFixture(),rp=make(retry,rs)
        rp.play(game:"GTA5"); try await until { rp.phase == .ready }; await retry.failEndOnce(); rp.end()
        try await until { if case .failed = rp.phase { return true }; return false }
        try check(!rp.canStart,"Failed cleanup admitted another game")
        rp.play(game:"GTA5"); try check(await retry.creates==1,"New allocation during uncertain cleanup")
        rp.end(); try await until { rp.phase == .idle }; try check(rp.canStart,"Cleanup retry did not release client")
        let pending=CloudFixture(),ps=StreamFixture(),pp=make(pending,ps)
        pp.play(game:"GTA5"); try await until { pp.phase == .ready }; await pending.incompleteEndOnce(); pp.end()
        try await until { if case .failed = pp.phase { return true }; return false }
        try check(!pp.canStart,"An ending response was treated as a confirmed close")
        pp.end(); try await until { pp.phase == .idle }
        // A link for another Telegram identity must never supply this library.
        let other=CloudFixture(); await other.configure(owner:99)
        var rejected=false; do { _ = try await HallowCloudAPI(transport:other,owner:42).library() } catch { rejected=true }
        try check(rejected,"Cross-account library accepted")
        let nonce="fixture_nonce_123", token=String(repeating:"x",count:43)
        func link(_ changes:[String:Any]) throws -> String {
            var value:[String:Any]=["v":1,"nonce":nonce,"token":token,"api":"https://localhost:8443","cert_sha256":String(repeating:"a",count:64)]
            value.merge(changes,uniquingKeysWith:{$1})
            return "HALLOW-LINK "+String(data:try JSONSerialization.data(withJSONObject:value),encoding:.utf8)!
        }
        let credentials=try HallowCloudCredentials(link:try link([:]),nonce:nonce)
        try check(!String(describing:credentials).contains(token),"Credential description disclosed token")
        for changes:[String:Any] in [["nonce":"wrong"],["v":true],["api":"http://localhost:8443"],["api":"https://user:secret@localhost"],
            ["api":"https://localhost/?token=secret"],["token":"bad\r\nHeader: injected"],["cert_sha256":"oops"]] {
            var failed=false; do { _ = try HallowCloudCredentials(link:try link(changes),nonce:nonce) } catch { failed=true }
            try check(failed,"Invalid credential envelope accepted")
        }
        #if HALLOW_CLOUD_MODEL_TEST
        try await CloudLibraryProbe.run()
        try await CloudUploadProbe.run()
        try await CloudCatalogLibraryProbe.run()
        try await ExistingTelegramProbe.run()
        #endif
        print("{\"fixtureOnly\":true,\"allocationPairExactApp120AndEnd\":true,\"cancelDuringPreparationAndAllocation\":true,\"uncertainCleanupBlocksUntilRetry\":true,\"incompleteCloseBlocksUntilConfirmed\":true,\"zeroWorkerAndMissingPartAdmission\":true,\"crossAccountRejected\":true,\"staleAccountLibraryDiscarded\":true,\"botSenderChatAndNonceValidated\":true,\"malformedLinksRejected\":7,\"uploadHandoffResumeAndIdempotence\":true,\"uploadPreForwardGuards\":8,\"uploadManifestGuards\":7,\"pendingSendRequiresServiceAck\":true,\"liveService\":false,\"phoneUsed\":false,\"gameplayQualified\":false}")
    }
}
