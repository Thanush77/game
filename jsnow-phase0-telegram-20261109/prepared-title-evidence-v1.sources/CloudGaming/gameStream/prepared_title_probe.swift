// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit

private enum ProbeError: Error { case check(String) }
@MainActor private final class PreparedTelegram {
    var owner: Int64 = 42, generation = 1, requests = [String:Int]()
    var wrongSender = false, escape = false, incomplete = false, changedSize = false
    var alias: URL?, overridePath: URL?
    var messages = [Int64:[String:Any]](), paths = [Int64:URL]()
    let cache: URL
    init(_ cache: URL) { self.cache = cache }
    func send(_ request: [String:Any]) async throws -> [String:Any] {
        let method = request["@type"] as? String ?? ""; requests[method,default: 0] += 1
        switch method {
        case "getMe": return ["id":owner]
        case "getMessages":
            let ids = request["message_ids"] as! [Int64]
            return ["messages":try ids.map { id -> [String:Any] in
                guard var value = messages[id] else { throw ProbeError.check("missing message") }
                if wrongSender { value["sender_id"] = ["@type":"messageSenderUser","user_id":99] }
                return value
            }]
        case "downloadFile":
            let id = (request["file_id"] as! NSNumber).int64Value
            let url = paths[id]!
            let size = try url.resourceValues(forKeys: [.fileSizeKey]).fileSize!
            let path = overridePath ?? alias?.appendingPathComponent(url.lastPathComponent) ?? url
            return ["id":id,"size":size+(changedSize ? 1:0),"local":["is_downloading_completed": !incomplete,
                "path": escape ? cache.deletingLastPathComponent().appendingPathComponent("outside.bin").path:path.path]]
        case "getFileDownloadedPrefixSize":
            let id = (request["file_id"] as! NSNumber).int64Value
            let offset = (request["offset"] as! NSNumber).int64Value
            return ["@type":"fileDownloadedPrefixSize","size":Int64(try paths[id]!.resourceValues(forKeys: [.fileSizeKey]).fileSize!)-offset]
        default: throw ProbeError.check("unexpected method "+method)
        }
    }
}

