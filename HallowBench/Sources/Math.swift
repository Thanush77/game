// Matrix helpers (right-handed, Metal clip depth 0...1).
import simd

func perspective(fovyRadians: Float, aspect: Float, near: Float, far: Float) -> simd_float4x4 {
    let y = 1 / tan(fovyRadians * 0.5)
    let x = y / aspect
    let z = far / (near - far)
    return simd_float4x4(columns: (SIMD4<Float>(x, 0, 0, 0),
                                   SIMD4<Float>(0, y, 0, 0),
                                   SIMD4<Float>(0, 0, z, -1),
                                   SIMD4<Float>(0, 0, z * near, 0)))
}

func lookAt(eye: SIMD3<Float>, center: SIMD3<Float>, up: SIMD3<Float>) -> simd_float4x4 {
    let f = simd_normalize(center - eye)
    let s = simd_normalize(simd_cross(f, up))
    let u = simd_cross(s, f)
    return simd_float4x4(columns: (SIMD4<Float>(s.x, u.x, -f.x, 0),
                                   SIMD4<Float>(s.y, u.y, -f.y, 0),
                                   SIMD4<Float>(s.z, u.z, -f.z, 0),
                                   SIMD4<Float>(-simd_dot(s, eye), -simd_dot(u, eye), simd_dot(f, eye), 1)))
}
