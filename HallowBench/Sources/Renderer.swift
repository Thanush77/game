// Draws the benchmark: real frames at a chosen share of the screen's pixels (upscaled by MetalFX),
// and in-between frames painted from the last real frame with the newest camera.
import MetalKit
import MetalFX
import QuartzCore
import simd

struct Vertex { var position: SIMD4<Float>; var normal: SIMD4<Float> }
struct Uniforms { var viewProj: simd_float4x4; var cameraPos: SIMD4<Float>; var lightCount: UInt32; var octaves: UInt32; var time: Float; var pad: Float = 0 }
struct PaintParams { var lastToNew: simd_float4x4; var size: SIMD2<UInt32>; var iterations: UInt32; var depthScale: SIMD2<Float> }

final class Renderer: NSObject, MTKViewDelegate {
    static let maxLights = 512
    let device: MTLDevice
    let queue: MTLCommandQueue
    let timer = GPUTimer()

    // Set by BenchRunner
    var pixelShare: Float = 0.25          // share of screen pixels drawn in a real frame
    var realOnly = false                  // every frame real (calibration and sweeps)
    var paintsPerReal = 3                 // 30 real + 90 painted = 120 shown
    var lightCount: UInt32 = 32
    var octaves: UInt32 = 4
    var onCycle: ((_ realMs: Double, _ paintMsTotal: Double) -> Void)?

    private let scenePipeline: MTLRenderPipelineState
    private let depthState: MTLDepthStencilState
    private let paintPipeline: MTLComputePipelineState
    private let vertexBuffer: MTLBuffer, indexBuffer: MTLBuffer, indexCount: Int
    private let instanceBuffer: MTLBuffer, instanceCount: Int
    private let lightBuffer: MTLBuffer

    private var colorLow: MTLTexture?, depthLow: MTLTexture?, colorFull: MTLTexture?
    private var scaler: MTLFXSpatialScaler?
    private var scalerInW = 0, scalerInH = 0
    private(set) var scalerNote = ""
    private var fullW = 0, fullH = 0
    private var frameIndex = 0
    private var haveReal = false
    private var lastViewProj = matrix_identity_float4x4
    private var lastDepthScale = SIMD2<Float>(1, 1)
    private let start = CACurrentMediaTime()

    init?(view: MTKView) {
        guard let device = view.device, let queue = device.makeCommandQueue(),
              let library = device.makeDefaultLibrary() else { return nil }
        self.device = device; self.queue = queue
        view.colorPixelFormat = .bgra8Unorm
        view.framebufferOnly = false                      // painted frames are written by a compute kernel
        view.preferredFramesPerSecond = 120
        view.autoResizeDrawable = true

        let pd = MTLRenderPipelineDescriptor()
        pd.vertexFunction = library.makeFunction(name: "scene_vertex")
        pd.fragmentFunction = library.makeFunction(name: "scene_fragment")
        pd.colorAttachments[0].pixelFormat = .bgra8Unorm
        pd.depthAttachmentPixelFormat = .depth32Float
        guard let sp = try? device.makeRenderPipelineState(descriptor: pd),
              let pf = library.makeFunction(name: "paint_frame_bench"),
              let pp = try? device.makeComputePipelineState(function: pf) else { return nil }
        scenePipeline = sp; paintPipeline = pp
        let dd = MTLDepthStencilDescriptor(); dd.depthCompareFunction = .less; dd.isDepthWriteEnabled = true
        depthState = device.makeDepthStencilState(descriptor: dd)!

        // Mesh: UV sphere, 24 x 16 segments (768 triangles)
        var verts: [Vertex] = [], idx: [UInt32] = []
        let seg = 24, rings = 16
        for r in 0...rings {
            let phi = Float(r) / Float(rings) * .pi
            for s in 0...seg {
                let th = Float(s) / Float(seg) * 2 * .pi
                let n = SIMD3<Float>(sin(phi) * cos(th), cos(phi), sin(phi) * sin(th))
                verts.append(Vertex(position: SIMD4(n, 1), normal: SIMD4(n, 0)))
            }
        }
        for r in 0..<rings { for s in 0..<seg {
            let a = UInt32(r * (seg + 1) + s), b = a + UInt32(seg + 1)
            idx += [a, b, a + 1, a + 1, b, b + 1]
        } }
        vertexBuffer = device.makeBuffer(bytes: verts, length: MemoryLayout<Vertex>.stride * verts.count)!
        indexBuffer = device.makeBuffer(bytes: idx, length: 4 * idx.count)!
        indexCount = idx.count

        // City: 64 x 64 instances (about 3.1 million triangles per frame)
        var rng = SystemRandomNumberGenerator()
        var inst: [SIMD4<Float>] = []
        for z in 0..<64 { for x in 0..<64 {
            let sc = Float.random(in: 0.6...1.4, using: &rng)
            inst.append(SIMD4(Float(x) * 3, sc + Float.random(in: 0...3, using: &rng), Float(z) * 3, sc))
        } }
        instanceBuffer = device.makeBuffer(bytes: inst, length: 16 * inst.count)!
        instanceCount = inst.count
        var lights: [SIMD4<Float>] = []
        for _ in 0..<Renderer.maxLights {
            lights.append(SIMD4(Float.random(in: 0...192, using: &rng), Float.random(in: 2...7, using: &rng),
                                Float.random(in: 0...192, using: &rng), Float.random(in: 6...14, using: &rng)))
        }
        lightBuffer = device.makeBuffer(bytes: lights, length: 16 * lights.count)!
        super.init()
    }

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {
        allocate(width: Int(size.width), height: Int(size.height))
    }

