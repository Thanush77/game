"""The loader of Playback.swift by itself on this Mac (real pictures of one ring pack and one road pack): the old way against the new one, the same pieces?   load_bench.py"""
import re, subprocess, json, glob, os
from pathlib import Path
here = Path(__file__).resolve().parent; s = (here.parent / 'Sources/Playback.swift').read_text()
def cut(a, b): i = s.index(a); return s[i:s.index(b, i)]
body = cut('    private func picture(_ u: URL) -> MTLTexture? {', '    /// NAME.m: "CUT1"'); reuse = cut('    private func reuse(_ old: [Held]) {', '    /// Between which two of')
types = ''.join(re.search(r'^    struct %s .*\n' % n, s, re.M).group(0) for n in ('View', 'Part', 'Held', 'CarMesh'))
url = 'https://github.com/Thanush77/game.git'
for b in ('saltline-ringp-2412245-0', 'saltline-ringp-2412245-9'): subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', b, url, '/tmp/' + b], check=True)
main = '''import Foundation
import Metal
import simd
import QuartzCore
enum LaunchArgs { static let all: [String] = CommandLine.arguments }
final class Playback {
''' + types + '''
    let device: MTLDevice; private let lock = NSLock(), readyLock = NSLock(); private var ready1: MTLResidencySet?; private var pool: [String: [MTLTexture]] = [:], tagAt: [String: [(set: Int, from: Int, count: Int)]] = [:], tagSets: [Data] = [], tagsMissing = 0, speed: Float = 20, litLive = true, roomFound = 0, grow: Float = 0.75
    init(_ d: MTLDevice) { device = d; let r = MTLResidencySetDescriptor(); ready1 = try? d.makeResidencySet(descriptor: r) }
''' + body + reuse + '''
    func run(_ dir: String) {
        let f = URL(fileURLWithPath: dir), j = try! JSONSerialization.jsonObject(with: Data(contentsOf: f.appendingPathComponent("index.json"))) as! [String: Any], z = SIMD3<Float>(0, 0, 0); var list: [(View, (Int, Int))] = []
        for x in j["views"] as! [[String: Any]] { let n = x["name"] as! String, a = (x["front"] as! NSNumber).intValue, b = (x["back"] as! NSNumber).intValue; let sz = (x["size"] as? [NSNumber]) ?? (j["size"] as! [NSNumber]); list.append((View(name: n, s: 0, pos: z, right: z, up: z, forward: z, front: a, edge: 0, back: b), (sz[0].intValue, sz[1].intValue)))
            if tagSets.isEmpty { tagSets.append(Data((0..<(1 << 20)).map { k in UInt8([0, 0, 0, 1, 1, 2, 0, 3][(k &* 2654435761 >> 7) & 7]) })) }; tagAt[n] = [(set: 0, from: (n.count * 977) % 4096, count: a + b)] }
        for way in ["old", "new"] {
            var wall: Double = 0, cpu: Double = 0, done = 0, before: [Held] = []
            for lap in 0..<6 { var now: [Held] = []; for (v, sz) in list { autoreleasepool {
                let t0 = CACurrentMediaTime(), c0 = Playback.spent(); var g: Held?
                if way == "new" { g = sortedPicture(f, v, sz, soft: true, nearFirst: true) }
                else if let p = picture(f.appendingPathComponent(v.name + ".astc")), let q = try? Data(contentsOf: f.appendingPathComponent(v.name + ".q")), let buf = q.withUnsafeBytes({ (raw: UnsafeRawBufferPointer) -> MTLBuffer? in device.makeBuffer(bytes: raw.baseAddress!, length: q.count, options: .storageModeShared) }), let b = picture(f.appendingPathComponent(v.name + "-b.astc")), let a = arrange(buf, v, sz, soft: true, nearFirst: true) { g = Held(picture: p, behind: b, pieces: a.0, file: nil, parts: a.1, starts: a.2, front: v.front, back: v.back, bytes: 0) }
                guard let h = g else { print("NOT READ", v.name); return }; announce(h); now.append(h); if lap > 0 { wall += CACurrentMediaTime() - t0; cpu += Playback.spent() - c0; done += 1 } } }
                reuse(before); before = now }
            print("\\(dir.suffix(28)) \\(way)\\(oldLoad ? " (-old-load)" : ""): \\(done) pictures, CPU \\(cpu / Double(max(done, 1))) ms each, wall \\(wall * 1000 / Double(max(done, 1))) ms; \\(loadSays)")
        }
    }
}
let p = Playback(MTLCreateSystemDefaultDevice()!); for d in CommandLine.arguments.dropFirst() where !d.hasPrefix("-") { p.run(d) }
'''
Path('/tmp/lb').mkdir(exist_ok=True); Path('/tmp/lb/main.swift').write_text(main.replace('private func', 'func'))
r = subprocess.run(['xcrun', '-sdk', 'macosx', 'swiftc', '-O', '-swift-version', '5', '/tmp/lb/main.swift', '-o', '/tmp/lb/b'], capture_output=True, text=True); print('\n'.join(l for l in r.stderr.split('\n') if 'error' in l)[:4000])
dirs = [os.path.dirname(f) for b in ('saltline-ringp-2412245-0', 'saltline-ringp-2412245-9') for f in glob.glob('/tmp/%s/**/index.json' % b, recursive=True)]
for a in ([], ['-old-load'], ['-check-load']): r = subprocess.run(['/tmp/lb/b', *dirs, *a], capture_output=True, text=True); print(' '.join(a), r.stdout[-5000:], r.stderr[-800:])
