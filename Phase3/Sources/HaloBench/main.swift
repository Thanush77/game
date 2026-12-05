import Foundation
import CryptoKit
import HaloExperiments

let start = ProcessInfo.processInfo.systemUptime
var vm = try HaloTinyMachine(program: .originalGame)
let count = 3000
for i in 0..<count { try vm.frame(x: i % 240 < 120 ? 1 : -1, y: i % 180 < 90 ? 1 : -1) }
let elapsed = ProcessInfo.processInfo.systemUptime - start
var pacer = HaloInputPacer(); var changesPreserved = true; var lastX = -1; var maxGap = 0.0; var lastTime: Double?
for i in 0..<1800 {
    let now = Double(i)/30, x = i >= 300 && i < 600 ? 1000 : 0
    let sent = pacer.shouldSend(x: x, y: 0, now: now)
    if x != lastX && !sent { changesPreserved = false }
    if sent { if let lastTime { maxGap = max(maxGap,now-lastTime) }; lastTime = now }
    lastX = x
}
let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
let capsule = try encoder.encode(HaloGuestCapsule(program: .originalGame))
if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--write-capsule" {
    try capsule.write(to: URL(fileURLWithPath: CommandLine.arguments[2]), options: .atomic)
}
let report: [String:Any] = ["schema":"halo.phase3.benchmark/1", "executionHost":"Mac CPU (this process); not Telegram",
    "guest":"original halo-tiny-vm ISA; not Windows/x64/AAA", "jitRequired":false,
    "guestFrames":vm.frames,"guestInstructions":vm.instructions,"wallSeconds":elapsed,
    "guestSoftwareFrameMeanMs":elapsed/Double(count)*1000,"pixelSHA256":HaloGuestCapsule.digest(Data(vm.pixels)),
    "capsuleBytes":capsule.count,"capsuleSHA256":HaloGuestCapsule.digest(capsule),
    "inputTraceClass":"synthetic 60-second idle/hold/release at 30Hz", "baselinePackets":1800,
    "coalescedPackets":pacer.emitted,"suppressedPackets":pacer.suppressed,
    "packetReductionFraction":1-Double(pacer.emitted)/1800,"inputChangesPreserved":changesPreserved,
    "maxHeartbeatGapSeconds":maxGap,"physicalVideoFramesMeasured":false,"energyReductionMeasured":false,
    "gtaGameplay":false]
print(String(data:try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]),encoding:.utf8)!)
