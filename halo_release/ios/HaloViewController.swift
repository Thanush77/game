//  HaloViewController.swift
//  Minimal player: full-screen video layer + on-screen control pad.
//  The phone does display and input. Nothing else.

import UIKit
import AVFoundation

final class HaloViewController: UIViewController {
    private let host: String
    private let port: UInt16
    private let codec: HaloVideoDecoder.Codec

    private let videoLayer = AVSampleBufferDisplayLayer()
    private let reassembler = HaloReassembler()
    private var decoder: HaloVideoDecoder!
    private var conn: HaloConnection!
    private let hud = UILabel()
    private var lastLost = 0

    init(host: String, port: UInt16, codec: HaloVideoDecoder.Codec = .hevc) {
        self.host = host; self.port = port; self.codec = codec
        super.init(nibName: nil, bundle: nil)
    }
    required init?(coder: NSCoder) { fatalError() }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        videoLayer.frame = view.bounds
        videoLayer.videoGravity = .resizeAspect
        view.layer.addSublayer(videoLayer)

        hud.font = .monospacedSystemFont(ofSize: 11, weight: .regular)
        hud.textColor = .green
        hud.numberOfLines = 3
        hud.frame = CGRect(x: 14, y: 50, width: 320, height: 48)
        view.addSubview(hud)

        decoder = HaloVideoDecoder(codec: codec, layer: videoLayer)
        decoder.onNeedsRefresh = { [weak self] in self?.conn.requestIntraRefresh() }

        conn = HaloConnection(host: host, port: port)
        conn.onVideo = { [weak self] d in
            guard let self else { return }
            guard let done = self.reassembler.add(d) else { return }
            // A dropped frame breaks the decoder's reference chain: ask for a
            // refresh instead of showing corruption until the next GOP.
            if self.reassembler.framesLost > self.lastLost {
                self.lastLost = self.reassembler.framesLost
                self.conn.requestIntraRefresh()
            }
            let latency = Double(DispatchTime.now().uptimeNanoseconds &- done.captureNs) / 1e6
            DispatchQueue.main.async {
                self.decoder.submit(done.data)
                self.hud.text = String(format: "e2e %.1f ms  frames %d  lost %d",
                                       latency, self.reassembler.framesOK,
                                       self.reassembler.framesLost)
            }
        }
        conn.start()

        let pan = UIPanGestureRecognizer(target: self, action: #selector(onPan))
        view.addGestureRecognizer(pan)
        let tap = UITapGestureRecognizer(target: self, action: #selector(onTap))
        view.addGestureRecognizer(tap)
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        videoLayer.frame = view.bounds
    }

    @objc private func onPan(_ g: UIPanGestureRecognizer) {
        let t = g.translation(in: view)
        let nx = Int16(max(-32767, min(32767, t.x / view.bounds.width * 2 * 32767)))
        let ny = Int16(max(-32767, min(32767, t.y / view.bounds.height * 2 * 32767)))
        conn.inputState.lx = g.state == .ended ? 0 : nx
        conn.inputState.ly = g.state == .ended ? 0 : ny
    }

    @objc private func onTap() {
        conn.inputState.buttons |= 1
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) {
            self.conn.inputState.buttons &= ~1
        }
    }

    deinit { conn?.stop() }
}
