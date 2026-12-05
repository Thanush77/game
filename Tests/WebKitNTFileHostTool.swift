// Read-only sandbox file provider for authored Wine integration diagnostics.
// Requests use the same copied guest ranges as the public WebKit adapter.
import Foundation

@main struct NTFileHostTool {
    static func main() throws {
        guard CommandLine.arguments.count == 2 else { throw NSError(domain:"File root required",code:1) }
        let host=try WebKitNTFileHost(directory:URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true))
        while let line=readLine() {
            guard line.utf8.count<=1_048_576,let data=line.data(using:.utf8),
                let request=try JSONSerialization.jsonObject(with:data) as? [String:Any],
                request["version"] as? Int == 1,let words=(request["state"] as? [String:Any])?["registers"] as? [String],
                words.count==16,words.allSatisfy({ $0.count==16 && $0.allSatisfy({ "0123456789abcdef".contains($0) }) })
                else { throw NSError(domain:"Malformed copied file request",code:2) }
            let response=try host.handle(request,registers:words.map { UInt64($0,radix:16)! }),
                encoded=try JSONSerialization.data(withJSONObject:response,options:[.sortedKeys])
            print(String(decoding:encoded,as:UTF8.self));fflush(stdout)
        }
        let stats:[String:Any]=["requests":host.requests,"opens":host.opens,"reads":host.reads,
            "closes":host.closes,"bytes":host.bytesRead,"informationQueries":host.informationQueries,
            "maximumOpenFiles":host.maximumOpenFiles,"peakHandles":host.peakHandles,"handleLimitFailures":host.handleLimitFailures,
            "positionChanges":host.positionChanges,"directoryQueries":host.directoryQueries,"liveHandlesBeforeCleanup":host.liveHandles]
        FileHandle.standardError.write(try JSONSerialization.data(withJSONObject:stats,options:[.sortedKeys]))
    }
}
