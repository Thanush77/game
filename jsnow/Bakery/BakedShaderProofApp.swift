// SPDX-License-Identifier: GPL-3.0-or-later
import SwiftUI
import CryptoKit

@main struct BakedShaderProofApp:App {
    @State private var message="Checking Mac-baked Metal libraries…"
    var body:some Scene {
        WindowGroup {
            VStack(spacing:20) {
                Text("HALLOW Test").font(.title)
                Text(message).multilineTextAlignment(.center)
                Text("Shader check · no game or FPS result").font(.caption)
            }.padding().task {run()}
        }
    }
    @MainActor private func run() {
        do {
            let args=ProcessInfo.processInfo.arguments
            guard let at=args.firstIndex(of:"--run-id"),at+1<args.count else {throw ProofFailure.input}
            let runID=args[at+1],fm=FileManager.default
            guard let vertex=Bundle.main.url(forResource:"vertex",withExtension:"metallib"),
                  let pixel=Bundle.main.url(forResource:"pixel",withExtension:"metallib"),
                  let metadata=Bundle.main.url(forResource:"pixel-reflection",withExtension:"json") else {throw ProofFailure.input}
            let documents=fm.urls(for:.documentDirectory,in:.userDomainMask)[0]
            let raw=documents.appendingPathComponent("baked-shader-raw.json")
            let code=jn_baked_shader_pixels(vertex.path,pixel.path,metadata.path,raw.path)
            var report=try JSONSerialization.jsonObject(with:Data(contentsOf:raw)) as! [String:Any]
            report["runID"]=runID;report["exitCode"]=code
            report["buildID"]=Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion")
            report["applicationShaderTranslationUsed"]=false
            report["gameplayQualified"]=false;report["fps120Qualified"]=false
            report["phone10PercentQualified"]=false;report["fiveHourHeatQualified"]=false
            report["bakedLibrarySHA256"] = try ["vertex":vertex,"pixel":pixel].mapValues {url in
                SHA256.hash(data:try Data(contentsOf:url)).map{String(format:"%02x",$0)}.joined()
            }
            let out=try JSONSerialization.data(withJSONObject:report,options:[.sortedKeys,.prettyPrinted])
            try out.write(to:documents.appendingPathComponent("jsnow-baked-shader-proof.json"),options:.atomic)
            message=code==0 ? "Baked shader pixel check passed" : "Shader check needs investigation"
        } catch {message="Shader check error: \(error)"}
    }
}
enum ProofFailure:Error {case input}
