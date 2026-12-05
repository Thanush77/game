// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

enum SnowChecks {
    static func run(output: URL) throws -> [String: Any] {
        var checks: [String] = []
        func expect(_ value: Bool, _ label: String) throws { if !value { throw SnowError.invalid("check-"+label) } }
        func rejected(_ body: () throws -> Void) throws {
            var didReject = false
            do { try body() } catch { didReject = true }
            try expect(didReject, "expected-rejection")
        }
        func test(_ label: String, _ body: () throws -> Void) throws { try body(); checks.append(label) }
        func car(_ id: UInt32 = 1, x: Double = 0, z: Double = 0) -> SnowEntity {
            SnowScene.entity(id,.vehicle,.init(x: x,y: 1,z: z),.init(x: 1,y: 1,z: 1),3)
        }
        let assets = try SnowScene.assets()
        try test("stable-ids-and-duplicate-unknown-rejection") {
            let w = try SnowWorld(); try w.add(car(2)); try w.add(car(1))
            try expect(w.orderedEntities().map(\.id) == [1,2], "stable-order")
            try rejected { try w.add(car(1)) }; try rejected { _ = try w.entity(99) }
            try rejected { try w.apply(99,input: SnowInput()) }
        }
        try test("numerical-entity-and-control-bounds") {
            let w = try SnowWorld(); var bad = car(); bad.position.x = .nan
            try rejected { try w.add(bad) }; bad = car(); bad.halfExtents.z = 0
            try rejected { try w.add(bad) }; try w.add(car())
            try rejected { try w.apply(1,input: SnowInput(throttle: .infinity)) }
            try rejected { try w.apply(1,input: SnowInput(steer: 1.01)) }
            try rejected { _ = try SnowWorld(fixedDT: 0) }
            try rejected { _ = try SnowWorld(fixedDT: .nan) }
        }
        try test("one-step-movement-matches-independent-formula") {
            let w = try SnowWorld(); try w.add(car()); try w.apply(1,input: SnowInput(throttle: 1))
            try w.step(); let c = try w.entity(1)
            let speed = (8.0/60.0)*0.995
            try expect(abs(c.velocity.z-speed)<1e-12 && abs(c.position.z-speed/60)<1e-12 && w.tick == 1, "movement")
        }
        try test("vehicle-collision-separates-and-damages") {
            let w = try SnowWorld(); try w.add(car(1,z: 0)); try w.add(car(2,z: 1))
            try w.step(); let a = try w.entity(1), b = try w.entity(2)
            try expect(a.health == 99 && b.health == 99 && abs(b.position.z-a.position.z) >= 2, "contact")
        }
        try test("static-obstacle-stays-fixed-and-separated-cars-unchanged") {
            let w = try SnowWorld(); try w.add(car(1,z: 1))
            let obstacle = SnowScene.entity(2,.obstacle,.init(x: 0,y: 1,z: 0),.init(x: 1,y: 1,z: 1),5)
            try w.add(obstacle); try w.add(car(3,x: 10)); try w.step()
            try expect(try w.entity(2) == obstacle && w.entity(3).health == 100, "static-and-separated")
        }
        try test("snapshot-is-independent-and-load-continues-exactly") {
            let w = try SnowScene.world(); try w.apply(45,input: SnowInput(throttle: 1,steer: 0.2))
            for _ in 0..<120 { try w.step() }
            let saved = try w.save(), restored = try SnowWorld.load(saved)
            for _ in 0..<120 { try w.step(); try restored.step() }
            try expect(try w.save() == restored.save(), "continued-save")
            var copy = w.snapshot(); copy.entities[0].health = 0
            try expect(w.snapshot().entities[0].health != 0, "snapshot-copy")
        }
        try test("deterministic-replay-and-insertion-order") {
            let a = try SnowWorld(), b = try SnowWorld()
            try a.add(car(1)); try a.add(car(2,z: 12)); try b.add(car(2,z: 12)); try b.add(car(1))
            let events = [SnowRecordedInput(tick: 0,entity: 1,input: SnowInput(throttle: 1)),
                SnowRecordedInput(tick: 120,entity: 1,input: SnowInput(throttle: 0.5,steer: 0.3)),
                SnowRecordedInput(tick: 300,entity: 1,input: SnowInput(throttle: -0.5))]
            try a.replay(events,until: 600); try b.replay(events,until: 600)
            try expect(try a.save() == b.save(), "replay")
        }
        try test("invalid-replay-is-rejected-before-stepping") {
            let w = try SnowScene.world(), original = try w.save()
            try rejected { try w.replay([SnowRecordedInput(tick: 2,entity: 45,input: SnowInput()),
                SnowRecordedInput(tick: 1,entity: 45,input: SnowInput())],until: 10) }
            try rejected { try w.replay([SnowRecordedInput(tick: 1,entity: 100,input: SnowInput())],until: 10) }
            try expect(try original == w.save(), "rejected-replay-atomic")
        }
        try test("malformed-and-unsupported-save-rejected") {
            try rejected { _ = try SnowWorld.load(Data("bad".utf8)) }
            let w = try SnowScene.world(); var s = w.snapshot(); s.format = "GTA5.exe"
            try rejected { _ = try SnowWorld.load(JSONEncoder().encode(s)) }
            s = w.snapshot(); s.entities.append(s.entities[0])
            try rejected { _ = try SnowWorld.load(JSONEncoder().encode(s)) }
        }
        try test("ingestion-index-and-storage-roundtrip") {
            let data = try SnowScene.world().save(), store = SnowMemoryStorage()
            let (w,index) = try SnowIngestion.inspect(data,assets: assets)
            try expect(index.entityIDs.count == 10 && index.sourceSHA256.count == 64, "index")
            try store.put(data,key: "save"); let restored = try SnowWorld.load(store.get("save"))
            try expect(w.snapshot() == restored.snapshot(), "storage")
            try rejected { _ = try store.get("missing") }
            try rejected { try store.put(Data(count: 1_048_577),key: "large") }
            var s = w.snapshot(); s.entities[0].meshID = 999
            try rejected { _ = try SnowIngestion.inspect(JSONEncoder().encode(s),assets: assets) }
        }
        let white = try SnowTexture(width: 1,height: 1,rgba: [255,255,255,255])
        let red = SnowMaterial(id: 1,tint: [220,20,30,255],texture: white)
        let green = SnowMaterial(id: 2,tint: [10,210,30,255],texture: white)
        func vertex(_ x: Double, _ y: Double, _ z: Double = 0.5) -> SnowScreenVertex {
            SnowScreenVertex(x: x,y: y,depth: z,inverseW: 1,uOverW: 0,vOverW: 0)
        }
        func rectangle(_ r: SnowRenderer, _ x0: Double, _ y0: Double, _ x1: Double, _ y1: Double,
                       _ z: Double, _ material: SnowMaterial) throws {
            try r.draw(vertex(x0,y0,z),vertex(x1,y0,z),vertex(x1,y1,z),material: material)
            try r.draw(vertex(x0,y0,z),vertex(x1,y1,z),vertex(x0,y1,z),material: material)
        }
        var reference = [UInt8](repeating: 0,count: 32*32*4)
        for y in 0..<32 { for x in 0..<32 {
            let c: [UInt8] = x>=8 && x<26 && y>=10 && y<28 ? green.tint :
                (x>=3 && x<20 && y>=4 && y<18 ? red.tint : [0,0,0,255])
            reference.replaceSubrange((y*32+x)*4..<(y*32+x+1)*4,with: c)
        } }
        let actual = try SnowRenderer(width: 32,height: 32)
        try test("coverage-and-depth-match-hand-derived-reference") {
            try actual.clear([0,0,0,255]); try rectangle(actual,3,4,20,18,0.7,red); try rectangle(actual,8,10,26,28,0.2,green)
            try expect(actual.rgba == reference, "reference-pixels")
            let reverse = try SnowRenderer(width: 32,height: 32); try reverse.clear([0,0,0,255])
            try rectangle(reverse,8,10,26,28,0.2,green); try rectangle(reverse,3,4,20,18,0.7,red)
            try expect(reverse.rgba == reference, "depth-order-independent")
        }
        try test("top-left-shared-edge-has-order-independent-owner") {
            let a = try SnowRenderer(width: 4,height: 4), b = try SnowRenderer(width: 4,height: 4)
            try a.clear(); try b.clear()
            try a.draw(vertex(0,0),vertex(4,0),vertex(4,4),material: red)
            try a.draw(vertex(0,0),vertex(4,4),vertex(0,4),material: green)
            try b.draw(vertex(0,0),vertex(4,4),vertex(0,4),material: green)
            try b.draw(vertex(4,4),vertex(4,0),vertex(0,0),material: red)
            try expect(a.rgba == b.rgba && a.stats.shadedPixels == 16 && b.stats.shadedPixels == 16, "edge-owner")
            for y in 0..<4 { for x in 0..<4 {
                try expect(a.rgba[(y*4+x)*4] == (x>=y ? red.tint[0] : green.tint[0]), "diagonal-owner")
            } }
        }
        try test("texture-interpolation-is-perspective-correct") {
            var texels: [UInt8] = []; for i in 0..<16 { texels += [UInt8(i*16),0,0,255] }
            let m = SnowMaterial(id: 8,tint: [255,255,255,255],texture: try SnowTexture(width: 16,height: 1,rgba: texels))
            let r = try SnowRenderer(width: 8,height: 8); try r.clear()
            var b = vertex(8,0); b.inverseW = 0.25; b.uOverW = 0.25
            try r.draw(vertex(0,0),b,vertex(0,8),material: m)
            try expect(r.rgba[(1*8+3)*4] == 32, "rational-uv-not-affine")
        }
        try test("degenerate-invalid-and-framebuffer-bounds") {
            let r = try SnowRenderer(width: 8,height: 8); try r.clear(); let before = r.rgba
            try r.draw(vertex(0,0),vertex(1,1),vertex(2,2),material: red)
            try expect(r.rgba == before, "degenerate-no-write")
            try rejected { try r.draw(vertex(.nan,0),vertex(1,1),vertex(2,2),material: red) }
            try rejected { _ = try SnowRenderer(width: 1921,height: 1080) }
            try rejected { _ = try SnowTexture(width: 2,height: 2,rgba: [0]) }
        }
        try test("near-plane-clipping-and-behind-camera-rejection") {
            func mesh(_ z: Double) -> SnowMesh { SnowMesh(id: 9,vertices: [
                SnowVertex(position: .init(x: -0.5,y: -0.5,z: z),u: 0,v: 0),
                SnowVertex(position: .init(x: 0.5,y: -0.5,z: 2),u: 1,v: 0),
                SnowVertex(position: .init(x: 0,y: 0.5,z: 2),u: 0,v: 1)],indices: [0,1,2]) }
            let r = try SnowRenderer(width: 32,height: 32)
            var e = car(); e.position = .zero; e.meshID = 9; e.materialID = 1
            let a = try SnowAssets(meshes: [mesh(0.5)],materials: [red])
            let cam = SnowCamera(eye: .zero,target: .init(x: 0,y: 0,z: 1),fov: .pi/2,near: 1,far: 10)
            try r.render(entities: [e],assets: a,camera: cam)
            try expect(r.stats.clippedTriangles == 2 && r.stats.shadedPixels > 0 &&
                r.depth.allSatisfy({ $0 == .infinity || ($0 >= 0 && $0 <= 1) }), "clip")
            e.position.z = -5; try r.render(entities: [e],assets: a,camera: cam)
            try expect(r.stats.shadedPixels == 0, "behind")
            let before = r.rgba
            try rejected { try r.render(entities: [e],assets: a,camera: SnowCamera(eye: .zero,target: .zero)) }
            try expect(before == r.rgba, "invalid-camera-no-mutation")
        }
        try test("owned-scene-render-is-deterministic") {
            let r = try SnowRenderer(width: 320,height: 180), w = try SnowScene.world()
            try r.render(entities: SnowScene.renderEntities(w),assets: assets,camera: SnowScene.camera(w))
            let first = r.rgba
            try r.render(entities: SnowScene.renderEntities(w),assets: assets,camera: SnowScene.camera(w))
            try expect(first == r.rgba && r.stats.shadedPixels > 0 && r.stats.inputTriangles == 168, "scene")
            try SnowImages.png(r.rgba,width: r.width,height: r.height,url: output.appendingPathComponent("owned-scene.png"))
        }
        try test("visual-ids-handle-full-uint32-without-overflow-or-collision") {
            let w = try SnowWorld(); try w.add(car(.max)); try w.add(car(9000,x: 10))
            let visual = try SnowScene.renderEntities(w)
            try expect(Set(visual.map(\.id)).count == visual.count && visual.count == 6, "visual-identities")
        }
        try test("all-six-frustum-planes-reject-fully-outside-triangles") {
            let cam = SnowCamera(eye: .zero,target: .init(x: 0,y: 0,z: 1),fov: .pi/2,near: 1,far: 10)
            let r = try SnowRenderer(width: 32,height: 32)
            for offset in [SnowVector(x: -10,y: 0,z: 2),.init(x: 10,y: 0,z: 2),
                .init(x: 0,y: -10,z: 2),.init(x: 0,y: 10,z: 2),.init(x: 0,y: 0,z: 0.5),.init(x: 0,y: 0,z: 12)] {
                let mesh = SnowMesh(id: 2,vertices: [SnowVertex(position: .init(x: -0.1,y: -0.1,z: 0),u: 0,v: 0),
                    SnowVertex(position: .init(x: 0.1,y: -0.1,z: 0),u: 1,v: 0),
                    SnowVertex(position: .init(x: 0,y: 0.1,z: 0),u: 0,v: 1)],indices: [0,1,2])
                let a = try SnowAssets(meshes: [mesh],materials: [red])
                var e = car(); e.meshID = 2; e.materialID = 1; e.position = offset
                try r.render(entities: [e],assets: a,camera: cam)
                try expect(r.stats.shadedPixels == 0 && r.stats.clippedTriangles == 0, "outside-plane")
            }
        }
        try test("cached-and-direct-rendering-match-through-free-motion") {
            let cached = try SnowRenderer(width: 320,height: 180), direct = try SnowRenderer(width: 320,height: 180,reuseShading: false)
            let w = try SnowScene.world(); try w.apply(45,input: SnowInput(throttle: 1,steer: 0.3))
            var hits = 0
            for _ in 0..<6 {
                for _ in 0..<20 { try w.step() }
                let entities = try SnowScene.renderEntities(w), camera = try SnowScene.camera(w)
                try cached.render(entities: entities,assets: assets,camera: camera)
                try direct.render(entities: entities,assets: assets,camera: camera)
                try expect(cached.rgba == direct.rgba && cached.depth == direct.depth, "reuse-exact")
                hits += cached.stats.shadeCacheHits
            }
            try expect(hits > 0 && cached.shadingBytes <= 4_194_304, "actual-bounded-reuse")
        }
        try test("changed-material-and-shade-invalidate-reuse") {
            let r = try SnowRenderer(width: 4,height: 4)
            try r.clear(); try r.draw(vertex(0,0),vertex(4,0),vertex(0,4),material: red)
            var changed = green; changed.id = red.id
            try r.clear(); try r.draw(vertex(0,0),vertex(4,0),vertex(0,4),material: changed)
            try expect(Array(r.rgba[0..<4]) == changed.tint && r.stats.shadeCacheMisses == 1, "same-id-new-content")
            try r.clear(); try r.draw(vertex(0,0),vertex(4,0),vertex(0,4),material: changed,shade: 0.5)
            try expect(r.rgba[0] == 5 && r.rgba[1] == 105 && r.stats.shadeCacheMisses == 1, "new-shade")
        }
        try test("large-textures-shade-directly-and-cache-eviction-is-bounded") {
            let large = SnowMaterial(id: 99,tint: [100,40,0,255],
                texture: try SnowTexture(width: 65,height: 65,rgba: [UInt8](repeating: 255,count: 65*65*4)))
            let r = try SnowRenderer(width: 4,height: 4)
            try r.clear(); try r.draw(vertex(0,0),vertex(4,0),vertex(0,4),material: large,shade: 0.5)
            try expect(r.stats.preparedTexels == 0 && r.rgba[0] == 50 && r.rgba[1] == 20, "large-direct")
            for i in 0...130 {
                try r.clear(); try r.draw(vertex(0,0),vertex(4,0),vertex(0,4),material: red,shade: Double(i)/200)
            }
            try expect(r.shadingBytes == 128*4, "bounded-entries")
            try r.clear(); try r.draw(vertex(0,0),vertex(4,0),vertex(0,4),material: red,shade: 0)
            try expect(r.stats.shadeCacheMisses == 1 && r.rgba[0] == 0, "evicted-recomputed")
        }
        let squaredError = zip(reference,actual.rgba).reduce(0.0) { sum,pair in
            let d = Double(pair.0)-Double(pair.1); return sum+d*d
        }
        let mse = squaredError/Double(reference.count)
        try SnowImages.png(reference,width: 32,height: 32,url: output.appendingPathComponent("reference.png"))
        try SnowImages.png(actual.rgba,width: 32,height: 32,url: output.appendingPathComponent("actual.png"))
        let comparison: [String: Any] = ["reference": "independently hand-derived rectangle/depth pixel predicates",
            "pixels": 1024,"differentChannels": zip(reference,actual.rgba).filter { $0.0 != $0.1 }.count,
            "mse": mse,"psnrDB": mse == 0 ? "infinity (exact match)" : String(10*log10(65025/mse)),
            "scope": "primitive fixture, not AAA picture fidelity"]
        try JSONSerialization.data(withJSONObject: comparison,options: [.prettyPrinted,.sortedKeys])
            .write(to: output.appendingPathComponent("image-comparison.json"))
        return ["status": "OWNED_NUMERICAL_AND_CPU_RENDERER_CHECKS_PASSED_NOT_GAME_COMPATIBILITY",
            "checkCount": checks.count,"checks": checks,"phoneUsed": false,"AAAQualified": false,
            "fps120Qualified": false,"thermalQualified": false,"renderer": "CPU software"]
    }
}
