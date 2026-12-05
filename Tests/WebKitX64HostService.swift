// Isolated boundary consumer: genuine Wine clocks and checked read-only NT files.
// Work is asynchronous and uses the public WK reply API, never native pointers.
import Foundation
import WebKit

final class X64WasmHostService: NSObject, WKScriptMessageHandlerWithReply {
    private(set) var calls = 0
    private(set) var handled = 0
    private(set) var rejected = 0
    private(set) var ntClockRequests = 0
    private(set) var ntCounterCalls = 0
    private(set) var ntSystemTimeCalls = 0
    private let fileHost = try? WebKitNTFileHost.diagnosticFixture()
    var ntFileRequests: Int { fileHost?.requests ?? 0 }
    var ntFileOpens: Int { fileHost?.opens ?? 0 }
    var ntFileReads: Int { fileHost?.reads ?? 0 }
    var ntFileCloses: Int { fileHost?.closes ?? 0 }
    var ntFileBytes: Int { fileHost?.bytesRead ?? 0 }
    var ntFileLiveHandles: Int { fileHost?.liveHandles ?? -1 }
    private var lastGraphicsID = 0 // Access only on the serialized service queue.
    private var shaderHost: UnsafeMutableRawPointer? = {
        var provider = pc_webkit_shader_parser_provider()
        return pc_webkit_shader_create(&provider)
    }()
    var nativeShaderStats: [String: Any] {
        guard let json = pc_webkit_shader_stats(shaderHost) else { return [:] }
        defer { free(json) }
        return (try? JSONSerialization.jsonObject(with: Data(String(cString: json).utf8)) as? [String: Any]) ?? [:]
    }
    private let serviceQueue = DispatchQueue(label: "local.WebKitGuestServices")
    private var metalHost: UnsafeMutableRawPointer? = {
        var provider = pc_webkit_metal_public_provider()
        let host = pc_webkit_metal_create(&provider)
#if PC_WEBKIT_GAME_MAIN
        var surface = pc_jf_metal_ios_surface_provider()
        var presentation = pc_jf_metal_ios_presentation_provider()
        guard pc_webkit_metal_enable_surfaces(host, &surface, &presentation) != 0 else {
            if let json = pc_webkit_metal_destroy(host) { free(json) }
            return nil
        }
#endif
        return host
    }()
    var nativeMetalStats: [String: Any] {
        guard let json = pc_webkit_metal_stats(metalHost) else { return [:] }
        defer { free(json) }
        return (try? JSONSerialization.jsonObject(with: Data(String(cString: json).utf8)) as? [String: Any]) ?? [:]
    }
    deinit {
        if let json = pc_webkit_metal_destroy(metalHost) { free(json) }
        _ = pc_webkit_shader_destroy(&shaderHost)
    }
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        calls += 1
        guard message.frameInfo.isMainFrame,
              message.frameInfo.request.url?.scheme == "engine",
              message.frameInfo.request.url?.host == "local",
              let request = message.body as? [String: Any], request["version"] as? Int == 1,
              ["syscall", "wine-nt"].contains(request["kind"] as? String ?? ""), let id = request["id"] as? Int, id > 0,
              let state = request["state"] as? [String: Any], let regs = state["registers"] as? [String],
              regs.count == 16, regs.allSatisfy({ $0.count == 16 && UInt64($0, radix: 16) != nil }) else {
            rejected += 1; replyHandler(nil, "Malformed or untrusted fixture request"); return
        }
        let number = UInt64(regs[0], radix: 16)!
        if number == 0x7fff0010 {
            guard let metalHost = metalHost, let data = try? JSONSerialization.data(withJSONObject: request),
                  let json = String(data: data, encoding: .utf8) else {
                rejected += 1; replyHandler(nil, "Metal capability unavailable"); return
            }
            serviceQueue.async {
                guard id > self.lastGraphicsID else {
                    DispatchQueue.main.async { self.rejected += 1; replyHandler(nil, "Replayed graphics request") }; return
                }
                let operation = UInt64(regs[2], radix: 16)!
                let parser = [UInt64(74), 75, 76, 77, 78, 79, 80, 88].contains(operation)
                let responseJSON = json.withCString {
                    parser ? pc_webkit_shader_handle(self.shaderHost, $0) : pc_webkit_metal_handle(metalHost, $0)
                }
                guard let responseJSON = responseJSON else {
                    DispatchQueue.main.async { self.rejected += 1; replyHandler(nil, "Malformed Metal declaration") }; return
                }
                defer { free(responseJSON) }
                let responseData = Data(String(cString: responseJSON).utf8)
                guard let response = try? JSONSerialization.jsonObject(with: responseData) else {
                    DispatchQueue.main.async { self.rejected += 1; replyHandler(nil, "Malformed Metal response") }; return
                }
                self.lastGraphicsID = id
                DispatchQueue.main.async { self.handled += 1; replyHandler(response, nil) }
            }
            return
        }
        if [6, 15, 51, 61, 85].contains(number) {
            guard let fileHost = fileHost else { rejected += 1; replyHandler(nil, "File capability unavailable"); return }
            let registers = regs.map { UInt64($0, radix: 16)! }
            serviceQueue.async {
                do {
                    let response = try fileHost.handle(request, registers: registers)
                    DispatchQueue.main.async { self.handled += 1; replyHandler(response, nil) }
                } catch {
                    DispatchQueue.main.async { self.rejected += 1; replyHandler(nil, "Malformed NT file transfer") }
                }
            }
            return
        }
        if number == 0x31 || number == 0x5a {
            ntClockRequests += 1
            let pointer = UInt64(regs[10], radix: 16)!, frequency = UInt64(regs[2], radix: 16)!
            let expected = [pointer] + (number == 0x31 && frequency != 0 ? [frequency] : [])
            guard let inputs = request["input"] as? [[String: Any]], inputs.isEmpty,
                  let outputs = request["output"] as? [[String: Any]] else {
                rejected += 1; replyHandler(nil, "Malformed NT clock request"); return
            }
            // Only declared, already preflighted guest ranges can receive data.
            // No guest address is ever cast to a native pointer.
            let valid = pointer != 0 && outputs.count == expected.count && outputs.enumerated().allSatisfy { i, range in
                range["address"] as? String == String(format: "%016llx", expected[i]) && range["size"] as? Int == 8
            }
            if !valid {
                guard outputs.isEmpty else { rejected += 1; replyHandler(nil, "Undeclared NT clock output"); return }
                handled += 1
                replyHandler(["version": 1, "id": id, "handled": true, "result": "00000000c0000005", "output": []], nil)
                return
            }
            handled += 1
            if number == 0x31 { ntCounterCalls += 1 } else { ntSystemTimeCalls += 1 }
            serviceQueue.async {
                var value: Int64 = 0, hz: Int64 = 0
                let status: Int32
                if number == 0x31 {
                    if frequency != 0 { status = NtQueryPerformanceCounter(&value, &hz) }
                    else { status = NtQueryPerformanceCounter(&value, nil) }
                } else { status = NtQuerySystemTime(&value) }
                let values = [value, hz]
                let output: [[String: Any]] = outputs.enumerated().map { i, range in
                    let word = UInt64(bitPattern: values[i])
                    return ["address": range["address"]!, "bytes": (0..<8).map { Int((word >> ($0 * 8)) & 255) }]
                }
                let response: [String: Any] = ["version": 1, "id": id, "handled": true,
                    "result": String(format: "%016llx", UInt64(UInt32(bitPattern: status))), "output": output]
                DispatchQueue.main.async { replyHandler(response, nil) }
            }
            return
        }
        guard UInt64(regs[0], radix: 16) == 0x7fff0001 else {
            rejected += 1; replyHandler(["version": 1, "id": id, "handled": false], nil); return
        }
        guard let inputs = request["input"] as? [[String: Any]], inputs.count == 1,
              let outputs = request["output"] as? [[String: Any]], outputs.count == 1,
              let bytes = inputs[0]["bytes"] as? [Int], bytes.count <= 4096,
              bytes.allSatisfy({ (0...255).contains($0) }),
              outputs[0]["size"] as? Int == bytes.count, let address = outputs[0]["address"] as? String,
              address.count == 16, UInt64(address, radix: 16) != nil else {
            rejected += 1; replyHandler(nil, "Invalid fixture transfer"); return
        }
        handled += 1
        serviceQueue.async {
            var hash: UInt32 = 2166136261
            for byte in bytes { hash = (hash ^ UInt32(byte)) &* 16777619 }
            let response: [String: Any] = ["version": 1, "id": id, "handled": true,
                "result": String(format: "%016llx", UInt64(hash)),
                "output": [["address": address, "bytes": Array(bytes.reversed())]]]
            DispatchQueue.main.async { replyHandler(response, nil) }
        }
    }
}
