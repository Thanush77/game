import SwiftUI

struct AndroidLiveDisplay: UIViewRepresentable {
    func makeUIView(context: Context) -> HALLOWAndroidDisplayView {
        let view=HALLOWAndroidDisplayView(frame:.zero)
        let socket=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent("as.spice")
        let documents=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
        view.start(withSocket:socket,report:documents.appendingPathComponent("android-display-result.json"))
        return view
    }
    func updateUIView(_ view: HALLOWAndroidDisplayView, context: Context) {}
    static func dismantleUIView(_ view: HALLOWAndroidDisplayView, coordinator: ()) { view.stop() }
}
