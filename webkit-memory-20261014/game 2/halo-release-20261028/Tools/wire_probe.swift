import Foundation
import CryptoKit

@main struct WireProbe {
    struct Corpus:Decodable { let cases:[Case] }
    struct Case:Decodable { let name:String, packets:[String], expected:[Frame], stats:[String:Int] }
    struct Frame:Codable,Equatable { let frameID:UInt32,sha256:String,captureNs:UInt64,isKey:Bool }
    enum Failure:Error { case invalidInput, mismatch(String) }
    static func digest(_ data:Data)->String { SHA256.hash(data:data).map { String(format:"%02x",$0) }.joined() }
    static func main() throws {
        guard CommandLine.arguments.count==2 else { throw Failure.invalidInput }
        let bytes=try Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[1]));guard bytes.count<32*1024*1024 else { throw Failure.invalidInput }
        let corpus=try JSONDecoder().decode(Corpus.self,from:bytes)
        var packets=0,frames=0,results=[[String:Any]]()
        for test in corpus.cases {
            let r=HaloReassembler();var got=[Frame]()
            for encoded in test.packets {
                guard let packet=Data(base64Encoded:encoded) else { throw Failure.invalidInput }
                if let frame=r.add(packet) { got.append(Frame(frameID:frame.frameID,sha256:digest(frame.data),captureNs:frame.captureNs,isKey:frame.isKey)) }
                packets+=1
                guard r.stats["buffered_frames"]!<=Halo.maxPendingFrames else { throw Failure.mismatch(test.name) }
            }
            guard got==test.expected,r.stats==test.stats else { throw Failure.mismatch(test.name) }
            frames+=got.count;results.append(["case":test.name,"passed":true,"stats":r.stats])
        }
        let result:[String:Any]=["status":"PASS","cases":results,"packets":packets,"completedFrames":frames,
            "scope":"actual Swift assembler on Python packet corpus; fixture only","gameplayQualified":false,"phoneUsed":false]
        print(String(data:try JSONSerialization.data(withJSONObject:result,options:.sortedKeys),encoding:.utf8)!)
    }
}
