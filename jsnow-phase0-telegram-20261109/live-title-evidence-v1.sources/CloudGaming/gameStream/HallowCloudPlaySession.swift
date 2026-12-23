// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Combine

protocol HallowStreamCommands {
    func pair(pin:String,approve:@escaping (String) async throws -> Void) async throws -> Data
    func apps() async throws -> [(id:String,title:String)]
    func launch(appID:String,width:Int,height:Int,fps:Int,resume:Bool) async throws -> HallowGameStreamLaunch
}
extension HallowGameStreamControl: HallowStreamCommands {}

@MainActor final class HallowCloudPlaySession: ObservableObject {
    enum Phase: Equatable { case idle, preparing, ready, ending, failed(String) }
    struct Prepared {
        let session:HallowCloudSession
        let launch:HallowGameStreamLaunch
    }
    @Published private(set) var phase:Phase = .idle
    @Published private(set) var status = ""
    @Published private(set) var prepared:Prepared?
    var stats: (() -> [String:Any])?
    private let api:HallowCloudAPI
    private let device:String
    private let makeCommands:(HallowCloudSession) throws -> HallowStreamCommands
    private let pollNanoseconds:UInt64, heartbeatNanoseconds:UInt64, preparationSeconds:Double
    private var setup:Task<Void,Never>?, heartbeat:Task<Void,Never>?, cleanup:Task<Void,Never>?
    private var allocated:HallowCloudSession?, ending = false, firstFrame = false
    var canStart:Bool { allocated == nil && cleanup == nil && (phase == .idle || { if case .failed = phase { return true }; return false }()) }

    init(api:HallowCloudAPI,device:String,
         pollNanoseconds:UInt64 = 1_000_000_000, heartbeatNanoseconds:UInt64 = 5_000_000_000,
         preparationSeconds:Double = 1800,
         makeCommands:@escaping (HallowCloudSession) throws -> HallowStreamCommands) {
        self.api=api; self.device=device; self.makeCommands=makeCommands
        self.pollNanoseconds=pollNanoseconds; self.heartbeatNanoseconds=heartbeatNanoseconds
        self.preparationSeconds=preparationSeconds
    }
    func play(game:String) {
        guard canStart else { return }
        ending=false; firstFrame=false; phase = .preparing; status = "Preparing your game…"
        setup=Task { [self] in
            do {
                let library=try await api.library()
                guard library.configuredWorkers > 0 else { throw HallowCloudError.unavailable }
                guard let item=library.games.first(where:{$0.game==game}) else { throw HallowCloudError.missingParts }
                guard item.supported else { throw HallowCloudError.unsupported }
                guard item.partsMissing==0 else { throw HallowCloudError.missingParts }
                try Task.checkCancellation()
                // Let the allocation response resolve even if Exit is tapped.
                // Store its ID before observing cancellation so cleanup can end it.
                let creation=Task { try await api.start(game:game,device:device) }
                var session=try await creation.value
                allocated=session
                try Task.checkCancellation()
                let deadline=ProcessInfo.processInfo.systemUptime+preparationSeconds
                while !["waiting_for_client","streaming","reconnecting"].contains(session.state) {
                    guard !["failed","ended","ending"].contains(session.state) else { throw HallowCloudError.unavailable }
                    guard ProcessInfo.processInfo.systemUptime < deadline else { throw HallowCloudError.expired }
                    try await Task.sleep(nanoseconds:pollNanoseconds)
                    session=try await api.session(session); allocated=session
                }
                guard session.stream != nil else { throw HallowCloudError.malformed }
                startHeartbeat(session)
                let commands=try makeCommands(session)
                status = "Connecting your game…"
                let pairedSession=session
                _ = try await commands.pair(pin:String(format:"%04u",try Self.pin()),approve:{ [api] pin in try await api.pair(pairedSession,pin:pin) })
                try Task.checkCancellation()
                let matches=try await commands.apps().filter({$0.title==session.app})
                guard matches.count==1 else { throw HallowCloudError.unsupported }
                try await api.event(session,name:"launch_requested")
                let launch=try await commands.launch(appID:matches[0].id,width:1280,height:720,fps:120,resume:session.state != "waiting_for_client")
                try Task.checkCancellation()
                prepared=Prepared(session:session,launch:launch); phase = .ready
                status = "Connecting video…"
            } catch {
                guard !ending else { return }
                heartbeat?.cancel(); heartbeat=nil
                if let allocated {
                    do { try await api.end(allocated); self.allocated=nil } catch { /* Keep ownership for an explicit cleanup retry. */ }
                }
                prepared=nil
                if !ending { phase = .failed(Self.message(error)); status=Self.message(error) }
            }
        }
    }
    private static func pin() throws -> UInt32 {
        // Rejection sampling avoids modulo bias while keeping the protocol PIN.
        while true {
            let bytes=try HallowGameStreamIdentity.random(4)
            let n=bytes.reduce(UInt32(0)){($0<<8)|UInt32($1)}
            if n < UInt32.max - UInt32.max % 10000 { return n % 10000 }
        }
    }
    func decodedFirstFrame() {
        guard phase == .ready, !firstFrame, let allocated else { return }
        firstFrame=true; status = "Connected"
        Task { [api] in try? await api.event(allocated,name:"first_frame") }
    }
    private func startHeartbeat(_ session:HallowCloudSession) {
        heartbeat=Task { [weak self] in
            var failures=0
            while !Task.isCancelled {
                do {
                    guard let self else { return }
                    let state=try await self.api.heartbeat(session,stats:self.stats?() ?? [:])
                    guard ["waiting_for_client","streaming","reconnecting"].contains(state) else { self.end(); return }
                    failures=0
                } catch is CancellationError { return }
                catch {
                    failures+=1
                    if failures>=3 { self?.end(); return }
                }
                do { try await Task.sleep(nanoseconds:self?.heartbeatNanoseconds ?? 5_000_000_000) } catch { return }
            }
        }
    }
    // UI can dismiss immediately. New Play stays blocked until ordered cleanup
    // has joined setup/pairing and the service has closed/saved the allocation.
    func end() {
        guard !ending else { return }
        ending=true; phase = .ending; prepared=nil; stats=nil
        heartbeat?.cancel(); heartbeat=nil; setup?.cancel()
        let running=setup
        cleanup=Task { [self] in
            await running?.value
            var closed=true
            if let allocated {
                do { try await api.end(allocated); self.allocated=nil } catch { closed=false }
            }
            setup=nil; cleanup=nil; ending=false
            if closed { phase = .idle; status="" }
            else { status="Could not confirm the game closed. Retry when connected."; phase = .failed(status) }
        }
    }
    private static func message(_ error:Error) -> String {
        (error as? HallowCloudError)?.errorDescription ?? "The game could not connect. Please try again."
    }
}
