import SwiftUI
import Network
import Security
import CryptoKit
import VideoToolbox
import AVFoundation
import GameController
import RuntimeCore

private struct ArenaStreamConfig: Decodable {
    let host: String, port: UInt16, certificateSHA256: String, token: String
    static func load() throws -> Self {
        let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("HallowLab/stream-config.json")
        let data = try Data(contentsOf: url)
        guard data.count <= 4096 else { throw HallowStreamFailure.invalidMessage }
        let value = try JSONDecoder().decode(Self.self, from: data)
        guard !value.host.isEmpty, value.host.utf8.count <= 253, value.port > 0,
              value.certificateSHA256.utf8.count == 64, value.token.utf8.count == 64 else { throw HallowStreamFailure.invalidMessage }
        return value
    }
}
private final class DecodeContext {
    let message: HallowStreamMessage
    init(_ message: HallowStreamMessage) { self.message = message }
}

/// Thin client: networking, input, VideoToolbox decode, presentation and audio.
/// No game simulation, game asset loading or scene rendering occurs here.
@MainActor final class HallowArenaStreamClient: ObservableObject {
    @Published private(set) var status = "Connecting to streaming experiment…"
    @Published private(set) var finished = false
    @Published private(set) var decodedFrames = 0
    @Published private(set) var paused = false
    @Published private(set) var connected = false
    let layer = AVSampleBufferDisplayLayer()
    private let id = UUID().uuidString
    private let validation: Bool
    private let phase3 = ProcessInfo.processInfo.arguments.contains("--halo-phase3-stream")
    private let baselineInput = ProcessInfo.processInfo.arguments.contains("--halo-baseline-input")
    private var pacer = HaloInputPacer(), inputPolls: UInt64 = 0
    private var inputPackets = 0, witnessChecked = 0, witnessMismatches = 0
    private var connection: NWConnection?
    private var parser = HallowStreamFramer()
    private var queuedMessages: [HallowStreamMessage] = []
    private var receiving = false, receivedEOF = false
    private var deadline: Task<Void, Never>?
    private var timer: Timer?
    private var input = ArenaInput(), inputSequence: UInt64 = 0, lastFrame: UInt64 = 0, lastAck: UInt64 = 0
    private var decoder: VTDecompressionSession?, format: CMVideoFormatDescription?
    private var sps = Data(), pps = Data()
    private var pendingDecodes = 0, enqueued = 0, rejected = 0, bytesReceived = 0, touchEvents = 0
    private var hardwareDecoder = false, pinVerified = false
    private var echoTimes: [Double] = [], samples: [[String: Any]] = []
    private var firstDecode: Double?, started = ProcessInfo.processInfo.systemUptime
    private var lastReport = 0.0
    private var networkInterface = "unknown"
    private var networkPathStatus = "unknown", networkPathReason = "unknown", connectionError = "none"
    private let audioEngine = AVAudioEngine(), audioPlayer = AVAudioPlayerNode()
    private var audioFormat: AVAudioFormat?, audioPending = 0, audioScheduled = 0, audioCompleted = 0
    private var finalReason: String?
    private var failureStage = "none", failureCode: Int32 = 0
    init(validation: Bool = false) { self.validation = validation; layer.videoGravity = .resizeAspect }
    func connect() {
        guard connection == nil else { return }
        deadline = Task { [weak self] in
            do { try await Task.sleep(nanoseconds: 45_000_000_000) } catch { return }
            self?.stop("connection-or-session-deadline")
        }
        do {
            let config = try ArenaStreamConfig.load()
            let tls = NWProtocolTLS.Options()
            sec_protocol_options_set_min_tls_protocol_version(tls.securityProtocolOptions, .TLSv12)
            sec_protocol_options_set_tls_server_name(tls.securityProtocolOptions, config.host)
            sec_protocol_options_set_verify_block(tls.securityProtocolOptions, { [weak self] _, trust, complete in
                let trust = sec_trust_copy_ref(trust).takeRetainedValue()
                guard let certificate = SecTrustGetCertificateAtIndex(trust, 0) else { complete(false); return }
                let bytes = SecCertificateCopyData(certificate) as Data
                let actual = SHA256.hash(data: bytes).map { String(format: "%02x", $0) }.joined()
                guard actual == config.certificateSHA256 else { complete(false); return }
                SecTrustSetPolicies(trust, SecPolicyCreateSSL(true, config.host as CFString))
                SecTrustSetAnchorCertificates(trust, [certificate] as CFArray)
                SecTrustSetAnchorCertificatesOnly(trust, true)
                let valid = SecTrustEvaluateWithError(trust, nil)
                Task { @MainActor in self?.pinVerified = valid }
                complete(valid)
            }, .global(qos: .userInitiated))
            let parameters = NWParameters(tls: tls, tcp: NWProtocolTCP.Options())
            guard let port = NWEndpoint.Port(rawValue: config.port) else { throw HallowStreamFailure.invalidMessage }
            let connection = NWConnection(host: NWEndpoint.Host(config.host), port: port, using: parameters)
            self.connection = connection
            connection.pathUpdateHandler = { [weak self] path in Task { @MainActor in
                self?.networkInterface = path.usesInterfaceType(.wifi) ? "Wi-Fi" : path.usesInterfaceType(.wiredEthernet) ? "wired" : path.usesInterfaceType(.cellular) ? "cellular" : "other"
                self?.networkPathStatus = String(describing: path.status)
                self?.networkPathReason = String(describing: path.unsatisfiedReason)
                self?.report("network-path-updated")
            } }
            connection.stateUpdateHandler = { [weak self] state in Task { @MainActor in
                guard let self, !self.finished else { return }
                switch state {
                case .ready:
                    self.connected = true
                    self.started = ProcessInfo.processInfo.systemUptime
                    self.status = "TLS connected; awaiting encoded game frames."
                    var hello = HallowStreamMessage(kind: .hello); hello.token = config.token
                    self.send(hello); self.receive(); self.startInputs()
                case .failed(let error): self.connectionError = Self.safeError(error); self.stop("connection-failed")
                case .waiting(let error):
                    self.connectionError = Self.safeError(error)
                    self.status = "Waiting for network access: \(self.connectionError)"
                    self.report("connection-waiting")
                default: break
                }
            } }
            connection.start(queue: .main)
            report("connecting")
        } catch { stop("stream-configuration-unavailable") }
    }
    private static func safeError(_ error: NWError) -> String {
        switch error {
        case .posix(let code): return "POSIX \(code.rawValue)"
        case .dns(let code): return "DNS \(code)"
        case .tls(let code): return "TLS \(code)"
        @unknown default: return "unknown network error"
        }
    }
    func steer(x: Double, y: Double, released: Bool = false) {
        guard !finished, !paused else { return }
        input = released ? .init() : .init(x: Int(min(1, max(-1, x)) * 1000), y: Int(min(1, max(-1, y)) * 1000))
        if !released { touchEvents += 1 }
    }
    func setPaused(_ value: Bool) {
        guard connected, !finished, paused != value else { return }
        paused = value; input = .init(); inputSequence += 1
        var message = HallowStreamMessage(kind: value ? .pause : .resume)
        message.sequence = inputSequence; message.sentAt = ProcessInfo.processInfo.systemUptime
        send(message)
    }
    private func startInputs() {
        let timer = Timer(timeInterval: 1.0 / 30, repeats: true) { [weak self] _ in Task { @MainActor in self?.sendInput() } }
        self.timer = timer; RunLoop.main.add(timer, forMode: .common)
    }
    private func sendInput() {
        guard !finished else { return }
        if ProcessInfo.processInfo.thermalState.rawValue >= 2 { stop("thermal-stop"); return }
        inputPolls += 1
        var axes = input
        if paused { axes = .init() }
        else if let pad = GCController.controllers().first?.extendedGamepad {
            axes = .init(x: Int(pad.leftThumbstick.xAxis.value * 1000), y: -Int(pad.leftThumbstick.yAxis.value * 1000))
        } else if validation {
            if phase3 {
                let t = ProcessInfo.processInfo.systemUptime - started
                axes = t < 5 || (t >= 15 && t < 20) || t >= 35 ? .init() : .init(x: t < 20 ? 900 : -900, y: t < 25 ? 700 : -700)
            } else { axes = .init(x: inputPolls % 180 < 90 ? 900 : -900, y: inputPolls % 240 < 120 ? 700 : -700) }
        }
        let now = ProcessInfo.processInfo.systemUptime
        if !phase3 || baselineInput || pacer.shouldSend(x: axes.x, y: axes.y, now: now) {
            inputSequence += 1; inputPackets += 1
            var message = HallowStreamMessage(kind: .input)
            message.sequence = inputSequence; message.sentAt = now; message.x = axes.x; message.y = axes.y
            send(message)
        }
        let elapsed = ProcessInfo.processInfo.systemUptime - started
        if elapsed - lastReport >= 2 {
            samples.append(["seconds": elapsed, "footprintBytes": HostMetrics.sample().physicalFootprintBytes ?? 0,
                            "thermal": HostMetrics.sample().thermalState, "decoded": decodedFrames])
            lastReport = elapsed; report("streaming")
        }
        if elapsed >= 40 { stop("client-deadline") }
    }
    private func send(_ message: HallowStreamMessage) {
        guard let packet = try? HallowStreamFramer.encode(message) else { stop("invalid-outgoing-message"); return }
        connection?.send(content: packet, completion: .contentProcessed { [weak self] error in
            if error != nil { Task { @MainActor in self?.stop("send-failed") } }
        })
    }
    private func receive() {
        guard !receiving, !receivedEOF, !finished, queuedMessages.isEmpty, pendingDecodes < 3 else { return }
        receiving = true
        connection?.receive(minimumIncompleteLength: 1, maximumLength: 65_536) { [weak self] data, _, complete, error in Task { @MainActor in
            guard let self, !self.finished else { return }
            self.receiving = false
            do {
                if let data {
                    self.bytesReceived += data.count
                    self.queuedMessages.append(contentsOf: try self.parser.receive(data))
                    guard self.queuedMessages.count <= 256,
                          self.queuedMessages.reduce(0, { $0 + $1.data.count }) <= 6_000_000 else { throw HallowStreamFailure.invalidMessage }
                }
                self.receivedEOF = error != nil || complete
                try self.drainMessages()
            } catch { self.stop("invalid-stream-or-decoder-failure") }
        } }
    }
    private func drainMessages() throws {
        // Keep compressed reference frames in order. TCP receive pauses while
        // the hardware decoder is full instead of failing on a network burst.
        while !finished, let message = queuedMessages.first {
            if message.kind == .frame, pendingDecodes >= 3 { break }
            if message.kind == .bye, pendingDecodes > 0 { break }
            queuedMessages.removeFirst()
            switch message.kind {
            case .frame: try decode(message)
            case .audio: playAudio(message.data)
            case .bye: stop("server-session-complete")
            default: throw HallowStreamFailure.invalidMessage
            }
        }
        if receivedEOF, queuedMessages.isEmpty, pendingDecodes == 0, !finished { stop("connection-closed") }
        receive()
    }
    private func decode(_ message: HallowStreamMessage) throws {
        guard message.sequence > lastFrame, pendingDecodes < 4 else { throw HallowStreamFailure.invalidMessage }
        lastFrame = message.sequence
        if format == nil || sps != message.sps || pps != message.pps {
            guard decoder == nil, !message.sps.isEmpty, !message.pps.isEmpty else { throw HallowStreamFailure.invalidMessage }
            sps = message.sps; pps = message.pps
            let result = sps.withUnsafeBytes { a in pps.withUnsafeBytes { b in
                let pointers = [a.bindMemory(to: UInt8.self).baseAddress!, b.bindMemory(to: UInt8.self).baseAddress!]
                let sizes = [sps.count, pps.count]
                return CMVideoFormatDescriptionCreateFromH264ParameterSets(allocator: nil, parameterSetCount: 2,
                    parameterSetPointers: pointers, parameterSetSizes: sizes, nalUnitHeaderLength: 4, formatDescriptionOut: &format)
            } }
            guard result == noErr, let format else { throw HallowStreamFailure.invalidMessage }
            var callback = VTDecompressionOutputCallbackRecord(decompressionOutputCallback: { ref, frameRef, status, _, pixel, _, _ in
                guard let ref, let frameRef else { return }
                let client = Unmanaged<HallowArenaStreamClient>.fromOpaque(ref).takeUnretainedValue()
                let context = Unmanaged<DecodeContext>.fromOpaque(frameRef).takeRetainedValue()
                Task { @MainActor in client.decoded(pixel, status: status, message: context.message) }
            }, decompressionOutputRefCon: Unmanaged.passUnretained(self).toOpaque())
            let status = VTDecompressionSessionCreate(allocator: nil, formatDescription: format,
                decoderSpecification: [kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder: true] as CFDictionary,
                imageBufferAttributes: [kCVPixelBufferPixelFormatTypeKey: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
                    kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary,
                outputCallback: &callback, decompressionSessionOut: &decoder)
            guard status == noErr, let decoder else { throw HallowStreamFailure.invalidMessage }
            var raw: Unmanaged<CFTypeRef>?
            let property = withUnsafeMutablePointer(to: &raw) {
                VTSessionCopyProperty(decoder, key: kVTDecompressionPropertyKey_UsingHardwareAcceleratedVideoDecoder,
                                      allocator: nil, valueOut: UnsafeMutableRawPointer($0))
            }
            hardwareDecoder = property == noErr && (raw?.takeRetainedValue() as? NSNumber)?.boolValue == true
            guard hardwareDecoder else { throw HallowStreamFailure.invalidMessage }
        }
        var block: CMBlockBuffer?
        guard CMBlockBufferCreateWithMemoryBlock(allocator: nil, memoryBlock: nil, blockLength: message.data.count, blockAllocator: nil,
            customBlockSource: nil, offsetToData: 0, dataLength: message.data.count, flags: 0, blockBufferOut: &block) == noErr,
            let block else { throw HallowStreamFailure.invalidMessage }
        let copied = message.data.withUnsafeBytes { CMBlockBufferReplaceDataBytes(with: $0.baseAddress!, blockBuffer: block, offsetIntoDestination: 0, dataLength: $0.count) }
        var timing = CMSampleTimingInfo(duration: .invalid, presentationTimeStamp: CMTime(seconds: message.pts, preferredTimescale: 60_000), decodeTimeStamp: .invalid)
        var size = message.data.count, sample: CMSampleBuffer?
        guard copied == noErr, CMSampleBufferCreateReady(allocator: nil, dataBuffer: block, formatDescription: format, sampleCount: 1,
            sampleTimingEntryCount: 1, sampleTimingArray: &timing, sampleSizeEntryCount: 1, sampleSizeArray: &size, sampleBufferOut: &sample) == noErr,
            let sample, let decoder else { throw HallowStreamFailure.invalidMessage }
        let context = Unmanaged.passRetained(DecodeContext(message)).toOpaque(); pendingDecodes += 1
        let result = VTDecompressionSessionDecodeFrame(decoder, sampleBuffer: sample, flags: [._EnableAsynchronousDecompression], frameRefcon: context, infoFlagsOut: nil)
        if result != noErr { Unmanaged<DecodeContext>.fromOpaque(context).release(); pendingDecodes -= 1; throw HallowStreamFailure.invalidMessage }
    }
    private func decoded(_ pixel: CVPixelBuffer?, status: OSStatus, message: HallowStreamMessage) {
        pendingDecodes = max(0, pendingDecodes - 1)
        guard status == noErr, let pixel else { rejected += 1; failureCode = status; failureStage = "hardware-decode-callback"; stop("decode-failed"); return }
        decodedFrames += 1
        if phase3 {
            var stamp: HaloPixelWitness.Stamp?
            if CVPixelBufferGetPlaneCount(pixel) > 0, CVPixelBufferLockBaseAddress(pixel, .readOnly) == kCVReturnSuccess {
                if let base = CVPixelBufferGetBaseAddressOfPlane(pixel, 0) {
                    let stride = CVPixelBufferGetBytesPerRowOfPlane(pixel, 0)
                    stamp = HaloPixelWitness.decode(width: CVPixelBufferGetWidthOfPlane(pixel, 0), height: CVPixelBufferGetHeightOfPlane(pixel, 0)) {
                        x,y in base.load(fromByteOffset: y*stride+x, as: UInt8.self)
                    }
                }
                CVPixelBufferUnlockBaseAddress(pixel, .readOnly)
            }
            witnessChecked += 1
            if stamp?.frame != UInt16(truncatingIfNeeded: message.sequence) || stamp?.input != UInt16(truncatingIfNeeded: message.inputSequence) {
                witnessMismatches += 1; stop("pixel-witness-mismatch"); return
            }
        }
        let now = ProcessInfo.processInfo.systemUptime
        if firstDecode == nil { firstDecode = now; self.status = "Receiving game video · hardware decode" }
        if message.inputSequence > lastAck, message.sentAt > 0, now >= message.sentAt, now - message.sentAt < 10 {
            echoTimes.append((now - message.sentAt) * 1000); lastAck = message.inputSequence
        }
        guard !finished else { report(finalReason ?? "finished"); return }
        var format: CMVideoFormatDescription?, sample: CMSampleBuffer?
        var timing = CMSampleTimingInfo(duration: .invalid, presentationTimeStamp: CMTime(seconds: message.pts, preferredTimescale: 60_000), decodeTimeStamp: .invalid)
        let formatStatus = CMVideoFormatDescriptionCreateForImageBuffer(allocator: nil, imageBuffer: pixel, formatDescriptionOut: &format)
        guard formatStatus == noErr, let format else { failureCode = formatStatus; failureStage = "display-format"; stop("display-sample-failed"); return }
        let sampleStatus = CMSampleBufferCreateReadyWithImageBuffer(allocator: nil, imageBuffer: pixel, formatDescription: format,
                  sampleTiming: &timing, sampleBufferOut: &sample)
        guard sampleStatus == noErr, let sample else { failureCode = sampleStatus; failureStage = "display-sample"; stop("display-sample-failed"); return }
        if let attachments = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: true), CFArrayGetCount(attachments) > 0 {
            let dictionary = unsafeBitCast(CFArrayGetValueAtIndex(attachments, 0), to: CFMutableDictionary.self)
            CFDictionarySetValue(dictionary, Unmanaged.passUnretained(kCMSampleAttachmentKey_DisplayImmediately).toOpaque(), Unmanaged.passUnretained(kCFBooleanTrue).toOpaque())
        }
        // Bootstrap the real-time renderer with one frame. Thereafter bound
        // presentation by its readiness; dropping decoded frames is safe.
        if enqueued == 0 || layer.sampleBufferRenderer.isReadyForMoreMediaData { layer.sampleBufferRenderer.enqueue(sample); enqueued += 1 }
        if layer.sampleBufferRenderer.status == .failed { failureStage = "display-renderer"; failureCode = Int32(clamping: (layer.sampleBufferRenderer.error as NSError?)?.code ?? 0); stop("display-renderer-failed"); return }
        do { try drainMessages() } catch { stop("invalid-stream-or-decoder-failure") }
    }
    private func playAudio(_ data: Data) {
        guard audioPending < 4, data.count <= 15_360 else { return }
        do {
            if audioFormat == nil {
                try AVAudioSession.sharedInstance().setCategory(.ambient, options: [.mixWithOthers])
                let format = AVAudioFormat(standardFormatWithSampleRate: 48_000, channels: 1)!
                audioFormat = format; audioEngine.attach(audioPlayer); audioEngine.connect(audioPlayer, to: audioEngine.mainMixerNode, format: format)
                try audioEngine.start()
            }
            guard let format = audioFormat, let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: UInt32(data.count / 4)),
                  let output = buffer.floatChannelData?[0] else { return }
            data.copyBytes(to: UnsafeMutableRawBufferPointer(start: output, count: data.count))
            buffer.frameLength = UInt32(data.count / 4)
            guard (0..<Int(buffer.frameLength)).allSatisfy({ output[$0].isFinite && abs(output[$0]) <= 1 }) else { return }
            audioPending += 1; audioScheduled += 1
            audioPlayer.scheduleBuffer(buffer, completionCallbackType: .dataPlayedBack) { [weak self] _ in Task { @MainActor in
                guard let self else { return }; self.audioPending = max(0, self.audioPending - 1); self.audioCompleted += 1
            } }
            audioPlayer.play()
        } catch { status = "Video active; streamed audio could not start." }
    }
    func stop(_ reason: String = "user-exit") {
        guard !finished else { return }
        finished = true; connected = false; finalReason = reason; status = "Stream ended: \(reason)"
        timer?.invalidate(); timer = nil; input = .init()
        deadline?.cancel(); deadline = nil; queuedMessages.removeAll()
        connection?.cancel(); connection = nil
        if let decoder { VTDecompressionSessionWaitForAsynchronousFrames(decoder); VTDecompressionSessionInvalidate(decoder) }
        decoder = nil; audioPlayer.stop(); audioEngine.stop(); report(reason)
    }
    private func report(_ reason: String) {
        let timing = HallowStreamTimingSummary(echoTimes)
        let report: [String: Any] = ["sessionID": id, "buildID": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown",
            "reason": reason, "finished": finished, "environment": HostMetrics.testEnvironment,
            "phoneRole": "TLS networking, input, hardware video decode, display and audio; no game simulation/rendering",
            "gameComputeHardware": "Development Mac CPU / Intel Metal GPU / hardware H264 encoder; not Telegram infrastructure",
            "telegramComputeQualified": false, "tlsPinVerified": pinVerified, "hardwareDecoderConfirmed": hardwareDecoder,
            "decodedFrames": decodedFrames, "enqueuedDisplayFrames": enqueued, "displayLayerReady": layer.isReadyForDisplay,
            "rendererFailed": layer.sampleBufferRenderer.status == .failed, "bytesReceived": bytesReceived,
            "touchEvents": touchEvents, "scriptedInput": validation, "sentInputMessages": inputSequence, "lastAcknowledgedInput": lastAck,
            "phase3Experiments": phase3, "inputCoalescing": phase3 && !baselineInput,
            "inputPolls": inputPolls, "inputPackets": inputPackets, "inputSuppressed": pacer.suppressed,
            "pixelWitnessChecked": witnessChecked, "pixelWitnessMismatches": witnessMismatches,
            "networkInterface": networkInterface, "decodeFailures": rejected,
            "networkPathStatus": networkPathStatus, "networkPathReason": networkPathReason, "connectionError": connectionError,
            "failureStage": failureStage, "failureCode": failureCode, "pendingDecodes": pendingDecodes,
            "paused": paused, "timingSampleCount": timing.count,
            "firstDecodeSeconds": firstDecode.map { $0 - started } ?? -1,
            "inputSendToDecodeMedianMs": timing.median,
            "inputSendToDecodeP95Ms": timing.p95,
            "audioBuffersScheduled": audioScheduled, "audioPlaybackCallbacks": audioCompleted, "samples": samples,
            "limitations": ["Echo timing ends at decoder callback, not screen presentation or photons.", "No CPU/GPU utilization, battery or 10-percent claim.", "Synthetic original game; no GTA compatibility qualification."]]
        let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("HallowLab")
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.sortedKeys, .prettyPrinted]) {
            try? data.write(to: folder.appendingPathComponent("stream-\(id).json"), options: .atomic)
            try? data.write(to: folder.appendingPathComponent("latest-stream.json"), options: .atomic)
        }
    }
}

