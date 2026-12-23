// Isolated transport player; product account/library integration stays separate.
import UIKit
import AVFoundation

final class HaloViewController:UIViewController,UIGestureRecognizerDelegate {
    private let host:String,port:UInt16,codec:HaloVideoDecoder.Codec
    private let videoLayer=AVSampleBufferDisplayLayer(),hud=UILabel()
    private var decoder:HaloVideoDecoder!,conn:HaloConnection!,display:HaloDisplay120!
    private var mailbox:HaloFrameMailbox!
    private var started=false,active=false,lastHUD:TimeInterval=0
    init(host:String,port:UInt16,codec:HaloVideoDecoder.Codec = .hevc) {
        self.host=host;self.port=port;self.codec=codec;super.init(nibName:nil,bundle:nil)
    }
    required init?(coder:NSCoder) { fatalError() }
    override func viewDidLoad() {
        super.viewDidLoad();view.backgroundColor = .black
        view.layer.addSublayer(videoLayer)
        hud.font = .monospacedSystemFont(ofSize:11,weight:.regular);hud.textColor = .green
        hud.numberOfLines=4;hud.text="Waiting for a host. No game running.";view.addSubview(hud)
        let exit=UIButton(type:.system);exit.setTitle("Exit",for:.normal)
        exit.addTarget(self,action:#selector(exitStream),for:.touchUpInside)
        exit.frame=CGRect(x:14,y:16,width:70,height:32);view.addSubview(exit)
        decoder=HaloVideoDecoder(codec:codec,layer:videoLayer)
        display=HaloDisplay120(layer:videoLayer)
        display.onTick={ [weak self] in self?.decoder.drain() }
        conn=HaloConnection(host:host,port:port)
        decoder.onNeedsRefresh={ [weak conn] in conn?.requestIntraRefresh() }
        mailbox=HaloFrameMailbox { [weak self] delivery in self?.consume(delivery) }
        let assembler=HaloReassembler(),box=mailbox!
        var lastLost=0
        conn.onStats={ value in box.setRTT(value) }
        conn.onVideo={ [weak conn] packet in
            let frame=assembler.add(packet)
            if assembler.framesLost>lastLost { lastLost=assembler.framesLost;conn?.requestIntraRefresh() }
            if let frame,box.offer(frame,stats:assembler.stats) { conn?.requestIntraRefresh() }
        }
        conn.onEnd={ [weak self] in DispatchQueue.main.async { self?.stop("Connection ended.") } }
        let pan=UIPanGestureRecognizer(target:self,action:#selector(onPan)),tap=UITapGestureRecognizer(target:self,action:#selector(onTap))
        pan.delegate=self;tap.delegate=self;view.addGestureRecognizer(pan);view.addGestureRecognizer(tap)
        let center=NotificationCenter.default
        center.addObserver(self,selector:#selector(backgrounded),name:UIApplication.didEnterBackgroundNotification,object:nil)
        center.addObserver(self,selector:#selector(thermalChanged),name:ProcessInfo.thermalStateDidChangeNotification,object:nil)
        center.addObserver(self,selector:#selector(powerChanged),name:Notification.Name.NSProcessInfoPowerStateDidChange,object:nil)
    }
    override func viewDidAppear(_ animated:Bool) {
        super.viewDidAppear(animated)
        guard !started else { return };started=true
        guard !host.isEmpty,!host.contains("$(") else { stop("No execution host configured for this test build.");return }
        guard !ProcessInfo.processInfo.isLowPowerModeEnabled else { stop("Low Power Mode prevents this 120-Hz test.");return }
        if [.serious,.critical].contains(ProcessInfo.processInfo.thermalState) { stop("Device needs to cool before testing.");return }
        guard let screen=view.window?.screen else { stop("No presentation screen.");return }
        display.start(on:screen)
        guard display.promotionEnabled else { stop("This screen/configuration cannot request 120 Hz.");return }
        active=true;UIApplication.shared.isIdleTimerDisabled=true;conn.start()
    }
    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews();videoLayer.frame=view.bounds
        hud.frame=CGRect(x:14,y:54,width:max(0,view.bounds.width-28),height:74)
    }
    private func consume(_ value:HaloFrameMailbox.Delivery) {
        guard active else { return }
        if value.discontinuity { decoder.discontinuity() }
        decoder.submit(value.frame.data)
        let now=ProcessInfo.processInfo.systemUptime
        if now-lastHUD>=0.25 {
            lastHUD=now
            let rtt=value.rtt.map { String(format:"%.1f ms",$0) } ?? "unmeasured"
            hud.text="Input RTT \(rtt) · decoded \(decoder.framesDecoded)\nSurface submissions \(decoder.sampleBuffersSubmitted) · lost \(value.stats["frames_lost"] ?? 0)\nHW decode \(decoder.hardwareDecoderVerified ? "verified":"not active") · queue drops \(value.dropped)\nGame FPS / motion-to-photon: unmeasured"
        }
    }
    private func stop(_ message:String) {
        active=false;mailbox?.stop();conn?.stop();decoder?.stop();display?.stop()
        UIApplication.shared.isIdleTimerDisabled=false;hud.text=message
    }
    @objc private func exitStream() { stop("Disconnected.") }
    @objc private func backgrounded() { stop("Paused when the app entered the background.") }
    @objc private func thermalChanged() {
        if [.serious,.critical].contains(ProcessInfo.processInfo.thermalState) { stop("Stopped because the device needs to cool.") }
    }
    @objc private func powerChanged() { if ProcessInfo.processInfo.isLowPowerModeEnabled { stop("Stopped for Low Power Mode.") } }
    override func viewWillDisappear(_ animated:Bool) { super.viewWillDisappear(animated);stop("Disconnected.") }
    func gestureRecognizer(_ gestureRecognizer:UIGestureRecognizer,shouldReceive touch:UITouch)->Bool {
        var value=touch.view
        while let view=value { if view is UIControl { return false };value=view.superview }
        return true
    }
    @objc private func onPan(_ gesture:UIPanGestureRecognizer) {
        guard active,view.bounds.width>0,view.bounds.height>0 else { return }
        let t=gesture.translation(in:view),ended=[.ended,.cancelled,.failed].contains(gesture.state)
        var state=conn.inputState
        state.lx=ended ? 0:Int16(max(-32767,min(32767,t.x/view.bounds.width*2*32767)))
        state.ly=ended ? 0:Int16(max(-32767,min(32767,t.y/view.bounds.height*2*32767)))
        conn.inputState=state
    }
    @objc private func onTap() {
        guard active else { return };var state=conn.inputState;state.buttons |= 1;conn.inputState=state
        DispatchQueue.main.asyncAfter(deadline:.now()+0.05) { [weak self] in
            guard let self else { return };var state=self.conn.inputState;state.buttons &= ~1;self.conn.inputState=state
        }
    }
    deinit { NotificationCenter.default.removeObserver(self);display?.stop();conn?.stop();decoder?.stop() }
}
