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
    private let inputLock=NSLock()
    private var state=InputState()
    private var stopped=false
    private var activated=false
    private var lastRefresh:UInt64=0

    var onVideo: ((Data) -> Void)?
    var onStats: ((Double) -> Void)?        // input round-trip, ms
    var onEnd: (() -> Void)?
    var inputState:InputState {
        get { inputLock.lock();defer { inputLock.unlock() };return state }
        set { inputLock.lock();state=newValue;inputLock.unlock() }
    }
    private(set) var started = false

    init(host: String, port: UInt16) {
        let params = NWParameters.udp
        params.serviceClass = .responsiveData          // ask the OS to prioritise
        conn = NWConnection(host: NWEndpoint.Host(host),
                            port: NWEndpoint.Port(rawValue: port)!,
                            using: params)
    }

    func start(inputHz: Double = 250) {
        guard inputHz.isFinite,(1...250).contains(inputHz) else { onEnd?();return }
        queue.async {
            guard !self.activated,!self.stopped else { return }
            self.activated=true
            self.conn.stateUpdateHandler = { [weak self] st in
                guard let self,!self.stopped else { return }
                switch st {
                case .ready:
                    self.conn.send(content:haloControl(Halo.cHello),completion:.idempotent)
                    self.receive();self.startInput(hz:inputHz)
                case .failed,.cancelled:self.finish(notify:true)
                default:break
                }
            }
            self.conn.start(queue:self.queue)
        }
    }

    func stop() {
        queue.async { self.finish(notify:false) }
    }
    private func finish(notify:Bool) {
        guard !stopped else { return };stopped=true;started=false
        inputState=InputState();inputTimer?.cancel();inputTimer=nil
        conn.stateUpdateHandler=nil;conn.cancel()
        if notify { onEnd?() }
    }

    func requestIntraRefresh() {
        queue.async {
            let now=DispatchTime.now().uptimeNanoseconds
            guard self.activated,!self.stopped,now &- self.lastRefresh>=100_000_000 else { return }
            self.lastRefresh=now
            self.conn.send(content:haloControl(Halo.cIntraReq),completion:.idempotent)
        }
    }

    private func receive() {
        conn.receiveMessage { [weak self] data, _, _, err in
            guard let self,!self.stopped else { return }
            if let d = data, !d.isEmpty { self.handle(d) }
            if err == nil { self.receive() } else { self.finish(notify:true) }
        }
    }

    func handle(_ d: Data) {
        switch haloPacketType(d) {
        case Halo.tVideo, Halo.tFEC:
            started = true
            onVideo?(d)
        case Halo.tCtrl:
            let sub = d[d.startIndex + 2]
            if sub == Halo.cBye { finish(notify:true) }
            if sub == Halo.cStats, d.count >= 16 {
                var ns: UInt64 = 0
                for i in 8..<16 { ns = (ns << 8) | UInt64(d[d.startIndex + i]) }
                let now=DispatchTime.now().uptimeNanoseconds
                if ns<=now { onStats?(Double(now-ns)/1e6) }
            }
        default: break
        }
    }

    private func startInput(hz: Double) {
        inputTimer?.cancel()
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
    deinit { inputTimer?.cancel();conn.cancel() }
}
