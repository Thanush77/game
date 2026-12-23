// SPDX-License-Identifier: GPL-3.0-or-later
#if HALLOW_GAMESTREAM
import SwiftUI
import UIKit
import GameController

@MainActor private final class HaloStreamControls {
    private let player:HallowGameStreamPlayer
    private var virtual:GCVirtualController?, observers=[NSObjectProtocol](), bound=[GCController]()
    init(player:HallowGameStreamPlayer) { self.player=player }
    func start() {
        observers.append(NotificationCenter.default.addObserver(forName:.GCControllerDidConnect,object:nil,queue:.main) { [weak self] note in
            MainActor.assumeIsolated { if let controller=note.object as? GCController { self?.bind(controller) } }
        })
        observers.append(NotificationCenter.default.addObserver(forName:.GCControllerDidDisconnect,object:nil,queue:.main) { [weak self] _ in MainActor.assumeIsolated { self?.player.controller(buttons:0) } })
        for controller in GCController.controllers() { bind(controller) }
        if !GCController.controllers().contains(where:{$0.extendedGamepad != nil}) {
            let configuration=GCVirtualController.Configuration()
            configuration.elements=[GCInputLeftThumbstick,GCInputRightThumbstick,GCInputButtonA,GCInputButtonB,
                GCInputButtonX,GCInputButtonY,GCInputLeftShoulder,GCInputRightShoulder,GCInputLeftTrigger,GCInputRightTrigger]
            let controller=GCVirtualController(configuration:configuration); virtual=controller
            controller.connect { [weak self] error in
                DispatchQueue.main.async { if error==nil,let connected=controller.controller { self?.bind(connected) } }
            }
        }
    }
    private func bind(_ controller:GCController) {
        guard !bound.contains(where:{$0===controller}),let pad=controller.extendedGamepad else { return }
        bound.append(controller); controller.handlerQueue = .main
        pad.valueChangedHandler={ [weak self] pad,_ in
            var buttons:UInt32=0
            for (pressed,flag) in [(pad.buttonA.isPressed,A_FLAG),(pad.buttonB.isPressed,B_FLAG),
                (pad.buttonX.isPressed,X_FLAG),(pad.buttonY.isPressed,Y_FLAG),
                (pad.leftShoulder.isPressed,LB_FLAG),(pad.rightShoulder.isPressed,RB_FLAG),
                (pad.leftThumbstickButton?.isPressed ?? false,LS_CLK_FLAG),(pad.rightThumbstickButton?.isPressed ?? false,RS_CLK_FLAG),
                (pad.buttonMenu.isPressed,PLAY_FLAG),(pad.buttonOptions?.isPressed ?? false,BACK_FLAG),
                (pad.dpad.up.isPressed,UP_FLAG),(pad.dpad.down.isPressed,DOWN_FLAG),
                (pad.dpad.left.isPressed,LEFT_FLAG),(pad.dpad.right.isPressed,RIGHT_FLAG)] where pressed { buttons |= UInt32(flag) }
            func axis(_ value:Float) -> Int16 { Int16(max(-1,min(1,value))*32767) }
            self?.player.controller(buttons:buttons,leftTrigger:UInt8(max(0,min(1,pad.leftTrigger.value))*255),
                rightTrigger:UInt8(max(0,min(1,pad.rightTrigger.value))*255),leftX:axis(pad.leftThumbstick.xAxis.value),
                leftY:axis(pad.leftThumbstick.yAxis.value),rightX:axis(pad.rightThumbstick.xAxis.value),rightY:axis(pad.rightThumbstick.yAxis.value))
        }
    }
    func menu(_ down:Bool) { player.controller(buttons:down ? UInt32(PLAY_FLAG):0) }
    func stop() {
        player.controller(buttons:0)
        for controller in bound { controller.extendedGamepad?.valueChangedHandler=nil }; bound.removeAll()
        virtual?.disconnect(); virtual=nil
        for observer in observers { NotificationCenter.default.removeObserver(observer) }; observers.removeAll()
    }
}

@MainActor struct HaloCloudPlayView:View {
    @ObservedObject var session:HallowCloudPlaySession
    let onExit:() -> Void
    @StateObject private var player=HallowGameStreamPlayer()
    @State private var controls:HaloStreamControls?
    @State private var started=false
    @State private var failure:String?
    var body:some View {
        ZStack(alignment:.topTrailing) {
            Color.black.ignoresSafeArea()
            if let prepared=session.prepared {
                HaloNativeStreamSurface(player:player,onScreen:{ screen in
                    guard !started,session.phase == .ready else { return }; started=true
                    do {
                        try player.start(address:prepared.session.stream!.address,launch:prepared.launch,screen:screen)
                        let input=HaloStreamControls(player:player); input.start(); controls=input
                        session.stats={ [weak player] in player?.metrics() ?? [:] }
                    } catch { failure="Video could not start on this device."; session.end() }
                }).ignoresSafeArea()
                Text(player.status).font(.caption).foregroundStyle(.white).padding().frame(maxWidth:.infinity,maxHeight:.infinity,alignment:.topLeading)
            } else if let failure {
                Text(failure).foregroundStyle(.white).frame(maxWidth:.infinity,maxHeight:.infinity)
            } else if case .failed(let message)=session.phase {
                Text(message).foregroundStyle(.white).frame(maxWidth:.infinity,maxHeight:.infinity)
            } else {
                ProgressView(session.status).tint(.white).foregroundStyle(.white).frame(maxWidth:.infinity,maxHeight:.infinity)
            }
            HStack {
                Button("Menu") { controls?.menu(true); DispatchQueue.main.asyncAfter(deadline:.now()+0.1) { controls?.menu(false) } }
                Button("Exit") { stop(); onExit() }
            }.buttonStyle(.borderedProminent).tint(.black.opacity(0.7)).padding()
        }.task {
            while !Task.isCancelled {
                let metrics=player.metrics()
                if (metrics["decodedFrames"] as? Int ?? 0)>0 { session.decodedFirstFrame() }
                do { try await Task.sleep(nanoseconds:1_000_000_000) } catch { break }
            }
        }.onChange(of:session.phase) { _,phase in if phase != .ready && started { stop() } }
            .onChange(of:player.hasStopped) { _,stopped in
                if stopped { failure=player.status; controls?.stop(); controls=nil; session.end() }
            }.onDisappear { stop(); session.end() }
    }
    private func stop() { controls?.stop(); controls=nil; player.stop() }
}

private final class HaloNativeStreamUIView:UIView {
    var onScreen:((UIScreen)->Void)?
    override func didMoveToWindow() { super.didMoveToWindow(); if let screen=window?.windowScene?.screen { onScreen?(screen) } }
    override func layoutSubviews() { super.layoutSubviews(); layer.sublayers?.first?.frame=bounds }
}
private struct HaloNativeStreamSurface:UIViewRepresentable {
    let player:HallowGameStreamPlayer, onScreen:(UIScreen)->Void
    func makeUIView(context:Context) -> UIView {
        let view=HaloNativeStreamUIView(); view.layer.addSublayer(player.videoLayer); view.onScreen=onScreen; return view
    }
    func updateUIView(_ view:UIView,context:Context) { player.videoLayer.frame=view.bounds }
}
#endif
