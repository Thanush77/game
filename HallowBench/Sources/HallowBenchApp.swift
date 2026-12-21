// HallowBench: measures, on a real iPhone, what HALLOW's drawing plan costs on the GPU.
// 30 real frames per second, each followed by 3 frames painted from it with the newest camera,
// dynamic render resolution with MetalFX upscaling, and the 20% governor.
import SwiftUI

@main
struct HallowBenchApp: App {
    var body: some Scene {
        WindowGroup { BenchView().ignoresSafeArea().statusBarHidden(true) }
    }
}
