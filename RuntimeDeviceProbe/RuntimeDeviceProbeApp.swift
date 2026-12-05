import SwiftUI
import UIKit
import Darwin
#if PC_JIT_FREE_BRIDGE
import RuntimeCore
#endif

private struct ProbeEvent: Codable {
    let stage: String
    let errorNumber: Int32
    let value: Int32
    let time: Date
}

private struct ProbeReport: Codable {
    let schemaVersion: Int
    let runID: UUID
    let scope: String
    let osVersion: String
    let hardwareModel: String
    let architecture: String
    let pageBytes: Int
    let debuggerAttached: Bool?
    let method: String
    var status: String
    var events: [ProbeEvent]
}

private final class ProbeModel: ObservableObject {
    enum Kind {
        case execution, jitAllocation, debuggerAlias, poolCheck
#if PC_FEX_PROBE
        case fex, fexDetached
#endif
        var filePrefix: String {
            switch self {
            case .execution: return "execution-probe"
            case .jitAllocation: return "jit-allocation-probe"
            case .debuggerAlias: return "debugger-alias-probe"
            case .poolCheck: return "pool-page-check"
#if PC_FEX_PROBE
            case .fex: return "fex-probe"
            case .fexDetached: return "fex-detached-probe"
#endif
            }
        }
        var method: String {
            switch self {
            case .execution:
                return "mmap RW; write original native instructions; mprotect RX; execute 42; mprotect RW; rewrite; execute 43. No MAP_JIT, private API or custom entitlement."
            case .jitAllocation:
                return "Query public per-thread protection support; request one mmap RWX MAP_JIT page; release if granted. Allocation permission only: no instruction writes, callbacks or execution; no custom entitlement."
            case .poolCheck:
                return "Debugger prepares a bounded RX pool then detaches. The original app rewrites and executes 42 and 43 at BOTH ends of EVERY 16 KiB page through a RW alias, counts calls, then releases both mappings. Qualifies pool preparation only, not GTA or standalone launch."
            case .debuggerAlias:
                return "Public LLDB supplies one RX page; compiled app uses public vm_remap and vm_protect for RW alias; writes/executes 42 and rewrites/executes 43; releases alias. RX allocation preparation is recorded separately by debugger. No custom entitlement."
#if PC_FEX_PROBE
            case .fex:
                return "Pinned native FEX translates two original x86-64 arithmetic blocks into a debugger-prepared 32 MiB RX pool with public RW alias. mov/add/hlt; expected RAX 42 and 43. No Windows APIs, graphics or game code."
            case .fexDetached:
                return "Public debugger prepares 32 MiB RX and detaches before the app creates its RW alias, initializes FEX, translates and executes original x86-64 mov/add/hlt blocks. Expected RAX 42 and 43. App releases both mappings. Initial debugger preparation still required; no Windows APIs, graphics or game code."
#endif
            }
        }
    }
    @Published var summary = "NOT TESTED"
    @Published var json = ""
    @Published var reportURL: URL?
    @Published var running = false
    private var report: ProbeReport?
    private var requestedRunStarted = false
    private var kind: Kind = .execution

