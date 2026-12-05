// Feasibility probes, run only with the launch arguments --webassembly-probe
// (WebKit WebAssembly speed against native code, synchronous call cost) and
// --webassembly-probe2 (WebGPU, WebAssembly memory ceiling, threads with
// shared memory, bulk data from the app). Results: Documents/jitprobe.json and
// Documents/jitprobe2.json. Normal launches never create them.
import UIKit
import WebKit

@MainActor
final class WebAssemblyProbe: NSObject, WKScriptMessageHandler, WKURLSchemeHandler {
    static let shared = WebAssemblyProbe()
    private var web: WKWebView?
    private var second = false
    private var merged: [String: Any] = [:]

    func run(second: Bool = false) {
        guard web == nil else { return }
        self.second = second
        let configuration = WKWebViewConfiguration()
        configuration.setURLSchemeHandler(self, forURLScheme: "probe")
        configuration.userContentController.add(self, name: "result")
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 1, height: 1), configuration: configuration)
        let window = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow }.first
        window?.addSubview(view)
        view.load(URLRequest(url: URL(string: "probe://app/" + (second ? "probe2.html" : "probe.html"))!))
        web = view
    }

    // Serves the pages (cross-origin isolated, so SharedArrayBuffer is
    // available), 1 MiB blobs, and answers probe://app/ping.
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url else { return }
        let body: Data, type: String
        if url.path.hasSuffix(".html") {
            body = Data((url.path.hasSuffix("probe2.html") ? Self.page2 : Self.page1).utf8); type = "text/html"
        } else if url.path.hasSuffix("blob") {
            body = Data(repeating: 0x5a, count: 1 << 20); type = "application/octet-stream"
        } else {
            body = Data("pong".utf8); type = "text/plain"
        }
        let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: [
            "Content-Type": type, "Content-Length": String(body.count),
            "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp"])!
        task.didReceive(response)
        task.didReceive(body)
        task.didFinish()
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}

    @inline(never) private static func nativeXorshift(_ count: Int) -> UInt64 {
        var x: UInt64 = 0x1122334455667788
        for _ in 0..<count { x ^= x << 13; x ^= x >> 7; x ^= x << 17 }
        return x
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        let part = (try? JSONSerialization.jsonObject(with: Data("\(message.body)".utf8))) as? [String: Any] ?? [:]
        merged.merge(part) { _, new in new }
        if !second {
            let start = DispatchTime.now().uptimeNanoseconds
            let check = Self.nativeXorshift(100_000_000)
            merged["nativeXorshiftMs"] = Double(DispatchTime.now().uptimeNanoseconds - start) / 1e6
            merged["nativeCheck"] = String(check, radix: 16)
        }
        let data = (try? JSONSerialization.data(withJSONObject: merged, options: [.sortedKeys])) ?? Data()
        let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        try? data.write(to: documents.appendingPathComponent(second ? "jitprobe2.json" : "jitprobe.json"))
        if !second || merged["stage"] as? String == "done" { web?.removeFromSuperview(); web = nil }
    }

    private static let page1 = #"""
<!doctype html><meta charset=utf-8><title>probe</title><body><script>
const bytes=Uint8Array.from(atob("AGFzbQEAAAABEwNgAX8BfmACf38BfmADf39/AX4DBAMAAQIFBAEAgAQHKQQIeG9yc2hpZnQAAAp0cmFuc2xhdGVkAAEHbWVtd29yawACA21lbQIACpkCAz8BAX5CiO+Zq8XojJERIQEDQCABIAFCDYaFIQEgASABQgeIhSEBIAEgAUIRhoUhASAAQQFrIgBBAEcNAAsgAQuXAQEDfiABQojvmavF6IyRETcDACABIACtNwMIA0AgASkDACECIAEpAwghAyACIQQgBEINhiEEIAIgBIUhAiACIQQgBEIHiCEEIAIgBIUhAiACIQQgBEIRhiEEIAIgBIUhAiADQgF9Qv////8PgyEDIAEgAjcDACABIAM3AwggASAENwMQIAEgAzcDGCADUEUNAAsgASkDAAs+AgJ/AX4DQCACIANBA3RqQfj//wdxIAFqIQQgBCkDACADrHwhBSAEIAU3AwAgA0EBaiEDIAMgAEgNAAsgBQs="),c=>c.charCodeAt(0));
function now(){return performance.now();}
(async()=>{
  const r={};
  try{
    const {instance}=await WebAssembly.instantiate(bytes);const e=instance.exports;
    e.xorshift(1000000);e.translated(100000,64);e.memwork(100000,4096,4096); // warm up the optimizing tiers
    let t=now();const x=e.xorshift(100000000);r.wasmXorshiftMs=now()-t;r.wasmCheck=x.toString(16);
    t=now();e.translated(50000000,64);r.translatedMs=now()-t;r.translatedGuestInstructions=50000000*11;
    t=now();e.memwork(50000000,4096,4096);r.memworkMs=now()-t;r.memworkGuestInstructions=50000000*3;
  }catch(err){r.wasmError=String(err);}
  try{
    let t=now();for(let i=0;i<500;i++){const q=new XMLHttpRequest();q.open("GET","probe://app/ping?"+i,false);q.send();}
    r.syncCallMicroseconds=(now()-t)*1000/500;
  }catch(err){r.callError=String(err);}
  r.userAgent=navigator.userAgent;
  window.webkit.messageHandlers.result.postMessage(JSON.stringify(r));
})();
</script>
"""#
    private static let page2 = #"""