@main private enum PreparedTitleProbe {
    @MainActor static func main() async throws {
        let package = URL(fileURLWithPath: CommandLine.arguments[1]).resolvingSymlinksInPath()
        let output = URL(fileURLWithPath: CommandLine.arguments[2]).resolvingSymlinksInPath()
        let fm = FileManager.default, cache = output.appendingPathComponent("tdlib-fixture")
        try fm.createDirectory(at: cache,withIntermediateDirectories: true)
        let td = PreparedTelegram(cache)
        var checks = [String]()
        func check(_ label: String,_ value: Bool) throws {
            guard value else { throw ProbeError.check(label) }; checks.append(label)
        }
        func rejects(_ label: String,_ action: () async throws -> Void) async throws {
            var rejected = false
            do { try await action() } catch { rejected = true }
            try check(label,rejected)
        }
        let manifest = try Data(contentsOf: package.appendingPathComponent(HallowPreparedTitle.filename))
        let title = try HallowPreparedTitle.read(manifest)
        try check("original fixed content and linked-runtime identity",title.title == HallowPreparedTitle.titleID)
        var files = [HallowGameIntegrity.File](), inventoryFiles = [HallowSavedUpload.File]()
        var next: Int64 = 10, partCount = 0
        func addMessage(_ bytes: Data,_ caption: String,_ name: String) throws -> Int64 {
            let message = next*1_048_576, file = next+500; next += 1
            let url = cache.appendingPathComponent("part-\(file)")
            try bytes.write(to: url)
            td.paths[file] = url
            td.messages[message] = ["id":message,"chat_id":42,"is_outgoing":true,
                "sender_id":["@type":"messageSenderUser","user_id":42],
                "content":["@type":"messageDocument","caption":["text":caption],
                    "document":["file_name":name,"document":["id":file,"size":bytes.count]]]]
            return message
        }
        let upload = String(repeating: "a",count: 32), game = "LibreQuake-"+String(repeating: "b",count: 32)
        for (index,path) in ([HallowPreparedTitle.filename]+title.files.map(\.path)).enumerated() {
            let url = package.appendingPathComponent(path), handle = try FileHandle(forReadingFrom: url)
            var parts = [HallowGameIntegrity.Part](), stored = [HallowSavedUpload.Part](), position: Int64 = 0, hash = SHA256()
            while let data = try handle.read(upToCount: 8*1_048_576+17), !data.isEmpty {
                let digest = HallowGameIntegrity.hash(data), size = Int64(data.count)
                let caption = "PC Games \(game) \(path) part \(parts.count+1) bytes \(position)-\(position+size)"
                let message = try addMessage(data,caption,(path as NSString).lastPathComponent)
                parts.append(.init(offset: position,size: size,sha256: digest))
                stored.append(.init(offset: position,size: size,message: message)); hash.update(data: data); position += size; partCount += 1
            }
            try handle.close()
            files.append(.init(index: UInt32(index),path: path,size: position,sha256: hash.finalize().map{String(format:"%02x",$0)}.joined(),parts: parts))
            inventoryFiles.append(.init(index: UInt32(index),path: path,size: position,parts: stored))
        }
        let plan = HallowGameIntegrity(version: 1,owner: 42,upload: upload,game: game,files: files)
        let planData = try plan.encoded(), planHash = HallowGameIntegrity.hash(planData)
        let headerMessage = try addMessage(planData,"HALLOW-INTEGRITY v1 \(upload) \(planHash)",HallowGameIntegrity.filename)
        let inventory = HallowSavedUpload(version: 1,game: game,chat: 42,files: inventoryFiles)
        let commit = try HallowCatalogCommit(inventory: JSONEncoder().encode(inventory),owner: 42,uploadID: upload,
            integrity: .init(message: headerMessage,bytes: planData.count,sha256: planHash))
        let client = HallowSavedCatalogClient(td: {try await td.send($0)},requireCurrent: {
            guard td.generation == 1 else { throw HallowSavedCatalogError.wrongAccount }
        },filesRoot: cache)
        let selection = try await HallowPreparedSelection.load(commit,client: client)
        try check("exact cloud index and manifest accepted",selection.title == title)
        let work = output.appendingPathComponent("working-files")
        try fm.createDirectory(at: work,withIntermediateDirectories: false)
        let before = td.requests["downloadFile",default: 0]
        let ready = try await HallowPreparedTitleFiles.load(selection,client: client,under: work,current: {
            guard td.generation == 1 else {throw HallowSavedCatalogError.wrongAccount}
        })
        try HallowPreparedTitleFiles.validate(ready)
        try check("one TDLib download per actual content part",td.requests["downloadFile",default: 0]-before == partCount-1)
        let oldDownloads = td.requests["downloadFile",default: 0]
        let reused = try await HallowPreparedTitleFiles.load(selection,client: client,under: work,current: {})
        try check("reuse rehashes original files without a new transfer",reused.directory == ready.directory && td.requests["downloadFile",default: 0] == oldDownloads)
        let startCalls = td.requests["getMessages",default: 0]
        try await rejects("oversized input rejected before a Telegram request") {
            try await client.streamRuntimeFile(commit,file: 1,maximumBytes: 1) {_ in}
        }
        try check("oversized input performed no message lookup",td.requests["getMessages",default: 0] == startCalls)
        td.wrongSender = true
        try await rejects("another sender cannot provide a native working file") {try await client.streamRuntimeFile(commit,file: 1,maximumBytes: 128*1_048_576) {_ in}}
        td.wrongSender = false; td.escape = true
        try await rejects("TDLib path outside its cache is rejected") {try await client.streamRuntimeFile(commit,file: 1,maximumBytes: 128*1_048_576) {_ in}}
        td.escape = false; td.incomplete = true
        try await rejects("incomplete TDLib download cannot launch") {try await client.streamRuntimeFile(commit,file: 1,maximumBytes: 128*1_048_576) {_ in}}
        td.incomplete = false; td.changedSize = true
        try await rejects("wrong document size cannot launch") {try await client.streamRuntimeFile(commit,file: 1,maximumBytes: 128*1_048_576) {_ in}}
        td.changedSize = false
        let alias = output.appendingPathComponent("tdlib-system-alias")
        try fm.createSymbolicLink(at: alias,withDestinationURL: cache);td.alias = alias
        var aliasBytes = 0
        try await client.streamRuntimeFile(commit,file: 3,maximumBytes: 128*1_048_576) {aliasBytes += $0.count}
        try check("normalized parent aliases retain valid TDLib data",aliasBytes == title.files[2].size)
        td.alias = nil
        let partFile = td.paths.values.first(where: {$0.lastPathComponent == "part-513"})!
        let link = cache.appendingPathComponent("linked-document")
        try fm.createSymbolicLink(at: link,withDestinationURL: partFile);td.overridePath = link
        try await rejects("a symlink document cannot supply bytes") {try await client.streamRuntimeFile(commit,file: 1,maximumBytes: 128*1_048_576) {_ in}}
        td.overridePath = nil
        func fresh(_ name: String) throws -> URL {
            let dir = output.appendingPathComponent(name); try fm.createDirectory(at: dir,withIntermediateDirectories: false); return dir
        }
        let truncated = try fresh("short-transfer")
        try await rejects("short transfer does not become a runtime directory") {
            _ = try await HallowPreparedTitleFiles.materialize(selection,under: truncated,current: {}) {_,consume in try consume(Data([1,2,3]))}
        }
        try check("incomplete staging is removed",try fm.contentsOfDirectory(atPath: truncated.path).isEmpty)
        let corrupt = try fresh("corrupt-transfer")
        try await rejects("corrupted bytes rejected by immutable part hash") {
            _ = try await HallowPreparedTitleFiles.materialize(selection,under: corrupt,current: {}) {index,consume in
                try await client.streamRuntimeFile(commit,file: index,maximumBytes: 128*1_048_576) {data in
                    var bytes = data; bytes[0] ^= 0xff; try consume(bytes)
                }
            }
        }
        try check("corrupt staging is removed",try fm.contentsOfDirectory(atPath: corrupt.path).isEmpty)
        let cancelled = try fresh("account-changed")
        try await rejects("account epoch change aborts unpublished working set") {
            _ = try await HallowPreparedTitleFiles.materialize(selection,under: cancelled,current: {
                guard td.generation == 1 else {throw HallowSavedCatalogError.wrongAccount}
            }) {index,consume in
                try await client.streamRuntimeFile(commit,file: index,maximumBytes: 128*1_048_576) {data in
                    try consume(data);td.generation = 2
                }
            }
        }
        try check("account-change staging is removed",try fm.contentsOfDirectory(atPath: cancelled.path).isEmpty)
        td.generation = 1
        var object = try JSONSerialization.jsonObject(with: manifest) as! [String:Any]
        for (key,value) in [("runtime","a-different-engine"),("target","downloaded-dylib"),("programSHA256",String(repeating:"0",count:64)),("title","GTAV")] {
            var changed = object;changed[key] = value
            let bytes = try JSONSerialization.data(withJSONObject: changed,options: [.sortedKeys])
            try await rejects("reject unsupported manifest "+key) {_ = try HallowPreparedTitle.read(bytes)}
        }
        object["extraCode"] = "game.arm64"
        try await rejects("unknown manifest fields cannot add code") {_ = try HallowPreparedTitle.read(JSONSerialization.data(withJSONObject: object,options: [.sortedKeys]))}
        try await rejects("missing cloud checksum index never enables native launch") {
            let legacy = try HallowCatalogCommit(inventory: JSONEncoder().encode(inventory),owner:42)
            _ = try HallowPreparedSelection(commit: legacy,plan: plan,manifest: manifest)
        }
        let license = ready.directory.appendingPathComponent("LICENSES.txt")
        let original = try Data(contentsOf: license); try Data("changed".utf8).write(to: license)
        try await rejects("changed cached file cannot be reused") {try HallowPreparedTitleFiles.validate(ready)}
        try original.write(to: license)
        try fm.removeItem(at: license); try fm.createSymbolicLink(at: license,withDestinationURL: package.appendingPathComponent("LICENSES.txt"))
        try await rejects("symlink cached file cannot be reused") {try HallowPreparedTitleFiles.validate(ready)}
        try fm.removeItem(at: license); try original.write(to: license)
        try check("actual save profile includes native progress",title.saveProfile.includes("id1/jsnow_phone_slot.sav"))
        try check("actual save profile excludes game PAKs",!title.saveProfile.includes("id1/pak0.pak"))
        let report: [String:Any] = ["status":"LOCAL_PREPARED_TITLE_INTAKE_VERIFIED_NOT_LIVE_TELEGRAM",
            "tests":checks,"testCount":checks.count,"workingDirectory":ready.directory.path,"pak":ready.pak.path,
            "packageSHA256":selection.packageSHA256,"tdlibFixtureRequests":td.requests,
            "originalAssetBytes":HallowPreparedTitle.content.reduce(Int64(0)){$0+$1.size},
            "liveTelegram":false,"phoneUsed":false,"runtimeCodeDownloaded":false,"phase0Complete":false]
        try JSONSerialization.data(withJSONObject: report,options: [.prettyPrinted,.sortedKeys]).write(to: output.appendingPathComponent("controls.json"))
        print("Prepared title checks: \(checks.count)")
    }
}
