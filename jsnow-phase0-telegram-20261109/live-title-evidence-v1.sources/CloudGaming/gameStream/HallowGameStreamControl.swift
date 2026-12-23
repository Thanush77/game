// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit
import Security

enum HallowGameStreamError: Error { case malformed, crypto, busy, unpaired, incompatible, server(Int), transport }

struct HallowGameStreamXML {
    let fields: [String: String]
    let apps: [(id: String, title: String)]
    init(_ bytes: Data) throws {
        guard !bytes.isEmpty, bytes.count <= 1_048_576, var text = String(data: bytes, encoding: .utf8),
              !text.uppercased().contains("<!DOCTYPE"), !text.uppercased().contains("<!ENTITY") else { throw HallowGameStreamError.malformed }
        // Sunshine/GFE have historically declared UTF-16 while sending UTF-8.
        if let end = text.range(of: "?>"), text.hasPrefix("<?xml"), text.distance(from: text.startIndex, to: end.upperBound) < 160 {
            let header = String(text[..<end.upperBound]).replacingOccurrences(of: "UTF-16", with: "UTF-8", options: .caseInsensitive)
            text.replaceSubrange(text.startIndex..<end.upperBound, with: header)
        }
        let reader = Reader(); let parser = XMLParser(data: Data(text.utf8))
        parser.shouldResolveExternalEntities = false; parser.delegate = reader
        guard parser.parse(), !reader.invalid, reader.closed, reader.stack.isEmpty, let status = reader.status else { throw HallowGameStreamError.malformed }
        guard status == 200 else { throw HallowGameStreamError.server(status) }
        fields = reader.fields; apps = reader.apps
    }
    private final class Reader: NSObject, XMLParserDelegate {
        var stack = [String](), strings = [String](), fields = [String: String](), currentApp = [String: String]()
        var apps = [(id: String, title: String)](), ids = Set<String>(), status: Int?, invalid = false, closed = false, nodes = 0
        func fail(_ p: XMLParser) { invalid = true; p.abortParsing() }
        func parser(_ p: XMLParser, didStartElement name: String, namespaceURI: String?, qualifiedName: String?, attributes: [String: String]) {
            nodes += 1
            guard !closed, stack.count < 4, nodes <= 20000, name.utf8.count <= 64, attributes.count <= 16,
                  attributes.allSatisfy({ $0.key.utf8.count <= 64 && $0.value.utf8.count <= 256 }) else { fail(p); return }
            if stack.isEmpty {
                guard name == "root", status == nil, let raw = attributes["status_code"], let number = Int(raw), (100...599).contains(number) else { fail(p); return }
                status = number
            } else if name == "App" {
                guard stack == ["root"] else { fail(p); return }; currentApp = [:]
            }
            stack.append(name); strings.append("")
        }
        func parser(_ p: XMLParser, foundCharacters value: String) {
            guard let i = strings.indices.last, strings[i].utf8.count + value.utf8.count <= 65536 else { fail(p); return }
            strings[i] += value
        }
        func parser(_ p: XMLParser, didEndElement name: String, namespaceURI: String?, qualifiedName: String?) {
            guard stack.last == name, let value = strings.popLast() else { fail(p); return }
            if stack.count == 3, stack[1] == "App" {
                guard currentApp[name] == nil else { fail(p); return }; currentApp[name] = value
            } else if stack.count == 2 {
                if name == "App" {
                    guard let id = currentApp["ID"], let number = Int(id), number > 0, number <= Int32.max,
                          let title = currentApp["AppTitle"], !title.isEmpty, title.utf8.count <= 1024, ids.insert(id).inserted,
                          apps.count < 1000 else { fail(p); return }
                    apps.append((id, title))
                } else {
                    guard fields[name] == nil else { fail(p); return }; fields[name] = value
                }
            } else if stack.count == 1 { closed = true }
            stack.removeLast()
        }
        func parser(_ p: XMLParser, foundInternalEntityDeclarationWithName name: String, value: String?) { fail(p) }
        func parser(_ p: XMLParser, resolveExternalEntityName name: String, systemID: String?) -> Data? { fail(p); return nil }
    }
}

