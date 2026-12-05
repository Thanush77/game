// Mac check tool for the SAME Metal renderer the iPhone uses.
//   cells_mac PACKAGE.jsnw eval-poses.json OUT.rgb      render the evaluation views (game camera, 320x200) as RGB
//   cells_mac bench PACKAGE.jsnw eval-poses.json        GPU time per frame along the recorded path at phone-size frames
import Foundation
import Metal

let args = CommandLine.arguments
guard args.count == 4, let device = MTLCreateSystemDefaultDevice() ?? MTLCopyAllDevices().first else { print("usage: cells_mac PACKAGE POSES OUT | cells_mac bench PACKAGE POSES"); exit(2) }
do {
    let bench = args[1] == "bench"
    let pack = try Pack(url: URL(fileURLWithPath: args[bench ? 2 : 1])); let poses = try EvalPoses(url: URL(fileURLWithPath: args[bench ? 3 : 2]))
    let renderer = try CellRenderer(device: device, pack: pack)
    if bench {
        var rows: [[String: Any]] = []
        for (w, h, cells) in [(2868, 1320, 6), (2868, 1320, 4), (2868, 1320, 1), (1434, 660, 6)] {
            renderer.cellCount = cells; var times: [Double] = []
            for pass in 0..<2 {                                   // first pass loads the cells, second pass is timed
                for i in stride(from: 0, to: min(poses.path.count, 600), by: 2) {
                    let t = try renderer.timeFrame(camera: poses.camera(poses.path[i]), width: w, height: h, verticalFOVDegrees: 60); if pass == 1 { times.append(t) }
                }
            }
            times.sort(); let mean = times.reduce(0, +) / Double(times.count) * 1000
            rows.append(["width": w, "height": h, "cells": cells, "frames": times.count, "gpuMsMean": mean, "gpuMsP95": times[times.count * 95 / 100] * 1000, "gpuMsMax": times.last! * 1000])
        }
        let out: [String: Any] = ["device": device.name, "cellsInPackage": pack.cells.count, "triangles": pack.triangles, "runs": rows]
        print(String(data: try JSONSerialization.data(withJSONObject: out, options: [.prettyPrinted, .sortedKeys]), encoding: .utf8)!)
    } else {
        var out = Data(); let started = Date()
        var things: ThingRenderer?                                  // moving things, when the poses file names the game's files
        if let c = poses.content, let n = poses.normals {
            let table = try Data(contentsOf: URL(fileURLWithPath: n)).withUnsafeBytes { Array($0.bindMemory(to: Float.self)) }
            let files = try PakFiles(urls: ["pak0.pak", "pak1.pak"].map { URL(fileURLWithPath: c).appendingPathComponent($0) })
            things = try ThingRenderer(device: device, files: files, normals: table)
            renderer.boxSource = { name in files.read(name).flatMap { GodsEye.boxData($0) } }        // health and ammunition boxes
        }
        for p in poses.poses {
            out.append(contentsOf: try poses.capture(renderer, p, things: things))
        }
        try out.write(to: URL(fileURLWithPath: args[3]))
        print("device \(device.name); cells \(pack.cells.count); triangles \(pack.triangles); views \(poses.poses.count); seconds \(Date().timeIntervalSince(started))")
    }
} catch { print("ERROR \(error)"); exit(1) }
