import Foundation

public struct XInputState: Codable, Sendable, Equatable {
    public var buttons: UInt16 = 0
    public var leftTrigger: UInt8 = 0
    public var rightTrigger: UInt8 = 0
    public var leftX: Int16 = 0
    public var leftY: Int16 = 0
    public var rightX: Int16 = 0
    public var rightY: Int16 = 0
    public init() {}
    public static func axis(_ value: Float) -> Int16 {
        guard value.isFinite else { return 0 }
        let clamped = min(1, max(-1, value))
        return Int16(clamped * (clamped < 0 ? 32768 : 32767))
    }
    public static func trigger(_ value: Float) -> UInt8 {
        guard value.isFinite else { return 0 }
        return UInt8(min(1, max(0, value)) * 255)
    }
    /// Radial dead zone, unit-circle clamping, and Windows' positive-up Y axis.
    public static func stick(x: Float, y: Float, deadZone: Float = 0.12) -> (Int16, Int16) {
        guard x.isFinite, y.isFinite else { return (0, 0) }
        let dx = min(1, max(-1, x)), dy = min(1, max(-1, y))
        let magnitude = sqrt(dx * dx + dy * dy)
        let zone = deadZone.isFinite ? min(0.9, max(0, deadZone)) : 0.12
        guard magnitude > zone else { return (0, 0) }
        let strength = (min(1, magnitude) - zone) / (1 - zone)
        return (axis(dx / magnitude * strength), axis(dy / magnitude * strength))
    }
}