final class HallowGameStreamIdentity {
    let raw: OpaquePointer
    init() throws {
        guard let raw = HallowPairIdentityCreate() else { throw HallowGameStreamError.crypto }; self.raw = raw
    }
    init(bundle: Data, password: String) throws {
        let raw = bundle.withUnsafeBytes { bytes in password.withCString { HallowPairIdentityImport(bytes.bindMemory(to: UInt8.self).baseAddress, bytes.count, $0) } }
        guard let raw else { throw HallowGameStreamError.crypto }; self.raw = raw
    }
    deinit { HallowPairIdentityFree(raw) }
    func exported(_ kind: Int32, password: String = "") throws -> Data {
        var bytes = [UInt8](repeating: 0, count: 16384), size = 0
        let ok = password.withCString { HallowPairIdentityExport(raw, kind, $0, &bytes, bytes.count, &size) }
        guard ok == 1, size > 0, size <= bytes.count else { throw HallowGameStreamError.crypto }
        return Data(bytes.prefix(size))
    }
    func sign(_ data: Data) throws -> Data {
        var output = [UInt8](repeating: 0, count: 512), size = 0
        let ok = data.withUnsafeBytes { HallowPairSign(raw, $0.bindMemory(to: UInt8.self).baseAddress, $0.count, &output, output.count, &size) }
        guard ok == 1 else { throw HallowGameStreamError.crypto }; return Data(output.prefix(size))
    }
    static func random(_ count: Int) throws -> Data {
        guard (1...4096).contains(count) else { throw HallowGameStreamError.crypto }
        var bytes = [UInt8](repeating: 0, count: count)
        guard SecRandomCopyBytes(kSecRandomDefault, count, &bytes) == errSecSuccess else { throw HallowGameStreamError.crypto }; return Data(bytes)
    }
    static func hash(_ data: Data) -> Data { Data(SHA256.hash(data: data)) }
    static func aes(_ data: Data, key: Data, encrypt: Bool) throws -> Data {
        var output = [UInt8](repeating: 0, count: data.count)
        let ok = key.withUnsafeBytes { k in data.withUnsafeBytes { b in
            HallowPairAES(k.bindMemory(to: UInt8.self).baseAddress, k.count, b.bindMemory(to: UInt8.self).baseAddress, b.count, &output, output.count, encrypt ? 1 : 0)
        } }
        guard ok == 1 else { throw HallowGameStreamError.crypto }; return Data(output)
    }
    static func certificate(_ pem: Data) throws -> (der: Data, signature: Data) {
        var der = [UInt8](repeating: 0, count: 16384), signature = [UInt8](repeating: 0, count: 512), derSize = 0, sigSize = 0
        let ok = pem.withUnsafeBytes { HallowPairCertificate($0.bindMemory(to: UInt8.self).baseAddress, $0.count, &der, der.count, &derSize, &signature, signature.count, &sigSize) }
        guard ok == 1 else { throw HallowGameStreamError.crypto }; return (Data(der.prefix(derSize)), Data(signature.prefix(sigSize)))
    }
    static func verify(_ data: Data, signature: Data, certificate: Data) -> Bool {
        certificate.withUnsafeBytes { c in data.withUnsafeBytes { d in signature.withUnsafeBytes { s in
            HallowPairVerify(c.bindMemory(to: UInt8.self).baseAddress, c.count, d.bindMemory(to: UInt8.self).baseAddress, d.count, s.bindMemory(to: UInt8.self).baseAddress, s.count) == 1
        } } }
    }
}

extension Data {
    var hallowHex: String { map { String(format: "%02x", $0) }.joined() }
    init(hallowHex: String, maximum: Int = 16384) throws {
        let bytes = Array(hallowHex.utf8)
        guard !bytes.isEmpty, bytes.count % 2 == 0, bytes.count / 2 <= maximum else { throw HallowGameStreamError.malformed }
        func value(_ x: UInt8) -> UInt8? {
            switch x { case 48...57: return x - 48; case 65...70: return x - 55; case 97...102: return x - 87; default: return nil }
        }
        var result = [UInt8](); result.reserveCapacity(bytes.count / 2)
        for i in stride(from: 0, to: bytes.count, by: 2) {
            guard let a = value(bytes[i]), let b = value(bytes[i + 1]) else { throw HallowGameStreamError.malformed }; result.append(a << 4 | b)
        }
        self.init(result)
    }
    func hallowConstantTimeEquals(_ other: Data) -> Bool {
        guard count == other.count else { return false }
        return zip(self, other).reduce(UInt8(0)) { $0 | ($1.0 ^ $1.1) } == 0
    }
}

