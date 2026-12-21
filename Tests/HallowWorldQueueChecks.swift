// Exercises the production OpenWorld owner queue with its real C++ simulation.
import Foundation
import QuartzCore
import simd
struct PackError: Error, CustomStringConvertible { let description: String }
struct Pack { let triangles: Int; let mesh: Data }
// INSERT_OPEN_WORLD_SOURCE
func pump(_ ready: () -> Bool) {
    let deadline=Date().addingTimeInterval(10)
    while !ready() && Date()<deadline { _ = RunLoop.current.run(mode:.default,before:Date().addingTimeInterval(0.002)) }
    assert(ready(),"world callback or batch timed out")
}
func snapshot(_ w: OpenWorld) throws -> Data {
    var result: Result<Data,PackError>?
    w.checkpoint { result=$0 }
    pump { result != nil };return try result!.get()
}
func restore(_ w: OpenWorld,_ data: Data) throws {
    var result: Result<Void,PackError>?
    w.restoreCheckpoint(data) { result=$0 }
    pump { result != nil };try result!.get()
}
let root=URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true)
let mesh=try Data(contentsOf:root.appendingPathComponent("mesh.bin"))
let a=try OpenWorld(pack:Pack(triangles:2,mesh:mesh),rules:root.appendingPathComponent("openworld.rules"),extras:root.appendingPathComponent("extras.json"))
let b=try OpenWorld(pack:Pack(triangles:2,mesh:mesh),rules:root.appendingPathComponent("openworld.rules"),extras:root.appendingPathComponent("extras.json"))
var clock=100.0
func advance(_ w: OpenWorld) {
    let args=OWInput(actions:UInt32(OW_INPUT_MELEE|OW_INPUT_BOLT),pitchUpDeg:0)
    _=w.advance(now:clock,eye:SIMD3(0,0,64),yawDegrees:0,dayHours:12,mode:1,input:args)
}
advance(a)
for _ in 0..<90 {
    let before=a.stepsDone;clock+=1.0/60.0+0.0000001;advance(a)
    pump { a.stepsDone>before };advance(a)
}
let state=try snapshot(a);assert(a.stats().ticks>0)
var transferred=false
b.restoreCheckpoint(state) { result in if case .failure(let e)=result { fatalError("restore \(e)") };transferred=true }
// Controls arriving while restore is queued must not advance the new world.
assert(!b.advance(now:clock+5,eye:SIMD3(500,0,64),yawDegrees:90,dayHours:18,mode:1,input:OWInput(actions:0,pitchUpDeg:0)))
var nestedRejected=false
b.checkpoint { if case .failure = $0 { nestedRejected=true } }
assert(nestedRejected);pump { transferred }
let restoredState=try snapshot(b);assert(restoredState==state)
assert(b.newEvents.isEmpty) // restored sounds are historical, not emitted twice
var corrupt=state;corrupt[20]^=1
var rejected=false
b.restoreCheckpoint(corrupt) { if case .failure = $0 { rejected=true } }
pump { rejected };let afterReject=try snapshot(b);assert(afterReject==state)
advance(a);advance(b) // reset clocks without simulating time spent in transfer
for _ in 0..<120 {
    let sa=a.stepsDone,sb=b.stepsDone;clock+=1.0/60.0+0.0000001;advance(a);advance(b)
    pump { a.stepsDone>sa && b.stepsDone>sb };advance(a);advance(b)
}
let finalA=try snapshot(a),finalB=try snapshot(b);assert(finalA==finalB)
print("WORLD_QUEUE_PASS queued_restore=true input_frozen=true nested_transfer_rejected=true continuation_equal=true")