<!doctype html><meta charset=utf-8><title>probe2</title><body><script>
const post=o=>window.webkit.messageHandlers.result.postMessage(JSON.stringify(o));
(async()=>{
  const r={stage:"start",userAgent:navigator.userAgent};post(r);
  // WebGPU
  try{
    r.webgpu=!!navigator.gpu;
    if(navigator.gpu){
      const a=await navigator.gpu.requestAdapter();
      r.webgpuAdapter=!!a;
      if(a){r.webgpuLimits={maxBufferSize:a.limits.maxBufferSize,maxStorageBufferBindingSize:a.limits.maxStorageBufferBindingSize,
        maxTextureDimension2D:a.limits.maxTextureDimension2D,maxComputeWorkgroupSizeX:a.limits.maxComputeWorkgroupSizeX};
        r.webgpuFeatures=[...a.features];
        const d=await a.requestDevice();r.webgpuDevice=!!d;}
    }
  }catch(e){r.webgpuError=String(e);}
  // memory64: a module declaring a 64-bit memory (limits flag 0x04)
  try{r.memory64=WebAssembly.validate(new Uint8Array([0,97,115,109,1,0,0,0,5,3,1,4,1]));}catch(e){r.memory64Error=String(e);}
  // threads
  r.crossOriginIsolated=self.crossOriginIsolated;r.sharedArrayBuffer=typeof SharedArrayBuffer;
  try{
    const sab=new SharedArrayBuffer(1024);const view=new Int32Array(sab);
    const src='onmessage=e=>{const v=new Int32Array(e.data);for(let i=0;i<1000000;i++)Atomics.add(v,0,1);postMessage(1)}';
    const w=[0,1,2,3].map(()=>new Worker(URL.createObjectURL(new Blob([src],{type:"text/javascript"}))));
    const t=performance.now();
    await Promise.all(w.map(x=>new Promise(ok=>{x.onmessage=ok;x.postMessage(sab);})));
    r.workerAtomicsMs=performance.now()-t;r.workerAtomicsTotal=Atomics.load(view,0);r.navigatorCores=navigator.hardwareConcurrency;
  }catch(e){r.threadsError=String(e);}
  r.stage="threads";post(r);
  // bulk data from the app: 64 x 1 MiB synchronous reads
  try{
    let t=performance.now(),bytes=0;
    for(let i=0;i<64;i++){const q=new XMLHttpRequest();q.open("GET","probe://app/blob?"+i,false);
      q.overrideMimeType("text/plain; charset=x-user-defined");q.send();bytes+=q.responseText.length;}
    r.bulkMBps=bytes/1048576/((performance.now()-t)/1000);r.bulkBytes=bytes;
  }catch(e){r.bulkError=String(e);}
  r.stage="bulk";post(r);
  // wasm memory ceiling: grow in 256 MiB steps and touch every page
  try{
    const m=new WebAssembly.Memory({initial:4096,maximum:65536});
    for(let mb=256;mb<=4096;mb+=256){
      if(mb>256)m.grow(4096);
      const u=new Uint8Array(m.buffer);for(let o=(mb-256)*1048576;o<mb*1048576;o+=16384)u[o]=1;
      r.wasmMemoryMB=mb;post(r);
    }
  }catch(e){r.memoryError=String(e);}
  r.stage="done";post(r);
})();
</script>
"""#
}
