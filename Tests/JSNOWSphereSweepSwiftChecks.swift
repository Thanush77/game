import Foundation

// Literal geometry through the C ABI; Mac execution, separate iOS compilation.
var bytes = [UInt8](repeating: 0, count: 144)
func u32(_ at: Int, _ value: UInt32) {
    for i in 0..<4 { bytes[at+i] = UInt8(truncatingIfNeeded: value >> (i*8)) }
}
func f32(_ at: Int, _ value: Float) { u32(at, value.bitPattern) }
bytes.replaceSubrange(0..<8, with: Array("JSCL0001".utf8))
u32(8,1); u32(12,1)
f32(40,-1); f32(44,-1); f32(52,1); f32(56,-1); f32(68,1)
f32(104,-1); f32(108,-1); f32(116,1); f32(120,1)
u32(128,1); u32(136,1)
var message = [CChar](repeating: 0, count: 128)
let handle = bytes.withUnsafeBytes { jsc_world_create($0.baseAddress,$0.count,&message,128) }
guard let handle else { fatalError(String(cString: message)) }
defer { jsc_world_destroy(handle) }
let from: [Double] = [0,0,2], to: [Double] = [0,0,-2]
var hit = JSCHit()
let ok = from.withUnsafeBufferPointer { a in to.withUnsafeBufferPointer { b in
    jsc_world_sphere_sweep(handle,a.baseAddress,b.baseAddress,0.5,&hit,&message,128)
} }
precondition(ok == 1 && hit.hit == 1 && hit.fraction == 0.375 && hit.normal_z == 1 && message[0] == 0)
let bad = from.withUnsafeBufferPointer { a in to.withUnsafeBufferPointer { b in
    jsc_world_sphere_sweep(handle,a.baseAddress,b.baseAddress,-1,&hit,&message,128)
} }
precondition(bad == 0 && hit.hit == 0 && hit.fraction == 1 && message[0] != 0)
print("SWIFT_SPHERE_SWEEP_LITERAL_AND_REJECTION_PASS phoneRun=false gameplayQualified=false")
