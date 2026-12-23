// SPDX-License-Identifier: GPL-3.0-or-later
import UIKit

// The existing isolated HALLOW Test identity. Main HALLOW/TDLib is untouched.
@main final class Phase0AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    func application(_ application: UIApplication,didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey:Any]? = nil) -> Bool {
        let window = UIWindow(frame: UIScreen.main.bounds)
        window.rootViewController = Phase0PlayerController(); self.window = window
        window.makeKeyAndVisible(); return true
    }
}
