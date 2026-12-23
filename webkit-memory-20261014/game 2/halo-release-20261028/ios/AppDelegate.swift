//  AppDelegate.swift — minimal entry point for HaloClient.
//  Set HOST_IP to the LAN address printed by host_run.py on the gaming PC.

import UIKit

let HALO_HOST_IP = Bundle.main.object(forInfoDictionaryKey:"HaloHost") as? String ?? ""
let HALO_PORT: UInt16 = 9001

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?

    func application(_ application: UIApplication,
                     didFinishLaunchingWithOptions launchOptions:
                        [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        // Keep the screen awake and allow 120 Hz.
        application.isIdleTimerDisabled = false

        let w = UIWindow(frame: UIScreen.main.bounds)
        w.rootViewController = HaloViewController(host: HALO_HOST_IP,
                                                  port: HALO_PORT,
                                                  codec: .hevc)   // .h264 if host uses x264/NVENC-H264
        w.makeKeyAndVisible()
        window = w
        return true
    }
}
