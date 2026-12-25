// Only in the simulator build (check/sim/build.py): the game's clock goes on by a 120th of a second for every frame drawn, however long the cloud Mac takes for it. So its films hold
// just the frames the iPhone would show at 120 a second. What it cannot show: speed, heat, files that come late, sound, touch.
import Foundation
import SwiftUI
import QuartzCore
enum SimClock { private static let lock = NSLock(); nonisolated(unsafe) private static var at: Double = 1000; static func tick() -> Double { lock.lock(); defer { lock.unlock() }; at += 1.0 / 120.0; return at }; static var now: Double { lock.lock(); defer { lock.unlock() }; return at } }
func CACurrentMediaTime() -> Double { return SimClock.now }
struct ImportView: View { var body: some View { Text("") } }
