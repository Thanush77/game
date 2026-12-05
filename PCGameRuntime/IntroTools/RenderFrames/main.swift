// Renders frames of HallowIntroScene to PNG so the intro can be reviewed off-device.
// Run from the repo root (Intel Macs: add -target x86_64-apple-macos14):
//   xcrun swiftc -O PCGameRuntime/App/HallowIntroScene.swift PCGameRuntime/IntroTools/RenderFrames/main.swift -o /tmp/render_frames
//   /tmp/render_frames sheet out.png 0.45 0.5 1.5 2.5 3.0 3.2 4.0 6.0   (contact sheet: output, scale, times)
//   /tmp/render_frames frame out.png 6.0 2                              (one frame: output, time, scale)
import AppKit
import SwiftUI

let args = CommandLine.arguments
let assets = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
    .deletingLastPathComponent().appendingPathComponent("Assets.xcassets").path
let markImage = Image(nsImage: NSImage(contentsOfFile: "\(assets)/HallowMark.imageset/HallowMark.png")!)
let silhouetteImage = Image(nsImage: NSImage(contentsOfFile: "\(assets)/HallowSilhouette.imageset/HallowSilhouette.png")!)
let shaders: ShaderLibrary = {
    let source = URL(fileURLWithPath: assets).deletingLastPathComponent().appendingPathComponent("App/HallowGlass.metal").path
    let air = NSTemporaryDirectory() + "HallowGlass.air", lib = NSTemporaryDirectory() + "HallowGlass.metallib"
    for args in [["-sdk", "macosx", "metal", "-c", source, "-o", air], ["-sdk", "macosx", "metallib", air, "-o", lib]] {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/xcrun")
        p.arguments = args
        try! p.run(); p.waitUntilExit()
        guard p.terminationStatus == 0 else { fatalError("shader build failed") }
    }
    return ShaderLibrary(url: URL(fileURLWithPath: lib))
}()
let screen = CGSize(width: 956, height: 440)

struct LibraryStandIn: View {
    var body: some View {
        ZStack {
            Color(red: 0.05, green: 0.06, blue: 0.09)
            Text("LIBRARY").font(.system(size: 30, weight: .bold)).foregroundStyle(.white.opacity(0.35))
        }
    }
}

struct Frame: View {
    let t: Double
    var body: some View {
        ZStack(alignment: .topLeading) {
            LibraryStandIn()
            HallowIntroScene(t: t, mark: markImage, silhouette: silhouetteImage, shaders: shaders)
            Text(String(format: "t=%.2f", t))
                .font(.system(size: 20, design: .monospaced)).foregroundStyle(.yellow).padding(8)
        }
        .frame(width: screen.width, height: screen.height)
        .clipped()
    }
}

@MainActor func save(_ view: some View, scale: CGFloat, to path: String) {
    let renderer = ImageRenderer(content: view)
    renderer.scale = scale
    guard let cg = renderer.cgImage else { fatalError("render failed") }
    let png = NSBitmapImageRep(cgImage: cg).representation(using: .png, properties: [:])!
    try! png.write(to: URL(fileURLWithPath: path))
    print("wrote \(path) \(cg.width)x\(cg.height)")
}

MainActor.assumeIsolated {
    switch args[1] {
    case "sheet":
        // introtool sheet out.png scale t1 t2 ...
        let scale = CGFloat(Double(args[3])!)
        let times = args.dropFirst(4).compactMap(Double.init)
        let rows = stride(from: 0, to: times.count, by: 4).map { Array(times[$0..<min($0 + 4, times.count)]) }
        let sheet = VStack(spacing: 6) {
            ForEach(rows.indices, id: \.self) { r in
                HStack(spacing: 6) {
                    ForEach(rows[r], id: \.self) { Frame(t: $0) }
                }
            }
        }
        .padding(6)
        .background(Color.gray)
        save(sheet, scale: scale, to: args[2])
    case "frame":
        save(Frame(t: Double(args[3])!), scale: Double(args.count > 4 ? args[4] : "2").map { CGFloat($0) }!, to: args[2])
    default:
        fatalError("usage: introtool sheet|frame out.png ...")
    }
}