private final class ArenaStreamSurface: UIView {
    var display: AVSampleBufferDisplayLayer? { layer.sublayers?.first as? AVSampleBufferDisplayLayer }
    override func layoutSubviews() { super.layoutSubviews(); layer.sublayers?.first?.frame = bounds }
}
private struct ArenaStreamVideo: UIViewRepresentable {
    let client: HallowArenaStreamClient
    func makeUIView(context: Context) -> ArenaStreamSurface { let view = ArenaStreamSurface(); view.layer.addSublayer(client.layer); return view }
    func updateUIView(_ view: ArenaStreamSurface, context: Context) { client.layer.frame = view.bounds }
}
@MainActor struct HallowArenaStreamView: View {
    @StateObject private var client: HallowArenaStreamClient
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.dismiss) private var dismiss
    private let onExit: (() -> Void)?
    init(validation: Bool = false, onExit: (() -> Void)? = nil) {
        _client = StateObject(wrappedValue: HallowArenaStreamClient(validation: validation)); self.onExit = onExit
    }
    var body: some View {
        VStack {
            HStack {
                Text("HALLOW streaming experiment").font(.headline); Spacer()
                Button(client.paused ? "Resume" : "Pause") { client.setPaused(!client.paused) }.disabled(!client.connected)
                Button("Exit") { client.stop(); if let onExit { onExit() } else { dismiss() } }
            }
            GeometryReader { geometry in
                ArenaStreamVideo(client: client).allowsHitTesting(false).overlay {
                    Rectangle().fill(Color.clear).contentShape(Rectangle())
                        .gesture(DragGesture(minimumDistance: 0).onChanged { value in
                            guard geometry.size.width > 0, geometry.size.height > 0 else { return }
                            client.steer(x: (value.location.x / geometry.size.width - 0.5) * 2,
                                         y: (value.location.y / geometry.size.height - 0.5) * 2)
                        }.onEnded { _ in client.steer(x: 0, y: 0, released: true) })
                }
            }.aspectRatio(1280.0 / 720, contentMode: .fit)
            Text(client.paused ? "Paused — tap Resume" : client.status).font(.caption)
            Text("Decoded frames: \(client.decodedFrames) · iPhone displays video and sends controls").font(.caption)
        }.padding().background(Color.black).preferredColorScheme(.dark)
            .task { client.connect() }
            .onChange(of: scenePhase) { _, phase in
                if phase == .background { client.stop("backgrounded") }
                else if phase == .inactive { client.steer(x: 0, y: 0, released: true) }
            }
            .onDisappear { client.stop() }
    }
}
