import SwiftUI

struct AndroidRawDisplay: View {
    @State private var image:CGImage?
    @State private var frames=0
    @State private var lastDate:Date?
    var body: some View {
        ZStack {
            Color.black
            if let image { Image(decorative:image,scale:1).resizable().scaledToFit() }
            else { Text("Waiting for Android display").foregroundStyle(.white) }
        }.task {
            let docs=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
            let share=docs.appendingPathComponent("AndroidDisplayBridge")
            let path=share.appendingPathComponent("frame.raw")
            while !Task.isCancelled {
                if let attributes=try? FileManager.default.attributesOfItem(atPath:path.path),
                   let size=attributes[.size] as? NSNumber,size.intValue<=AndroidRawFrame.maximumBytes,
                   let date=attributes[.modificationDate] as? Date,date != lastDate,
                   let data=try? Data(contentsOf:path),let decoded=AndroidRawFrame.image(data) {
                    image=decoded;lastDate=date;frames+=1
                    let report:[String:Any]=[
                        "buildID":Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "unknown",
                        "stage":"actualAndroidCaptureDecoded","width":decoded.width,"height":decoded.height,
                        "framesDecoded":frames,"physicalPresentCompletionMeasured":false,"sourceBytes":data.count,
                        "guestShareReady":FileManager.default.fileExists(atPath:share.appendingPathComponent("guest-ready").path),
                        "diagnosticCaptureOnly":true,"gameplayQualified":false,"fpsQualified":false]
                    if let bytes=try? JSONSerialization.data(withJSONObject:report,options:[.sortedKeys]) {
                        try? bytes.write(to:docs.appendingPathComponent("android-display-result.json"),options:.atomic)
                    }
                }
                try? await Task.sleep(nanoseconds:5_000_000_000)
            }
        }
    }
}
