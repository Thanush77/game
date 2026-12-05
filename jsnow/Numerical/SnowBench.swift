// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Darwin

enum SnowBench {
    private static func now() -> UInt64 { DispatchTime.now().uptimeNanoseconds }
    private static func usage() throws -> (Double, Int64) {
        var value = rusage()
        guard getrusage(RUSAGE_SELF, &value) == 0 else { throw SnowError.invalid("process-accounting") }
        let seconds = Double(value.ru_utime.tv_sec+value.ru_stime.tv_sec) +
            Double(value.ru_utime.tv_usec+value.ru_stime.tv_usec)/1_000_000
        return (seconds, Int64(value.ru_maxrss)) // Darwin: ru_maxrss is bytes.
    }
    private static func percentile(_ values: [Double], _ p: Double) -> Double {
        values[max(0,min(values.count-1,Int(ceil(p*Double(values.count)))-1))]
    }
    static func profile() throws -> [String: Any] {
        let world = try SnowScene.world(), assets = try SnowScene.assets()
        let renderer = try SnowRenderer(width: 640,height: 360)
        let start = now(); var count = 0
        while Double(now()-start)/1_000_000_000 < 4 {
            try world.apply(45,input: SnowInput(throttle: 1,steer: 0.2)); try world.step()
            try renderer.render(entities: SnowScene.renderEntities(world),assets: assets,camera: SnowScene.camera(world))
            count += 1
        }
        return ["status": "PROFILE_WORKLOAD_ONLY_NOT_FPS_MEASUREMENT","frames": count,
            "elapsedSeconds": Double(now()-start)/1_000_000_000,"width": 640,"height": 360]
    }
    static func run(output: URL, samples: Int = 60, warmup: Int = 10,reuseShading: Bool = true) throws -> [String: Any] {
        guard (30...600).contains(samples) && (1...120).contains(warmup) else { throw SnowError.invalid("benchmark-count") }
        let assets = try SnowScene.assets()
        var rows: [[String: Any]] = [], csv = "mode,width,height,samples,warmup,median_ms,p95_ms,p99_ms,process_cpu_percent_all_logical_cores,peak_rss_bytes\n"
        for (width,height) in [(320,180),(640,360),(1280,720),(1920,1080)] {
            for mode in ["simulation-only","rasterization-only","combined"] {
                let world = try SnowScene.world(), renderer = try SnowRenderer(width: width,height: height,reuseShading: reuseShading)
                func input() throws {
                    let phase = world.tick%180
                    try world.apply(45,input: SnowInput(throttle: phase<120 ? 1 : -0.4,steer: phase>=60 && phase<120 ? 0.25 : 0))
                }
                func frame() throws -> Double {
                    if mode == "rasterization-only" {
                        try input(); try world.step()
                        let entities = try SnowScene.renderEntities(world), camera = try SnowScene.camera(world)
                        let start = now(); try renderer.render(entities: entities,assets: assets,camera: camera)
                        return Double(now()-start)/1_000_000
                    }
                    let start = now(); try input(); try world.step()
                    if mode == "combined" {
                        try renderer.render(entities: SnowScene.renderEntities(world),assets: assets,camera: SnowScene.camera(world))
                    }
                    return Double(now()-start)/1_000_000
                }
                for _ in 0..<warmup { _ = try frame() }
                let before = try usage(), begin = now()
                var raw: [Double] = []
                for _ in 0..<samples { raw.append(try frame()) }
                let elapsed = Double(now()-begin)/1_000_000_000, after = try usage()
                let sorted = raw.sorted(), median = percentile(sorted,0.5), p95 = percentile(sorted,0.95), p99 = percentile(sorted,0.99)
                let cpu = 100*(after.0-before.0)/(elapsed*Double(ProcessInfo.processInfo.activeProcessorCount))
                let row: [String: Any] = ["mode": mode,"width": width,"height": height,"samples": samples,"warmupExcluded": warmup,
                    "medianMS": median,"p95MS": p95,"p99MS": p99,"rawFrameMS": raw,
                    "wallSeconds": elapsed,"processCPUSeconds": after.0-before.0,
                    "processCPUPercentAllLogicalCores": cpu,"processPeakRSSBytes": after.1,
                    "fixedSimulationDT": world.fixedDT,"finalTick": world.tick,
                    "shadingReuseEnabled": reuseShading,"shadingCacheBytes": renderer.shadingBytes,
                    "cpuFramebufferBytes": width*height*8,"rasterStatsLastFrame": try JSONSerialization.jsonObject(with: JSONEncoder().encode(renderer.stats))]
                rows.append(row)
                csv += "\(mode),\(width),\(height),\(samples),\(warmup),\(median),\(p95),\(p99),\(cpu),\(after.1)\n"
                print("\(mode) \(width)x\(height): median \(String(format: "%.3f",median)) ms, p99 \(String(format: "%.3f",p99)) ms")
                fflush(stdout)
                if mode == "combined" {
                    try SnowImages.png(renderer.rgba,width: width,height: height,
                        url: output.appendingPathComponent("scene-\(width)x\(height).png"))
                }
            }
        }
        try csv.write(to: output.appendingPathComponent("benchmark.csv"),atomically: true,encoding: .utf8)
        return ["status": "MAC_OWNED_SCENE_CPU_BASELINE_NOT_PHONE_OR_AAA_PERFORMANCE",
            "rows": rows,"os": ProcessInfo.processInfo.operatingSystemVersionString,
            "logicalCPUCount": ProcessInfo.processInfo.activeProcessorCount,"percentile": "nearest rank",
            "scene": "original 10-entity world, 14 visual boxes, 168 source triangles",
            "shadingReuseEnabled": reuseShading,
            "CPU": "simulation and all pixel rendering on this Mac's physical CPU",
            "GPUAPIsUsedForRendering": false,"remoteCompute": false,"telegramUsed": false,
            "displayCompositingMeasured": false,"inputToPhotonMeasured": false,
            "batteryOrTemperatureMeasured": false,"phoneUsed": false,"AAAQualified": false,"fps120Qualified": false,
            "notes": ["Combined includes input, simulation, visual-scene assembly, camera and CPU rasterization; no display/PNG/network.",
                "Rasterization-only advances simulation and assembles scene outside each timed render interval.",
                "CPU percentage covers the whole sampling loop, normalized over active logical CPUs; it is not power.",
                "RSS is the process lifetime high-water mark, not per-row allocated memory or an iPhone limit.",
                "Simulation-only intervals are very short; retain raw values and do not infer AAA/phone rates."]]
    }
}
