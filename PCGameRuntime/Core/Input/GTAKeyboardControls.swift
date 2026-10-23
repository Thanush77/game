import Foundation

public enum PCKeyboardEvent: Sendable, Equatable {
    case key(Int32, Bool)
    case mouseButton(UInt32)
    case mouseMotion(Int32, Int32)
}

/// GTA's standard PC bindings, driven by the existing touch layout. Emits
/// edges rather than repeated downs and releases every held input on reset.
public struct GTAKeyboardControls: Sendable {
    public private(set) var menuOpen = false
    public private(set) var heldKeys: Set<Int32> = []
    private var heldMouse: UInt8 = 0
    private var previousButtons: UInt16 = 0
    private var closingMenu = false
    private var lookX: Double = 0, lookY: Double = 0
    private var remainderX: Double = 0, remainderY: Double = 0
    public init() {}

    public mutating func update(_ pad: XInputState, driving: Bool) -> [PCKeyboardEvent] {
        if pad.buttons & 0x0010 != 0 && previousButtons & 0x0010 == 0 {
            menuOpen.toggle(); closingMenu = false
        }
        if menuOpen && pad.buttons & 0x2000 != 0 { closingMenu = true }
        if closingMenu && pad.buttons & 0x2000 == 0 && previousButtons & 0x2000 != 0 {
            menuOpen = false; closingMenu = false
        }
        previousButtons = pad.buttons
        var keys: Set<Int32> = []
        func button(_ mask: UInt16, _ key: Int32) { if pad.buttons & mask != 0 { keys.insert(key) } }
        let threshold: Int16 = 8000
        if pad.leftX < -threshold { keys.insert(menuOpen ? 0x25 : 0x41) }
        if pad.leftX > threshold { keys.insert(menuOpen ? 0x27 : 0x44) }
        if menuOpen || !driving {
            if pad.leftY > threshold { keys.insert(menuOpen ? 0x26 : 0x57) }
            if pad.leftY < -threshold { keys.insert(menuOpen ? 0x28 : 0x53) }
        }
        button(0x0010, 0x1b)
        for (mask, key) in [(UInt16(1),Int32(0x26)),(2,0x28),(4,0x25),(8,0x27)] { button(mask,key) }
        var mouse: UInt8 = 0
        if menuOpen {
            button(0x1000,0x0d); button(0x2000,0x1b)
        } else {
            button(0x0020,0x56); button(0x8000,0x46)
            button(0x0080,0x43)
            if driving {
                if pad.rightTrigger > 30 { keys.insert(0x57) }
                if pad.leftTrigger > 30 { keys.insert(0x53) }
                button(0x0200,0x20); button(0x0040,0x45)
                if pad.buttons & 0x0100 != 0 { mouse |= 2 }
                button(0x4000,0x09)
                button(0x1000,0x26); button(0x2000,0x56)
            } else {
                button(0x1000,0x10); button(0x2000,0x52); button(0x4000,0x20)
                button(0x0100,0x09); button(0x0200,0x51); button(0x0040,0x11)
                if pad.rightTrigger > 30 { mouse |= 1 }
                if pad.leftTrigger > 30 { mouse |= 2 }
            }
        }
        lookX = menuOpen ? 0 : Double(pad.rightX)/32768
        lookY = menuOpen ? 0 : -Double(pad.rightY)/32768
        if lookX == 0 { remainderX = 0 }
        if lookY == 0 { remainderY = 0 }
        var events = heldKeys.subtracting(keys).sorted().map { PCKeyboardEvent.key($0,false) }
        events += keys.subtracting(heldKeys).sorted().map { .key($0,true) }
        for (bit, down, up) in [(UInt8(1),UInt32(2),UInt32(4)),(2,8,16)] {
            if heldMouse & bit != mouse & bit { events.append(.mouseButton(mouse & bit != 0 ? down : up)) }
        }
        heldKeys = keys; heldMouse = mouse
        return events
    }

    public mutating func advance(seconds: Double) -> [PCKeyboardEvent] {
        guard seconds.isFinite, seconds > 0 else { return [] }
        // A stalled UI must not send a giant camera jump when it resumes.
        let duration = min(seconds,0.05), pixelsPerSecond = 900.0
        remainderX += lookX * pixelsPerSecond * duration
        remainderY += lookY * pixelsPerSecond * duration
        let x = Int32(remainderX), y = Int32(remainderY)
        remainderX -= Double(x); remainderY -= Double(y)
        return x != 0 || y != 0 ? [.mouseMotion(x,y)] : []
    }

    public mutating func reset() -> [PCKeyboardEvent] {
        menuOpen = false; closingMenu = false; previousButtons = 0
        return update(XInputState(),driving:false)
    }
}
