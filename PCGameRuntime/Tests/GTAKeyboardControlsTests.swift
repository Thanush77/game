import XCTest
@testable import RuntimeCore

final class GTAKeyboardControlsTests: XCTestCase {
    func testWalkingHoldsAndIndependentReleases() {
        var input = GTAKeyboardControls(), pad = XInputState()
        pad.leftY = 32767; pad.buttons = 0x1000; pad.leftTrigger = 255; pad.rightTrigger = 255
        let events = input.update(pad,driving:false)
        XCTAssertTrue(events.contains(.key(0x57,true)))
        XCTAssertTrue(events.contains(.key(0x10,true)))
        XCTAssertTrue(events.contains(.mouseButton(2)))
        XCTAssertTrue(events.contains(.mouseButton(8)))
        XCTAssertEqual(input.update(pad,driving:false),[])
        pad.leftY = 0
        XCTAssertEqual(input.update(pad,driving:false),[.key(0x57,false)])
        let released = input.reset()
        XCTAssertTrue(released.contains(.key(0x10,false)))
        XCTAssertTrue(released.contains(.mouseButton(4)))
        XCTAssertTrue(released.contains(.mouseButton(16)))
        XCTAssertEqual(input.reset(),[])
    }
    func testDrivingPedalsSteeringAndHandbrake() {
        var input = GTAKeyboardControls(), pad = XInputState()
        pad.leftX = -32768; pad.leftY = 32767
        XCTAssertEqual(input.update(pad,driving:true),[.key(0x41,true)])
        pad.rightTrigger = 255; pad.buttons = 0x0200
        let events = input.update(pad,driving:true)
        XCTAssertTrue(events.contains(.key(0x57,true))); XCTAssertTrue(events.contains(.key(0x20,true)))
        pad.rightTrigger = 0; pad.leftTrigger = 255
        let braking = input.update(pad,driving:true)
        XCTAssertTrue(braking.contains(.key(0x57,false))); XCTAssertTrue(braking.contains(.key(0x53,true)))
        XCTAssertTrue(input.reset().contains(.key(0x20,false)))
    }
    func testPauseNavigationAndReturnReleaseAllKeys() {
        var input = GTAKeyboardControls(), pad = XInputState()
        pad.leftY = 32767
        _ = input.update(pad,driving:false)
        pad.buttons = 0x0010
        let pause = input.update(pad,driving:false)
        XCTAssertTrue(input.menuOpen)
        XCTAssertTrue(pause.contains(.key(0x57,false)))
        XCTAssertTrue(pause.contains(.key(0x26,true)))
        XCTAssertTrue(pause.contains(.key(0x1b,true)))
        pad.buttons = 0x1000
        XCTAssertTrue(input.update(pad,driving:false).contains(.key(0x0d,true)))
        pad.buttons = 0x2000
        XCTAssertTrue(input.update(pad,driving:false).contains(.key(0x1b,true)))
        pad.buttons = 0
        let resumed = input.update(pad,driving:false)
        XCTAssertFalse(input.menuOpen)
        XCTAssertTrue(resumed.contains(.key(0x1b,false)))
        XCTAssertFalse(resumed.contains(.key(0x52,true)))
    }
    func testCameraDirectionRateBudgetAndNeutralReset() {
        var input = GTAKeyboardControls(), pad = XInputState()
        pad.rightX = 16384; pad.rightY = 16384
        _ = input.update(pad,driving:false)
        XCTAssertEqual(input.advance(seconds:0.02),[.mouseMotion(9,-9)])
        XCTAssertEqual(input.advance(seconds:20),[.mouseMotion(22,-22)])
        XCTAssertEqual(input.advance(seconds:.nan),[])
        _ = input.reset()
        XCTAssertEqual(input.advance(seconds:0.02),[])
    }
    func testSharedActionsDoNotReleaseAnotherHold() {
        var input = GTAKeyboardControls(), pad = XInputState()
        pad.buttons = 0x2000 | 0x0020
        XCTAssertEqual(input.update(pad,driving:true),[.key(0x56,true)])
        pad.buttons = 0x0020
        XCTAssertEqual(input.update(pad,driving:true),[])
        XCTAssertEqual(input.reset(),[.key(0x56,false)])
    }
}
