import Foundation
import Darwin

/// Qualification only: talk to this device's lockdown service without a VPN.
/// A valid QueryType response proves transport, not pairing or JIT readiness.
enum DirectDeviceServiceProbe {
    struct Endpoint: Codable, Sendable {
        let interface: String
        let address: String
        let family: Int32
        var port: UInt16 = 62078
    }
    struct Result: Codable, Sendable {
        let endpoint: Endpoint
        let status: String
        let stage: String
        let errorNumber: Int32
        let elapsedSeconds: Double
        let lockdownConfirmed: Bool
    }
    struct Report: Encodable, Sendable {
        let schemaVersion = 1
        let runID = UUID().uuidString
        let createdAt = ISO8601DateFormatter().string(from: Date())
        let scope = "Direct self-device transport qualification; no pairing, debugger attachment or executable allocation"
        let osVersion = ProcessInfo.processInfo.operatingSystemVersionString
        let debuggerAttached: Int32
        let activeTunnelInterfaces: [String]
        let offlineEnvironmentVerified = false
        let jitReady = false
        let physicalIPhoneTest: Bool
        let results: [Result]
        let elapsedSeconds: Double
    }
    private struct Failure: Error {
        let stage: String
        let number: Int32
    }

    static func run(debuggerAttached: Int32) async -> Report {
        let began = ProcessInfo.processInfo.systemUptime
        let deadline = began + 5
        let (endpoints, tunnels) = localEndpoints()
        let results = await withTaskGroup(of: Result.self, returning: [Result].self) { group in
            for endpoint in endpoints {
                group.addTask {
                    let remaining = deadline - ProcessInfo.processInfo.systemUptime
                    guard remaining > 0 else {
                        return Result(endpoint: endpoint, status: "notAttempted", stage: "overallDeadline",
                                      errorNumber: ETIMEDOUT, elapsedSeconds: 0, lockdownConfirmed: false)
                    }
                    return check(endpoint, timeoutSeconds: min(2, remaining))
                }
            }
            var values: [Result] = []
            for await value in group { values.append(value) }
            return values.sorted {
                ($0.endpoint.interface, $0.endpoint.address) < ($1.endpoint.interface, $1.endpoint.address)
            }
        }
#if os(iOS) && !targetEnvironment(simulator)
        let physicalIPhone = true
#else
        let physicalIPhone = false
#endif
        return Report(debuggerAttached: debuggerAttached, activeTunnelInterfaces: tunnels,
                      physicalIPhoneTest: physicalIPhone, results: results,
                      elapsedSeconds: ProcessInfo.processInfo.systemUptime - began)
    }