protocol HallowGameStreamTransport {
    func request(_ path: String, query: [String: String], certificate: Data?, timeout: TimeInterval) async throws -> Data
}

struct HallowGameStreamLaunch {
    let rtspURL: String, appVersion: String
    let codecSupport: Int32
    let inputKey: Data, inputIV: Data
    let width: Int, height: Int, fps: Int
}

actor HallowGameStreamControl {
    private let transport: HallowGameStreamTransport, identity: HallowGameStreamIdentity, clientID: String, deviceName: String
    private var serverCertificate: Data?, operation = false
    init(transport: HallowGameStreamTransport, identity: HallowGameStreamIdentity, clientID: String,
         deviceName: String, pairedCertificate: Data? = nil) throws {
        guard (16...64).contains(clientID.utf8.count), clientID.utf8.allSatisfy({ (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) }),
              (1...64).contains(deviceName.utf8.count), !deviceName.unicodeScalars.contains(where: { CharacterSet.controlCharacters.contains($0) }),
              pairedCertificate.map({ !$0.isEmpty && $0.count <= 16384 }) ?? true else { throw HallowGameStreamError.malformed }
        self.transport = transport; self.identity = identity; self.clientID = clientID; self.deviceName = deviceName; serverCertificate = pairedCertificate
    }
    private func call(_ path: String, _ values: [String: String] = [:], certificate: Data?, timeout: TimeInterval = 10) async throws -> HallowGameStreamXML {
        try Task.checkCancellation()
        let query = values.merging(["uniqueid": clientID], uniquingKeysWith: { _, r in r })
        return try HallowGameStreamXML(await transport.request(path, query: query, certificate: certificate, timeout: timeout))
    }
    private func paired(_ result: HallowGameStreamXML) throws {
        guard result.fields["paired"] == "1" else { throw HallowGameStreamError.unpaired }
    }
    // The coordinator can approve this PIN for this session/device while the
    // first request waits. It must never auto-approve a different pending client.
    func pair(pin: String, approve: @escaping (String) async throws -> Void) async throws -> Data {
        guard !operation else { throw HallowGameStreamError.busy }; operation = true; defer { operation = false }
        guard pin.utf8.count == 4, pin.utf8.allSatisfy({ (48...57).contains($0) }) else { throw HallowGameStreamError.malformed }
        if let certificate = serverCertificate {
            let info = try await call("serverinfo", certificate: certificate)
            guard info.fields["PairStatus"] == "1" else { throw HallowGameStreamError.unpaired }; return certificate
        }
        let info = try await call("serverinfo", certificate: nil)
        guard let version = info.fields["appversion"], let major = Int(version.split(separator: ".").first ?? ""), major >= 7 else { throw HallowGameStreamError.incompatible }
        let salt = try HallowGameStreamIdentity.random(16), publicCertificate = try identity.exported(0)
        let parameters = ["devicename": deviceName, "updateState": "1"]
        @Sendable func args(_ values: [String: String]) -> [String: String] { parameters.merging(values, uniquingKeysWith: { _, r in r }) }
        do {
            async let response = call("pair", args(["phrase": "getservercert", "salt": salt.hallowHex, "clientcert": publicCertificate.hallowHex]), certificate: nil, timeout: 180)
            try await approve(pin)
            let first = try await response; try paired(first)
            let pem = try Data(hallowHex: first.fields["plaincert"] ?? "")
            let server = try HallowGameStreamIdentity.certificate(pem)
            let key = Data(HallowGameStreamIdentity.hash(salt + Data(pin.utf8)).prefix(16))
            let challenge = try HallowGameStreamIdentity.random(16)
            let second = try await call("pair", args(["clientchallenge": try HallowGameStreamIdentity.aes(challenge, key: key, encrypt: true).hallowHex]), certificate: nil); try paired(second)
            let encrypted = try Data(hallowHex: second.fields["challengeresponse"] ?? "", maximum: 48)
            guard encrypted.count == 48 else { throw HallowGameStreamError.malformed }
            let decrypted = try HallowGameStreamIdentity.aes(encrypted, key: key, encrypt: false)
            let serverHash = Data(decrypted.prefix(32)), serverChallenge = Data(decrypted.suffix(16))
            let clientSecret = try HallowGameStreamIdentity.random(16)
            let client = try HallowGameStreamIdentity.certificate(publicCertificate)
            let hash = HallowGameStreamIdentity.hash(serverChallenge + client.signature + clientSecret)
            let third = try await call("pair", args(["serverchallengeresp": try HallowGameStreamIdentity.aes(hash, key: key, encrypt: true).hallowHex]), certificate: nil); try paired(third)
            let secret = try Data(hallowHex: third.fields["pairingsecret"] ?? "", maximum: 528)
            guard secret.count == 272 || secret.count == 528 else { throw HallowGameStreamError.malformed }
            let serverSecret = Data(secret.prefix(16)), signature = Data(secret.dropFirst(16))
            guard HallowGameStreamIdentity.verify(serverSecret, signature: signature, certificate: pem),
                  HallowGameStreamIdentity.hash(challenge + server.signature + serverSecret).hallowConstantTimeEquals(serverHash) else { throw HallowGameStreamError.crypto }
            let signed = clientSecret + (try identity.sign(clientSecret))
            let fourth = try await call("pair", args(["clientpairingsecret": signed.hallowHex]), certificate: nil); try paired(fourth)
            let final = try await call("pair", args(["phrase": "pairchallenge"]), certificate: server.der); try paired(final)
            serverCertificate = server.der; return server.der
        } catch {
            // Cleanup targets only this HALLOW client ID; never unpair all users.
            _ = try? await call("unpair", certificate: nil, timeout: 3)
            throw error
        }
    }
    func apps() async throws -> [(id: String, title: String)] {
        guard !operation else { throw HallowGameStreamError.busy }
        guard let certificate = serverCertificate else { throw HallowGameStreamError.unpaired }
        return try await call("applist", certificate: certificate).apps
    }
    func launch(appID: String, width: Int = 1280, height: Int = 720, fps: Int = 120, resume: Bool = false) async throws -> HallowGameStreamLaunch {
        guard !operation else { throw HallowGameStreamError.busy }; operation = true; defer { operation = false }
        guard let certificate = serverCertificate else { throw HallowGameStreamError.unpaired }
        guard let id = Int(appID), id > 0, id <= Int32.max, [640,1280,1920].contains(width), height == width * 9 / 16, [30,60,90,120].contains(fps) else { throw HallowGameStreamError.malformed }
        let info = try await call("serverinfo", certificate: certificate)
        guard info.fields["PairStatus"] == "1", let version = info.fields["appversion"],
              let rawSupport = info.fields["ServerCodecModeSupport"], let support = Int32(rawSupport), support & 1 != 0 else { throw HallowGameStreamError.incompatible }
        let key = try HallowGameStreamIdentity.random(16), idBytes = try HallowGameStreamIdentity.random(4)
        let keyID = idBytes.reduce(UInt32(0)) { ($0 << 8) | UInt32($1) }
        let values = ["appid": appID, "mode": "\(width)x\(height)x\(fps)", "additionalStates": "1", "sops": "0",
            "rikey": key.hallowHex, "rikeyid": String(Int32(bitPattern: keyID)), "localAudioPlayMode": "0",
            "surroundAudioInfo": "196610", "remoteControllersBitmap": "1", "gcmap": "1", "gcpersist": "1", "corever": "1"]
        let response = try await call(resume ? "resume" : "launch", values, certificate: certificate, timeout: 60)
        guard response.fields[resume ? "resume" : "gamesession"] == "1", let rawURL = response.fields["sessionUrl0"],
              rawURL.utf8.count <= 256, let url = URLComponents(string: rawURL), ["rtspenc", "rtsp"].contains(url.scheme),
              url.host != nil, let port = url.port, (1...65535).contains(port), url.user == nil, url.password == nil,
              url.query == nil, url.fragment == nil else { throw HallowGameStreamError.malformed }
        return HallowGameStreamLaunch(rtspURL: rawURL, appVersion: version, codecSupport: support, inputKey: key,
            inputIV: idBytes + Data(repeating: 0, count: 12), width: width, height: height, fps: fps)
    }
    // Called only for this allocated worker/session; ordinary client disconnect
    // uses LiStopConnection and does not cancel a different user's running app.
    func cancelAllocatedGame() async throws {
        guard !operation else { throw HallowGameStreamError.busy }; operation = true; defer { operation = false }
        guard let certificate = serverCertificate else { throw HallowGameStreamError.unpaired }
        let reply = try await call("cancel", certificate: certificate)
        guard reply.fields["cancel"] == "1" else { throw HallowGameStreamError.malformed }
    }
}
