import Foundation
import Metal

public struct MetalTestResult: Codable, Sendable {
    public let device: String
    public let passed: Bool
    public let width: Int
    public let height: Int
    public let shaderCompilationMilliseconds: Double
    public let pipelineMilliseconds: Double
    public let pipelineArchiveHit: Bool?
    public let pipelineArchiveNote: String?
    public let gpuMilliseconds: Double?
    public let centerRGBA: [UInt8]
    public let cornerRGBA: [UInt8]
    public let scope: String
}

public enum MetalSmokeTest {
    // Native GPU conformance only; this is not a Direct3D or Windows graphical test.
    public static func run(cacheDirectory: URL? = nil) throws -> MetalTestResult {
        guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else {
            throw failure("NO_DEVICE", "No Metal device or command queue is available.")
        }
        let source = """
        #include <metal_stdlib>
        using namespace metal;
        vertex float4 smokeVertex(uint id [[vertex_id]]) {
            const float2 p[] = {float2(-0.8,-0.8), float2(0.8,-0.8), float2(0.0,0.8)};
            return float4(p[id], 0, 1);
        }
        fragment float4 smokeFragment() { return float4(1,0,0,1); }
        """
        let compilationStart = ProcessInfo.processInfo.systemUptime
        let library = try device.makeLibrary(source: source, options: nil)
        let compilationMS = (ProcessInfo.processInfo.systemUptime - compilationStart) * 1000
        let descriptor = MTLRenderPipelineDescriptor()
        descriptor.vertexFunction = library.makeFunction(name: "smokeVertex")
        descriptor.fragmentFunction = library.makeFunction(name: "smokeFragment")
        descriptor.colorAttachments[0].pixelFormat = .rgba8Unorm
        var archive: MTLBinaryArchive?
        var archiveURL: URL?
        var archiveExists = false
        // iOS 18.1 on this Intel Simulator aborts inside Apple's archive
        // serializer (MTLLoader sliceIDForDevice). This cannot be caught as a
        // Swift error. Keep native rendering tested, but skip simulator archives.
        #if targetEnvironment(simulator)
        let platformCache: URL? = nil
        let archiveNote: String? = "Archive disabled on Simulator; Intel iOS 18.1 serializer abort observed."
        #else
        let platformCache = cacheDirectory
        let archiveNote: String? = nil
        #endif
        if let cacheDirectory = platformCache {
            try FileManager.default.createDirectory(at: cacheDirectory, withIntermediateDirectories: true)
            // Versioned cache: Metal validates GPU/compiler compatibility on load.
            archiveURL = cacheDirectory.appendingPathComponent("native-triangle-v1.metallib")
            archiveExists = FileManager.default.fileExists(atPath: archiveURL!.path)
            let ad = MTLBinaryArchiveDescriptor(); ad.url = archiveExists ? archiveURL : nil
            do { archive = try device.makeBinaryArchive(descriptor: ad) }
            catch { archive = try device.makeBinaryArchive(descriptor: MTLBinaryArchiveDescriptor()); archiveExists = false }
            if let archive { descriptor.binaryArchives = [archive] }
        }
        let pipelineStart = ProcessInfo.processInfo.systemUptime
        var pipeline: MTLRenderPipelineState?
        var hit = false
        if archiveExists {
            pipeline = try? device.makeRenderPipelineState(descriptor: descriptor, options: [.failOnBinaryArchiveMiss], reflection: nil)
            hit = pipeline != nil
        }
        if pipeline == nil {
            try archive?.addRenderPipelineFunctions(descriptor: descriptor)
            pipeline = try device.makeRenderPipelineState(descriptor: descriptor)
            if let archiveURL { try archive?.serialize(to: archiveURL) }
        }
        let pipelineMS = (ProcessInfo.processInfo.systemUptime - pipelineStart) * 1000
        let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 64, height: 64, mipmapped: false)
        td.usage = [.renderTarget]; td.storageMode = .private
        guard let texture = device.makeTexture(descriptor: td),
              let readback = device.makeBuffer(length: 64 * 64 * 4, options: .storageModeShared),
              let command = queue.makeCommandBuffer(), let pipeline else { throw failure("ALLOCATION", "GPU allocation failed.") }
        let pass = MTLRenderPassDescriptor()
        pass.colorAttachments[0].texture = texture
        pass.colorAttachments[0].loadAction = .clear
        pass.colorAttachments[0].storeAction = .store
        pass.colorAttachments[0].clearColor = MTLClearColorMake(0, 0, 0, 1)
        guard let encoder = command.makeRenderCommandEncoder(descriptor: pass) else { throw failure("ENCODER", "Render encoder unavailable.") }
        encoder.setRenderPipelineState(pipeline)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        encoder.endEncoding()
        guard let blit = command.makeBlitCommandEncoder() else { throw failure("BLIT", "Readback encoder unavailable.") }
        blit.copy(from: texture, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
                  sourceSize: MTLSize(width: 64, height: 64, depth: 1), to: readback, destinationOffset: 0,
                  destinationBytesPerRow: 256, destinationBytesPerImage: 16384)
        blit.endEncoding()
        command.commit(); command.waitUntilCompleted()
        guard command.status == .completed else { throw failure("COMMAND_FAILED", "Metal command failed: \((command.error as NSError?)?.code ?? -1).") }
        let pixels = readback.contents().bindMemory(to: UInt8.self, capacity: 16384)
        let center = (0..<4).map { pixels[(32 * 64 + 32) * 4 + $0] }
        let corner = (0..<4).map { pixels[$0] }
        let gpuMS = command.gpuEndTime > command.gpuStartTime ? (command.gpuEndTime - command.gpuStartTime) * 1000 : nil
        return MetalTestResult(device: device.name, passed: center == [255, 0, 0, 255] && corner == [0, 0, 0, 255],
            width: 64, height: 64, shaderCompilationMilliseconds: compilationMS, pipelineMilliseconds: pipelineMS,
            pipelineArchiveHit: archive == nil ? nil : hit, pipelineArchiveNote: archiveNote,
            gpuMilliseconds: gpuMS, centerRGBA: center, cornerRGBA: corner,
            scope: "Native Metal offscreen triangle; no Windows or Direct3D execution")
    }
    private static func failure(_ code: String, _ message: String) -> RuntimeFailure { .init("METAL", code, "native-conformance", message) }
}
