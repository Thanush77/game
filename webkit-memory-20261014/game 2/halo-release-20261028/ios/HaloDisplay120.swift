// System video presentation and requested display refresh; no game renderer.
import UIKit
import AVFoundation
import QuartzCore

public enum HaloProfiles {
    public static let p720_120=(1280,720,120,15_000_000)
    public static let p1080_120=(1920,1080,120,25_000_000)
    public static let p1440_120=(2560,1440,120,40_000_000)
    public static let iphone16pro=(2622,1206,120,30_000_000)
    public static let iphone16proMax=(2868,1320,120,35_000_000)
}

public final class HaloDisplay120 {
    private(set) public var link:CADisplayLink?
    private(set) public var displayLinkCallbacks=0
    private(set) public var maxHz:Float=60
    public var onTick:(()->Void)?
    public let layer:AVSampleBufferDisplayLayer
    public init(layer:AVSampleBufferDisplayLayer) {
        self.layer=layer;layer.videoGravity = .resizeAspect
        layer.preventsDisplaySleepDuringVideoPlayback=true
    }
    public func start(on screen:UIScreen) {
        stop();maxHz=Float(screen.maximumFramesPerSecond)
        guard promotionEnabled else { return }
        let value=CADisplayLink(target:self,selector:#selector(tick))
        value.preferredFrameRateRange=CAFrameRateRange(minimum:120,maximum:120,preferred:120)
        value.add(to:.main,forMode:.common);link=value
    }
    public func stop() { link?.invalidate();link=nil }
    @objc private func tick(_ value:CADisplayLink) { displayLinkCallbacks+=1;onTick?() }
    public var promotionEnabled:Bool {
        maxHz>=120 && (Bundle.main.object(forInfoDictionaryKey:"CADisableMinimumFrameDurationOnPhone") as? Bool ?? false)
    }
    public var diagnostics:[String:Any] {
        ["panel_max_hz":maxHz,"promotion_requested":promotionEnabled,
         "display_link_callbacks":displayLinkCallbacks,
         "displayed_gameplay_fps":NSNull(),"gpu_utilization":NSNull(),
         "info_plist_ok":Bundle.main.object(forInfoDictionaryKey:"CADisableMinimumFrameDurationOnPhone") as? Bool ?? false,
         "scope":"Refresh requests/callbacks, not video frames or GPU measurements"]
    }
}
