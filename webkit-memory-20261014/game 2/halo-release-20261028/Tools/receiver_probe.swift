import Foundation
import AVFoundation

@main struct ReceiverProbe {
    struct Fixture:Decodable { struct Clip:Decodable { let codec:String,frames:[String] };let clips:[Clip] }
    @MainActor static func main() async throws {
        guard CommandLine.arguments.count==2 else { fatalError("Fixture path required") }
        let fixture=try JSONDecoder().decode(Fixture.self,from:Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[1])))
        var results=[[String:Any]](),passed=true
        for clip in fixture.clips {
            let layer=AVSampleBufferDisplayLayer();layer.frame=CGRect(x:0,y:0,width:320,height:192)
            let decoder=HaloVideoDecoder(codec:clip.codec=="hevc" ? .hevc:.h264,layer:layer)
            var refreshes=0;decoder.onNeedsRefresh={refreshes+=1}
            for (index,encoded) in clip.frames.enumerated() {
                guard let data=Data(base64Encoded:encoded) else { fatalError("Invalid fixture") }
                decoder.submit(data)
                let deadline=ProcessInfo.processInfo.systemUptime+3
                while decoder.framesDecoded<index+1 && decoder.decodeErrors==0 && ProcessInfo.processInfo.systemUptime<deadline {
                    decoder.drain();try await Task.sleep(nanoseconds:1_000_000)
                }
                if decoder.framesDecoded<index+1 || decoder.decodeErrors>0 { break }
            }
            let ok=decoder.framesDecoded==clip.frames.count && decoder.hardwareDecoderVerified && decoder.decodeErrors==0
            passed=passed && ok
            results.append(["codec":clip.codec,"passed":ok,"framesDecoded":decoder.framesDecoded,
                "hardwareDecoderVerified":decoder.hardwareDecoderVerified,"sampleBuffersSubmitted":decoder.sampleBuffersSubmitted,
                "decodeErrors":decoder.decodeErrors,"lastError":decoder.lastError,"refreshRequests":refreshes])
            decoder.stop()
        }
        let result:[String:Any]=["status":passed ? "PASS":"UNQUALIFIED","scope":"Actual Mac hardware decoder on synthetic clips; not iPhone or game/display/FPS qualification",
            "results":results,"phoneUsed":false,"gameplayQualified":false]
        print(String(data:try JSONSerialization.data(withJSONObject:result,options:.sortedKeys),encoding:.utf8)!)
        if !passed { exit(2) }
    }
}