    private func allocate(width: Int, height: Int) {
        guard width > 0, height > 0 else { return }
        fullW = width; fullH = height
        func makeScaler(_ inW: Int, _ inH: Int) -> MTLFXSpatialScaler? {
            let sd = MTLFXSpatialScalerDescriptor()
            sd.inputWidth = inW; sd.inputHeight = inH              // content size is set per frame
            sd.outputWidth = width; sd.outputHeight = height
            sd.colorTextureFormat = .bgra8Unorm; sd.outputTextureFormat = .bgra8Unorm
            sd.colorProcessingMode = .perceptual
            return sd.makeSpatialScaler(device: device)
        }
        scaler = makeScaler(width, height); scalerInW = width; scalerInH = height
        if scaler == nil { scalerInW = width * 3 / 4; scalerInH = height * 3 / 4; scaler = makeScaler(scalerInW, scalerInH) }
        func tex(_ f: MTLPixelFormat, _ u: MTLTextureUsage) -> MTLTexture? {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: width, height: height, mipmapped: false)
            d.usage = u; d.storageMode = .private
            return device.makeTexture(descriptor: d)
        }
        colorLow = tex(.bgra8Unorm, MTLTextureUsage([.renderTarget, .shaderRead]).union(scaler?.colorTextureUsage ?? []))
        depthLow = tex(.depth32Float, [.renderTarget, .shaderRead])
        colorFull = tex(.bgra8Unorm, MTLTextureUsage([.shaderRead, .renderTarget]).union(scaler?.outputTextureUsage ?? []))
        haveReal = false
    }

    private func camera(_ t: Float) -> (simd_float4x4, SIMD3<Float>) {
        let eye = SIMD3<Float>(96 + 60 * cos(t * 0.15), 8 + 2 * sin(t * 0.3), 96 + 60 * sin(t * 0.15))
        let yaw = t * 0.15 + .pi + 0.6 * sin(t * 1.3)          // the "player" keeps turning left and right
        let dir = SIMD3<Float>(cos(yaw), -0.12, sin(yaw))
        let view = lookAt(eye: eye, center: eye + dir, up: SIMD3(0, 1, 0))
        let proj = perspective(fovyRadians: .pi / 3, aspect: Float(fullW) / Float(max(1, fullH)), near: 0.1, far: 400)
        return (proj * view, eye)
    }

    func draw(in view: MTKView) {
        let ds = view.drawableSize
        if Int(ds.width) != fullW || Int(ds.height) != fullH { allocate(width: Int(ds.width), height: Int(ds.height)) }
        guard let drawable = view.currentDrawable, let colorLow, let depthLow, let colorFull else { return }
        let t = Float(CACurrentMediaTime() - start)
        let (viewProj, eye) = camera(t)
        let isReal = realOnly || !haveReal || frameIndex % (paintsPerReal + 1) == 0
        if isReal {
            if haveReal && !realOnly {
                onCycle?(timer.lastMs(.real) + timer.lastMs(.upscale), timer.lastMs(.paint) * Double(paintsPerReal))
            }
            encodeReal(drawable: drawable, colorLow: colorLow, depthLow: depthLow, colorFull: colorFull,
                       viewProj: viewProj, eye: eye, t: t)
        } else {
            encodePaint(drawable: drawable, colorFull: colorFull, depthLow: depthLow, viewProj: viewProj)
        }
        frameIndex += 1
    }

    private func encodeReal(drawable: CAMetalDrawable, colorLow: MTLTexture, depthLow: MTLTexture,
                            colorFull: MTLTexture, viewProj: simd_float4x4, eye: SIMD3<Float>, t: Float) {
        let lin = sqrt(min(1, max(0.005, pixelShare)))
        let w = max(1, Int(Float(fullW) * lin)), h = max(1, Int(Float(fullH) * lin))
        guard let cb = queue.makeCommandBuffer() else { return }
        let rp = MTLRenderPassDescriptor()
        rp.colorAttachments[0].texture = colorLow
        rp.colorAttachments[0].loadAction = .clear
        rp.colorAttachments[0].clearColor = MTLClearColor(red: 0.02, green: 0.02, blue: 0.03, alpha: 1)
        rp.colorAttachments[0].storeAction = .store
        rp.depthAttachment.texture = depthLow
        rp.depthAttachment.loadAction = .clear
        rp.depthAttachment.clearDepth = 1
        rp.depthAttachment.storeAction = .store
        guard let enc = cb.makeRenderCommandEncoder(descriptor: rp) else { return }
        var u = Uniforms(viewProj: viewProj, cameraPos: SIMD4(eye, 1), lightCount: min(lightCount, UInt32(Renderer.maxLights)),
                         octaves: octaves, time: t)
        enc.setViewport(MTLViewport(originX: 0, originY: 0, width: Double(w), height: Double(h), znear: 0, zfar: 1))
        enc.setScissorRect(MTLScissorRect(x: 0, y: 0, width: w, height: h))
        enc.setRenderPipelineState(scenePipeline)
        enc.setDepthStencilState(depthState)
        enc.setCullMode(.none)
        enc.setVertexBuffer(vertexBuffer, offset: 0, index: 0)
        enc.setVertexBuffer(instanceBuffer, offset: 0, index: 1)
        enc.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 2)
        enc.setFragmentBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 2)
        enc.setFragmentBuffer(lightBuffer, offset: 0, index: 3)
        enc.drawIndexedPrimitives(type: .triangle, indexCount: indexCount, indexType: .uint32,
                                  indexBuffer: indexBuffer, indexBufferOffset: 0, instanceCount: instanceCount)
        enc.endEncoding()
        timer.track(cb, as: .real)
        cb.commit()

        guard let cb2 = queue.makeCommandBuffer() else { return }
        if let scaler, lin < 0.999, w <= scalerInW, h <= scalerInH {
            scaler.inputContentWidth = w
            scaler.inputContentHeight = h
            scaler.colorTexture = colorLow
            scaler.outputTexture = colorFull
            scaler.encode(commandBuffer: cb2)
            scalerNote = "MetalFX"
        } else {
            // full size, or no MetalFX scaler for this size: plain copy (no upscaling)
            if let b = cb2.makeBlitCommandEncoder() { b.copy(from: colorLow, to: colorFull); b.endEncoding() }
            scalerNote = lin < 0.999 ? "copy (no MetalFX scaler for this size)" : "copy"
        }
        if let b = cb2.makeBlitCommandEncoder() { b.copy(from: colorFull, to: drawable.texture); b.endEncoding() }
        cb2.present(drawable)
        timer.track(cb2, as: .upscale)
        cb2.commit()
        lastViewProj = viewProj
        lastDepthScale = SIMD2(Float(w) / Float(fullW), Float(h) / Float(fullH))
        haveReal = true
    }

    private func encodePaint(drawable: CAMetalDrawable, colorFull: MTLTexture, depthLow: MTLTexture, viewProj: simd_float4x4) {
        guard let cb = queue.makeCommandBuffer(), let enc = cb.makeComputeCommandEncoder() else { return }
        var p = PaintParams(lastToNew: viewProj * simd_inverse(lastViewProj),
                            size: SIMD2(UInt32(fullW), UInt32(fullH)), iterations: 3, depthScale: lastDepthScale)
        enc.setComputePipelineState(paintPipeline)
        enc.setTexture(colorFull, index: 0)
        enc.setTexture(depthLow, index: 1)
        enc.setTexture(drawable.texture, index: 2)
        enc.setBytes(&p, length: MemoryLayout<PaintParams>.stride, index: 0)
        let tw = paintPipeline.threadExecutionWidth, th = max(1, paintPipeline.maxTotalThreadsPerThreadgroup / tw)
        enc.dispatchThreads(MTLSize(width: fullW, height: fullH, depth: 1),
                            threadsPerThreadgroup: MTLSize(width: tw, height: th, depth: 1))
        enc.endEncoding()
        cb.present(drawable)
        timer.track(cb, as: .paint)
        cb.commit()
    }
}