    private static func localEndpoints() -> ([Endpoint], [String]) {
        var endpoints = [Endpoint(interface: "lo0", address: "127.0.0.1", family: AF_INET),
                         Endpoint(interface: "lo0", address: "::1", family: AF_INET6)]
        var tunnels = Set<String>()
        var list: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&list) == 0 else { return (endpoints, []) }
        defer { freeifaddrs(list) }
        var cursor = list
        while let item = cursor {
            defer { cursor = item.pointee.ifa_next }
            let entry = item.pointee
            guard entry.ifa_flags & UInt32(IFF_UP) != 0, let address = entry.ifa_addr else { continue }
            let name = String(cString: entry.ifa_name)
            if name.hasPrefix("utun") { tunnels.insert(name); continue }
            // Only addresses assigned to this phone. No peer or LAN scanning.
            guard (name.hasPrefix("en") || name.hasPrefix("pdp_ip")), endpoints.count < 12 else { continue }
            let family = Int32(address.pointee.sa_family)
            guard family == AF_INET || family == AF_INET6 else { continue }
            var numeric = [CChar](repeating: 0, count: Int(NI_MAXHOST))
            guard getnameinfo(address, socklen_t(address.pointee.sa_len), &numeric,
                              socklen_t(numeric.count), nil, 0, NI_NUMERICHOST) == 0 else { continue }
            let host = String(cString: numeric)
            guard !endpoints.contains(where: { $0.address == host }) else { continue }
            endpoints.append(Endpoint(interface: name, address: host, family: family))
        }
        return (endpoints, tunnels.sorted())
    }

    // Separate from discovery so the same real framing/timeout path can be
    // exercised against local protocol fixtures on the Mac before deployment.
    static func check(_ endpoint: Endpoint, timeoutSeconds: Double) -> Result {
        let began = ProcessInfo.processInfo.systemUptime
        let deadline = began + min(5, max(0.05, timeoutSeconds))
        func result(_ status: String, _ stage: String, _ error: Int32 = 0, confirmed: Bool = false) -> Result {
            Result(endpoint: endpoint, status: status, stage: stage, errorNumber: error,
                   elapsedSeconds: ProcessInfo.processInfo.systemUptime - began, lockdownConfirmed: confirmed)
        }
        let fd = socket(endpoint.family, SOCK_STREAM, 0)
        guard fd >= 0 else { return result("failed", "socket", errno) }
        defer { close(fd) }
        var noSignal: Int32 = 1
        guard setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &noSignal, socklen_t(MemoryLayout<Int32>.size)) == 0,
              fcntl(fd, F_SETFL, O_NONBLOCK) == 0 else { return result("failed", "socketOptions", errno) }
        do {
            let rc: Int32
            if endpoint.family == AF_INET {
                var address = sockaddr_in()
                address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
                address.sin_family = sa_family_t(AF_INET)
                address.sin_port = endpoint.port.bigEndian
                guard inet_pton(AF_INET, endpoint.address, &address.sin_addr) == 1 else {
                    return result("failed", "address", EINVAL)
                }
                rc = withUnsafePointer(to: &address) {
                    $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                        connect(fd, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
                    }
                }
            } else if endpoint.family == AF_INET6 {
                var address = sockaddr_in6()
                address.sin6_len = UInt8(MemoryLayout<sockaddr_in6>.size)
                address.sin6_family = sa_family_t(AF_INET6)
                address.sin6_port = endpoint.port.bigEndian
                let parts = endpoint.address.split(separator: "%", maxSplits: 1)
                guard let numeric = parts.first,
                      inet_pton(AF_INET6, String(numeric), &address.sin6_addr) == 1 else {
                    return result("failed", "address", EINVAL)
                }
                if parts.count == 2 {
                    address.sin6_scope_id = UInt32(parts[1]) ?? if_nametoindex(String(parts[1]))
                }
                rc = withUnsafePointer(to: &address) {
                    $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                        connect(fd, $0, socklen_t(MemoryLayout<sockaddr_in6>.size))
                    }
                }
            } else { return result("failed", "addressFamily", EAFNOSUPPORT) }
            if rc != 0 {
                guard errno == EINPROGRESS else { throw Failure(stage: "connect", number: errno) }
                try wait(fd, events: Int16(POLLOUT), deadline: deadline, stage: "connect")
                var error: Int32 = 0
                var length = socklen_t(MemoryLayout<Int32>.size)
                guard getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &length) == 0 else {
                    throw Failure(stage: "connect", number: errno)
                }
                guard error == 0 else { throw Failure(stage: "connect", number: error) }
            }
            let payload = try PropertyListSerialization.data(fromPropertyList:
                ["Label": "PCGameRuntime", "Request": "QueryType"], format: .xml, options: 0)
            var size = UInt32(payload.count).bigEndian
            var request = withUnsafeBytes(of: &size) { Data($0) }
            request.append(payload)
            try sendAll(fd, data: request, deadline: deadline)
            let header = try receive(fd, count: 4, deadline: deadline, stage: "responseHeader")
            let count = header.reduce(UInt32(0)) { ($0 << 8) | UInt32($1) }
            guard count > 0 && count <= 65536 else { return result("failed", "responseSize", EMSGSIZE) }
            let reply = try receive(fd, count: Int(count), deadline: deadline, stage: "responsePayload")
            let decoded = try PropertyListSerialization.propertyList(from: reply, options: [], format: nil)
            guard let fields = decoded as? [String: Any], fields["Request"] as? String == "QueryType",
                  fields["Type"] as? String == "com.apple.mobile.lockdown" else {
                return result("failed", "serviceIdentity", EPROTO)
            }
            return result("confirmed", "queryType", confirmed: true)
        } catch let failure as Failure {
            return result(failure.number == ETIMEDOUT ? "timedOut" : "failed", failure.stage, failure.number)
        } catch { return result("failed", "propertyList", EPROTO) }
    }

    private static func wait(_ fd: Int32, events: Int16, deadline: Double, stage: String) throws {
        while true {
            let remaining = deadline - ProcessInfo.processInfo.systemUptime
            guard remaining > 0 else { throw Failure(stage: stage, number: ETIMEDOUT) }
            var descriptor = pollfd(fd: fd, events: events, revents: 0)
            let rc = poll(&descriptor, 1, Int32(ceil(remaining * 1000)))
            if rc > 0 { return }
            if rc == 0 { throw Failure(stage: stage, number: ETIMEDOUT) }
            if errno != EINTR { throw Failure(stage: stage, number: errno) }
        }
    }
    private static func sendAll(_ fd: Int32, data: Data, deadline: Double) throws {
        try data.withUnsafeBytes { raw in
            var sent = 0
            while sent < raw.count {
                try wait(fd, events: Int16(POLLOUT), deadline: deadline, stage: "request")
                let count = Darwin.send(fd, raw.baseAddress!.advanced(by: sent), raw.count - sent, 0)
                if count > 0 { sent += count }
                else if count == 0 { throw Failure(stage: "request", number: EPIPE) }
                else if errno != EAGAIN && errno != EINTR { throw Failure(stage: "request", number: errno) }
            }
        }
    }
    private static func receive(_ fd: Int32, count: Int, deadline: Double, stage: String) throws -> Data {
        var data = Data(count: count)
        try data.withUnsafeMutableBytes { raw in
            var read = 0
            while read < count {
                try wait(fd, events: Int16(POLLIN), deadline: deadline, stage: stage)
                let received = recv(fd, raw.baseAddress!.advanced(by: read), count - read, 0)
                if received > 0 { read += received }
                else if received == 0 { throw Failure(stage: stage, number: ECONNRESET) }
                else if errno != EAGAIN && errno != EINTR { throw Failure(stage: stage, number: errno) }
            }
        }
        return data
    }
}