    private var directory: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    }

    init() {
        let latest = directory.appendingPathComponent("last-probe.json")
        let previous = FileManager.default.fileExists(atPath: latest.path) ? latest : directory.appendingPathComponent("last-execution-probe.json")
        guard let data = try? Data(contentsOf: previous) else { return }
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        guard let saved = try? decoder.decode(ProbeReport.self, from: data) else { return }
        json = String(decoding: data, as: UTF8.self)
        summary = saved.status == "RUNNING" ? "PREVIOUS RUN INCOMPLETE — inspect its last stage and crash log" : saved.status
        reportURL = previous
    }

    @MainActor func runIfRequested() async {
        let arguments = ProcessInfo.processInfo.arguments
#if PC_JIT_FREE_BRIDGE
        if arguments.contains("--native-interpreter-metal-check") || arguments.contains("--native-interpreter-metal-queue-check") ||
            arguments.contains("--native-interpreter-metal-shader-check") {
            guard !requestedRunStarted, !running else { return }
            requestedRunStarted=true;running=true
            summary="Testing original Wine/DXMT Metal enumeration; no GTA launch"
            let output=directory.appendingPathComponent("jit-free-wine-metal-check.json")
            do {
                let queue=arguments.contains("--native-interpreter-metal-queue-check")
                let shader=arguments.contains("--native-interpreter-metal-shader-check")
                _ = try await Task.detached { try JitFreeWineMetalCheck.runReport(output:output,queueSubmission:queue,libraryLoading:shader) }.value
            } catch { summary="Metal component failed: \(error)" }
            if let data=try? Data(contentsOf:output) {
                json=String(decoding:data,as:UTF8.self)
                if let value=try? JSONSerialization.jsonObject(with:data) as? [String:Any],let state=value["status"] as? String { summary=state }
                reportURL=output
            }
            running=false
            return
        }
#endif
        let execution = arguments.contains("--run-execution-probe")
        let allocation = arguments.contains("--run-jit-allocation-probe")
        let alias = arguments.contains("--run-debugger-alias-probe")
        let poolCheck = arguments.contains("--run-pool-page-check")
#if PC_FEX_PROBE
        let fex = arguments.contains("--run-fex-probe")
        let detached = arguments.contains("--run-fex-detached-probe")
#else
        let fex = false
        let detached = false
#endif
        guard !requestedRunStarted, execution || allocation || alias || poolCheck || fex || detached else { return }
        // A view can appear more than once. Run only once per explicit launch,
        // retaining the last stage if iOS terminates the execution attempt.
        requestedRunStarted = true
        guard [execution, allocation, alias, poolCheck, fex, detached].filter({ $0 }).count == 1 else {
            summary = "STOPPED — select one probe per launch"
            return
        }
        if alias || poolCheck || fex || detached {
            pc_probe_pool_check_requested = poolCheck ? 1 : 0
            UIApplication.shared.isIdleTimerDisabled = true
            summary = "WAITING FOR DEBUGGER RX PAGE"
            // Keep the UI responsive during debugger setup. No executable
            // allocation is guessed or requested by the app itself.
            for _ in 0..<2400 {
                if pc_probe_debugger_rx_ready != 0 && (!(detached || poolCheck) || pc_probe_debugger_attached() == 0) {
#if PC_FEX_PROBE
                    run(poolCheck ? .poolCheck : detached ? .fexDetached : (fex ? .fex : .debuggerAlias))
#else
                    run(poolCheck ? .poolCheck : .debuggerAlias)
#endif
                    return
                }
                do { try await Task.sleep(nanoseconds: 250_000_000) }
                catch { summary = "DEBUGGER TEST CANCELLED"; return }
            }
            summary = "STOPPED — debugger preparation timed out"
            return
        }
        run(allocation ? .jitAllocation : .execution)
    }

    func run(_ selectedKind: Kind = .execution) {
        guard !running else { return }
        kind = selectedKind
        running = true
        defer { running = false }
#if targetEnvironment(simulator)
        let scope = "SIMULATOR TEST — not physical iPhone evidence"
#else
        let scope = "PHYSICAL IPHONE TEST"
#endif
        let traced = pc_probe_debugger_attached()
        report = ProbeReport(
            schemaVersion: 1, runID: UUID(), scope: scope,
            osVersion: ProcessInfo.processInfo.operatingSystemVersionString,
            hardwareModel: String(cString: pc_probe_hardware()),
            architecture: String(cString: pc_probe_architecture()),
            pageBytes: Int(sysconf(_SC_PAGESIZE)),
            debuggerAttached: traced < 0 ? nil : traced == 1,
            method: kind.method,
            status: "RUNNING", events: []
        )
        summary = "RUNNING"
        guard persist() else { return }
        let context = Unmanaged.passUnretained(self).toOpaque()
        let observer: PCProbeObserver = { context, stage, error, value in
            guard let context, let stage else { return 0 }
            let model = Unmanaged<ProbeModel>.fromOpaque(context).takeUnretainedValue()
            model.report?.events.append(ProbeEvent(stage: String(cString: stage), errorNumber: error, value: value, time: Date()))
            return model.persist() ? 1 : 0
        }
        let result: Int32
        switch kind {
        case .execution: result = pc_probe_run(observer, context)
        case .jitAllocation: result = pc_probe_jit_allocation(observer, context)
        case .debuggerAlias: result = pc_probe_debugger_alias(observer, context)
        case .poolCheck: result = pc_probe_debugger_pool_check(observer, context)
#if PC_FEX_PROBE
        case .fex: result = pc_probe_fex(observer, context)
        case .fexDetached: result = pc_probe_fex_detached(observer, context)
#endif
        }
        if result == 0 {
            report?.status = kind == .jitAllocation ? "ALLOCATION ALLOWED — generated-code execution NOT TESTED" : "PASS — native execution and rewrite only"
            if kind == .poolCheck { report?.status = "PASS — every pool page executed and rewritten after detach; preparation still required" }
#if PC_FEX_PROBE
            if kind == .fex { report?.status = "PASS — FEX x86-64 arithmetic only" }
            if kind == .fexDetached { report?.status = "PASS — FEX arithmetic after debugger detach; preparation still required" }
#endif
        } else {
            report?.status = "FAILED — inspect recorded stage (code \(result))"
        }
        summary = report?.status ?? "FAILED"
        _ = persist()
    }

    private func persist() -> Bool {
        guard let report else { return false }
        do {
            let encoder = JSONEncoder()
            encoder.dateEncodingStrategy = .iso8601
            encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
            let data = try encoder.encode(report)
            // Keep both launch modes' reports. Persist before entering executable
            // memory so a process termination leaves the last attempted stage.
            let run = directory.appendingPathComponent("\(kind.filePrefix)-\(report.runID.uuidString).json")
            let last = directory.appendingPathComponent("last-\(kind.filePrefix).json")
            try data.write(to: run, options: .atomic)
            try data.write(to: last, options: .atomic)
            try data.write(to: directory.appendingPathComponent("last-probe.json"), options: .atomic)
            json = String(decoding: data, as: UTF8.self)
            reportURL = run
            return true
        } catch {
            summary = "STOPPED — unable to persist probe evidence"
            return false
        }
    }
}

