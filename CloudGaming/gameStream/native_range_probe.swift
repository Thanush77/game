import Foundation
import Darwin

@MainActor final class NativeRangeFixture {
    var owner:Int64=42,downloadCalls=0,requests=0,firstRequested=false
    var badCaption=false,badSecondOnly=false,badOwner=false,badSize=false,badPrefix=false,missing=false,outside=false,switched=false
    var delay:UInt64=0
    let root:URL,other:URL
    init(_ base:URL) throws {
        root=base.appendingPathComponent("tdlib");other=base.appendingPathComponent("outside")
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
        try FileManager.default.createDirectory(at:other,withIntermediateDirectories:true)
        for index in 0..<2 {
            let data=Data((index*10..<index*10+10).map(UInt8.init))
            try data.write(to:root.appendingPathComponent(String(77+index)))
            try data.write(to:other.appendingPathComponent(String(77+index)))
        }
    }
    func request(_ value:[String:Any]) async throws -> [String:Any] {
        requests+=1
        switch value["@type"] as? String {
        case "getMe":return ["id":owner]
        case "getMessages":
            let message=(value["message_ids"] as! [Int64])[0],index=Int(message/1_048_576)-1
            if missing {return ["messages":[]]}
            return ["messages":[["id":message,"chat_id":badOwner ? 99:42,"is_outgoing":true,
                "sender_id":["@type":"messageSenderUser","user_id":42],
                "content":["@type":"messageDocument","caption":["text":(badCaption || (badSecondOnly && index==1)) ? "wrong":"PC Games Owned game.bin part \(index+1) bytes \(index*10)-\(index*10+10)"],
                           "document":["file_name":"part.bin","document":["id":77+index,"size":badSize ? 11:10]]]]]]
        case "downloadFile":
            downloadCalls+=1;firstRequested=true
            if delay>0 {try await Task.sleep(nanoseconds:delay)}
            if switched {owner=99}
            let id=value["file_id"] as! Int64
            return ["id":id,"size":10,"local":["path":(outside ? other:root).appendingPathComponent(String(id)).path]]
        case "getFileDownloadedPrefixSize":
            let offset=value["offset"] as! Int64
            return ["@type":"fileDownloadedPrefixSize","size":badPrefix ? 0:10-offset]
        default:throw HallowSavedCatalogError.invalid
        }
    }
}

@main struct NativeRangeProbe {
    @MainActor static func main() async throws {
        let base=FileManager.default.temporaryDirectory.appendingPathComponent("jsnow-native-range-"+UUID().uuidString)
        try FileManager.default.createDirectory(at:base,withIntermediateDirectories:true)
        defer {try? FileManager.default.removeItem(at:base)}
        let fixture=try NativeRangeFixture(base)
        let upload=HallowSavedUpload(version:1,game:"Owned",chat:42,files:[
            .init(index:7,path:"game.bin",size:20,parts:[.init(offset:0,size:10,message:1_048_576),.init(offset:10,size:10,message:2_097_152)])])
        let commit=try HallowCatalogCommit(inventory:JSONEncoder().encode(upload),owner:42)
        var current=true
        let client=HallowSavedCatalogClient(td:{try await fixture.request($0)},requireCurrent:{
            if !current {throw HallowSavedCatalogError.wrongAccount}
        },filesRoot:fixture.root)
        var checks=[String]()
        func check(_ value:Bool,_ message:String) throws {
            guard value else {throw NSError(domain:message,code:1)};checks.append(message)
        }
        let range=try await client.runtimeRange(commit,file:7,offset:7,length:9)
        try check(range==Data((7..<16).map(UInt8.init)) && fixture.downloadCalls==2,"cross-part exact bytes and offsets")
        let eof=try await client.runtimeRange(commit,file:7,offset:20,length:0)
        try check(eof.isEmpty,"zero length EOF read")
        let invalid:[(UInt32,Int64,Int)]=[(8,0,1),(7,-1,1),(7,20,1),(7,21,0),(7,0,-1),(7,0,8*1024*1024+1)]
        for (file,offset,length) in invalid {
            let before=fixture.requests
            do {_=try await client.runtimeRange(commit,file:file,offset:offset,length:length);throw NSError(domain:"invalid accepted",code:1)}
            catch HallowSavedCatalogError.invalid {}
            try check(before==fixture.requests,"invalid range rejected before Telegram request")
        }
        for mode in ["caption","messageOwner","size","prefix","missing","outside","switch"] {
            fixture.badCaption=mode=="caption";fixture.badOwner=mode=="messageOwner";fixture.badSize=mode=="size"
            fixture.badPrefix=mode=="prefix";fixture.missing=mode=="missing";fixture.outside=mode=="outside";fixture.switched=mode=="switch"
            do {_=try await client.runtimeRange(commit,file:7,offset:2,length:4);throw NSError(domain:"bad reference accepted",code:1)}
            catch is HallowSavedCatalogError {checks.append("reject "+mode)}
            fixture.owner=42
        }
        fixture.badCaption=false;fixture.badOwner=false;fixture.badSize=false;fixture.badPrefix=false
        fixture.missing=false;fixture.outside=false;fixture.switched=false
        fixture.badSecondOnly=true
        do {_=try await client.runtimeRange(commit,file:7,offset:7,length:9);throw NSError(domain:"partial second-part failure accepted",code:1)}
        catch HallowSavedCatalogError.incomplete {checks.append("second-part failure returns no partial result")}
        fixture.badSecondOnly=false
        current=false
        do {_=try await client.runtimeRange(commit,file:7,offset:0,length:4);throw NSError(domain:"stale account accepted",code:1)}
        catch HallowSavedCatalogError.wrongAccount {checks.append("stale account rejected")}
        current=true;fixture.delay=100_000_000;fixture.firstRequested=false
        let first=Task {try await client.runtimeRange(commit,file:7,offset:0,length:4)}
        while !fixture.firstRequested {await Task.yield()}
        do {_=try await client.runtimeRange(commit,file:7,offset:1,length:4);throw NSError(domain:"overlap accepted",code:1)}
        catch HallowSavedCatalogError.conflict {checks.append("overlapping native reads rejected")}
        _=try await first.value
        fixture.firstRequested=false
        let cancelled=Task {try await client.runtimeRange(commit,file:7,offset:1,length:4)}
        while !fixture.firstRequested {await Task.yield()};cancelled.cancel()
        do {_=try await cancelled.value;throw NSError(domain:"cancelled read accepted",code:1)}
        catch is CancellationError {checks.append("cancelled read rejects partial output")}
        fixture.delay=0
        let recovered=try await client.runtimeRange(commit,file:7,offset:2,length:3)
        try check(recovered==Data([2,3,4]),"lease released after errors and cancellation")
        let result:[String:Any]=["checks":checks,"liveTelegram":false,"phoneUsed":false,"gameExecuted":false,
            "wholePartHashVerified":false,"fullGameAssembled":false]
        print(String(data:try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys]),encoding:.utf8)!)
    }
}
