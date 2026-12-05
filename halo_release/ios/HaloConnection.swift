//  HaloConnection.swift
//  UDP transport over Network.framework.
//
//  Why UDP and not TCP: a lost frame in an interactive stream must be *skipped*,
//  not retransmitted. TCP would hold every later frame behind the missing byte
//  (head-of-line blocking) and the picture would freeze and then fast-forward —
//  the single worst artefact in game streaming. We drop and refresh instead.

import Foundation
import Network

final class HaloConnection {
    private let conn: NWConnection
    private let queue = DispatchQueue(label: "halo.net", qos: .userInteractive)
    private var inputTimer: DispatchSourceTimer?
    private var seq: UInt32 = 0

    var onVideo: ((Data) -> Void)?
    var onStats: ((Double) -> Void)?        // input round-trip, ms
    var onEnd: (() -> Void)?
    var inputState = InputState()
    private(set) var started = false

    init(host: String, port: UInt16) {
        let params = NWParameters.udp
        params.serviceClass = .responsiveData          // ask the OS to prioritise
        conn = NWConnection(host: NWEndpoint.Host(host),
                            port: NWEndpoint.Port(rawValue: port)!,
                            using: params)
    }

    func start(inputHz: Double = 250) {
        conn.stateUpdateHandler = { [weak self] st in
            guard let self else { return }
            if case .ready = st {
                self.conn.send(content: haloControl(Halo.cHello),
                               completion: .idempotent)
                self.receive()
                self.startInput(hz: inputHz)
            }
        }
        conn.start(queue: queue)
    }

    func stop() {
        inputTimer?.cancel(); inputTimer = nil
        conn.cancel()
    }

    func requestIntraRefresh() {
        conn.send(content: haloControl(Halo.cIntraReq), completion: .idempotent)
    }

    private func receive() {
        conn.receiveMessage { [weak self] data, _, _, err in
            guard let self else { return }
            if let d = data, !d.isEmpty { self.handle(d) }
            if err == nil { self.receive() } else { self.onEnd?() }
        }
    }

    private func handle(_ d: Data) {
        switch haloPacketType(d) {
        case Halo.tVideo:
            started = true
            onVideo?(d)
        case Halo.tCtrl:
            let sub = d[d.startIndex + 2]
            if sub == Halo.cBye { onEnd?() }
            if sub == Halo.cStats, d.count >= 16 {
                var ns: UInt64 = 0
                for i in 8..<16 { ns = (ns << 8) | UInt64(d[d.startIndex + i]) }
                onStats?(Double(DispatchTime.now().uptimeNanoseconds &- ns) / 1e6)
            }
        default: break
        }
    }

    private func startInput(hz: Double) {
        let t = DispatchSource.makeTimerSource(queue: queue)
        t.schedule(deadline: .now(), repeating: 1.0 / hz, leeway: .microseconds(200))
        t.setEventHandler { [weak self] in
            guard let self, self.started else { return }   // no input before frame 1
            self.seq &+= 1
            let pkt = self.inputState.encode(seq: self.seq,
                                             clientNs: DispatchTime.now().uptimeNanoseconds)
            self.conn.send(content: pkt, completion: .idempotent)
        }
        t.resume()
        inputTimer = t
    }
}