#if PC_WINE_PROBE
private final class WineProbeModel: ObservableObject {
    @Published var summary = "NOT STARTED"
    private var requested = false

    // Placement is prepared first; the debugger then allocates the pool,
    // writes its address and detaches. The run happens on a C thread.
    @MainActor func runIfRequested() async {
        guard !requested, ProcessInfo.processInfo.arguments.contains("--run-wine-probe") else { return }
        requested = true
        // Console workloads also wait for debugger preparation. Auto-lock
        // suspends the app and interrupts LLDB's compiled allocation helper.
        let previousIdleTimer = UIApplication.shared.isIdleTimerDisabled
        UIApplication.shared.isIdleTimerDisabled = true
        defer { UIApplication.shared.isIdleTimerDisabled = previousIdleTimer }
        // Metal allocates address space when the display layer is created, so
        // it must exist before placement frees the pool's reserved range.
        if ProcessInfo.processInfo.arguments.contains("--wine-fixture=present") {
            pc_wine_probe_attach_display()
        }
        _ = pc_wine_probe_prepare_placement()
        var started = false
        for _ in 0..<4800 {
            if !started { _ = pc_wine_probe_debugger_release_if_requested() }
            if !started && pc_probe_debugger_rx_ready != 0 && pc_probe_debugger_attached() == 0 {
                started = true
                _ = pc_wine_probe_start()
            }
            summary = String(cString: pc_wine_probe_summary())
            if started && pc_wine_probe_state() == 2 { return }
            do { try await Task.sleep(nanoseconds: 250_000_000) }
            catch { return }
        }
        if !started { summary = "STOPPED — debugger pool not handed over within 20 minutes" }
    }
}
#endif

@main
struct RuntimeDeviceProbeApp: App {
    @StateObject private var model = ProbeModel()
#if PC_TCI_PROBE
    @StateObject private var interpreter = InterpreterProbeModel()
#endif
#if PC_WINE_PROBE
    @StateObject private var wine = WineProbeModel()
#endif
    var body: some Scene {
        WindowGroup {
            NavigationStack {
                List {
#if PC_WINE_PROBE
                    Section("Windows through Wine") {
                        Text(wine.summary).font(.headline)
                        Text("Runs the project's own x86-64 console fixture through Wine, FEX and the vendored ARM64EC Windows modules. Launch with --run-wine-probe; the Mac debugger prepares the executable pool (128 MiB, or --wine-pool-mib=256|512). No GTA code.")
                    }
#endif
#if PC_TCI_PROBE
                    Section("x86-64 interpreter") {
                        Text(interpreter.summary)
                        Text("Runs an original Windows console fixture with three console API handlers. No Wine, Direct3D or GTA support.")
                        Button("RUN X64 INTERPRETER TEST") { interpreter.run() }
                        if let url = interpreter.reportURL { ShareLink("EXPORT INTERPRETER REPORT", item: url) }
                    }
#endif
                    Section("Execution permission") {
                        Text(model.summary).font(.headline)
                        Text("This tests native generated code and its rewrite. It does not run Windows or GTA V. If iOS terminates this probe, reopen it to export the last recorded stage.")
                        Button("RUN EXECUTION PROBE") { model.run() }.disabled(model.running)
                        Button("CHECK MAP_JIT ALLOCATION") { model.run(.jitAllocation) }.disabled(model.running)
                        Text("The allocation check requests and releases one page. It does not write or execute code.")
                        if let url = model.reportURL {
                            ShareLink("EXPORT REPORT", item: url)
                        }
                    }
                    Section("Recorded evidence") {
                        Text(model.json.isEmpty ? "Run the probe to record this device's result." : model.json)
                            .font(.system(.caption, design: .monospaced))
                            .textSelection(.enabled)
                    }
                }
                .navigationTitle("Runtime Probe")
                .task { await model.runIfRequested() }
#if PC_WINE_PROBE
                .task { await wine.runIfRequested() }
#endif
#if PC_TCI_PROBE
                .onAppear { interpreter.runIfRequested() }
#endif
            }
        }
    }
}
