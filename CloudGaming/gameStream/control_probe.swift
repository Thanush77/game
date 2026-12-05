// SPDX-License-Identifier: GPL-3.0-or-later
// Explicit in-process protocol fixture, not Sunshine/GTA or provider execution.
import Foundation

private struct FailedCheck: Error { let message: String }
private func check(_ condition: Bool, _ message: String) throws { if !condition { throw FailedCheck(message: message) } }
private func rejected(_ action: () async throws -> Void) async throws {
    var failed = false; do { try await action() } catch { failed = true }
    try check(failed, "Negative control was accepted")
}

private actor HostFixture: HallowGameStreamTransport {
    let identity: HallowGameStreamIdentity, pem: Data, der: Data, signature: Data
    var key = Data(), clientPem = Data(), clientSignature = Data(), clientChallenge = Data(), clientHash = Data()
    let secret: Data, challenge: Data
    var paired = false, receivedClientSecret = false, plaintextLaunch = false, launches = 0, cancels = 0
    var salt = Data(), lastLaunch = [String: String]()
    let fault: String
    init(fault: String = "") throws {
        identity = try HallowGameStreamIdentity(); pem = try identity.exported(0)
        let certificate = try HallowGameStreamIdentity.certificate(pem); der = certificate.der; signature = certificate.signature
        secret = try HallowGameStreamIdentity.random(16); challenge = try HallowGameStreamIdentity.random(16); self.fault = fault
    }
    func approve(_ pin: String) throws {
        // An independent operator PIN is deliberately fixed, rather than trusting
        // the client's requested PIN. Wrong PIN must fail the crypto proof.
        guard pin.utf8.count == 4 else { throw HallowGameStreamError.malformed }
    }
    private func xml(_ fields: [String: String]) -> Data {
        Data(("<?xml version=\"1.0\" encoding=\"UTF-16\"?><root status_code=\"200\">" +
              fields.sorted(by: { $0.key < $1.key }).map { "<\($0.key)>\($0.value)</\($0.key)>" }.joined() + "</root>").utf8)
    }
    func request(_ path: String, query: [String: String], certificate: Data?, timeout: TimeInterval) async throws -> Data {
        try Task.checkCancellation()
        guard timeout <= 180, query["uniqueid"] == "0123456789abcdef0123456789abcdef" else { throw HallowGameStreamError.malformed }
        if let certificate { try check(certificate == der, "Unverified certificate used for protected request") }
        if path == "serverinfo" {
            return xml(["appversion": "7.1.431.-1", "PairStatus": paired ? "1" : "0", "ServerCodecModeSupport": "1"])
        }
        if path == "unpair" { paired = false; return xml(["unpaired": "1"]) }
        if path == "pair" {
            if query["phrase"] == "getservercert" {
                salt = try Data(hallowHex: query["salt"] ?? ""); try check(salt.count == 16, "Salt bound")
                clientPem = try Data(hallowHex: query["clientcert"] ?? "")
                clientSignature = try HallowGameStreamIdentity.certificate(clientPem).signature
                key = Data(HallowGameStreamIdentity.hash(salt + Data("1234".utf8)).prefix(16))
                return xml(["paired": "1", "plaincert": pem.hallowHex])
            }
            if let encrypted = query["clientchallenge"] {
                clientChallenge = try HallowGameStreamIdentity.aes(Data(hallowHex: encrypted), key: key, encrypt: false)
                let hash = HallowGameStreamIdentity.hash(clientChallenge + signature + secret)
                let response = try HallowGameStreamIdentity.aes(hash + challenge, key: key, encrypt: true)
                return xml(["paired": "1", "challengeresponse": fault == "short" ? "00" : response.hallowHex])
            }
            if let response = query["serverchallengeresp"] {
                clientHash = try HallowGameStreamIdentity.aes(Data(hallowHex: response), key: key, encrypt: false)
                var signed = try identity.sign(secret)
                if fault == "signature" { signed[0] ^= 1 }
                return xml(["paired": "1", "pairingsecret": (secret + signed).hallowHex])
            }
            if let response = query["clientpairingsecret"] {
                receivedClientSecret = true
                let bytes = try Data(hallowHex: response)
                try check(HallowGameStreamIdentity.verify(Data(bytes.prefix(16)), signature: Data(bytes.dropFirst(16)), certificate: clientPem), "Client signature")
                try check(HallowGameStreamIdentity.hash(challenge + clientSignature + bytes.prefix(16)) == clientHash, "Client challenge hash")
                return xml(["paired": "1"])
            }
            if query["phrase"] == "pairchallenge" {
                try check(certificate == der && receivedClientSecret, "Final pairing proof")
                if fault == "final" { throw HallowGameStreamError.transport }
                paired = true; return xml(["paired": "1"])
            }
        }
        guard paired, certificate == der else { throw HallowGameStreamError.unpaired }
        if path == "applist" { return Data("<root status_code=\"200\"><App><ID>1001</ID><AppTitle>Original &amp; Live</AppTitle></App></root>".utf8) }
        if path == "launch" || path == "resume" {
            plaintextLaunch = certificate == nil; lastLaunch = query; launches += 1
            try check(["1280x720x120", "1920x1080x120", "1280x720x90", "1280x720x60"].contains(query["mode"] ?? "") && query["surroundAudioInfo"] == "196610" && query["corever"] == "1", "Launch profile")
            try check((try Data(hallowHex: query["rikey"] ?? "")).count == 16, "Remote input key")
            return xml([path == "launch" ? "gamesession" : "resume": "1", "sessionUrl0": fault == "url" ? "https://unrelated.example/" : "rtspenc://127.0.0.1:48010"])
        }
        if path == "cancel" { cancels += 1; return xml(["cancel": "1"]) }
        throw HallowGameStreamError.malformed
    }
}

@main struct ControlProbe {
    static func main() async throws {
        let identity = try HallowGameStreamIdentity()
        let bundle = try identity.exported(2, password: "synthetic-fixture-only")
        let restored = try HallowGameStreamIdentity(bundle: bundle, password: "synthetic-fixture-only")
        try check(restored.exported(0) == identity.exported(0), "PKCS12 identity restore")
        let clientID = "0123456789abcdef0123456789abcdef"
        let fixture = try HostFixture()
        let control = try HallowGameStreamControl(transport: fixture, identity: identity, clientID: clientID, deviceName: "hallow-fixture")
        try await rejected { _ = try await control.apps() }
        let cert = try await control.pair(pin: "1234", approve: { try await fixture.approve($0) })
        try check(cert == fixture.der, "Paired pin")
        let apps = try await control.apps(); try check(apps.count == 1 && apps[0].title == "Original & Live", "App list")
        let launch = try await control.launch(appID: "1001")
        let parameters = await fixture.lastLaunch
        try check(launch.fps == 120 && parameters["mode"] == "1280x720x120", "Default target silently downgraded")
        try check(launch.inputKey.hallowHex == parameters["rikey"] && launch.inputKey.count == 16 && launch.inputIV.count == 16, "Launch key handoff")
        let keyID = launch.inputIV.prefix(4).reduce(UInt32(0)) { ($0 << 8) | UInt32($1) }
        try check(String(Int32(bitPattern: keyID)) == parameters["rikeyid"] && launch.inputIV.suffix(12).allSatisfy({ $0 == 0 }), "Network-order IV")
        let high = try await control.launch(appID: "1001", width: 1920, height: 1080, fps: 120)
        try check(high.fps == 120 && high.width == 1920, "1080p120 configuration")
        _ = try await control.launch(appID: "1001", fps: 90, resume: true)
        try check(await fixture.lastLaunch["mode"] == "1280x720x90", "Resume changed frame rate")
        _ = try await control.launch(appID: "1001", resume: true)
        try check(await fixture.lastLaunch["mode"] == "1280x720x120", "120-FPS resume changed frame rate")
        _ = try await control.launch(appID: "1001", fps: 60)
        try check(await fixture.lastLaunch["mode"] == "1280x720x60", "Explicit fallback changed")
        let before = await fixture.launches
        try await rejected { _ = try await control.launch(appID: "1001", fps: 121) }
        try check(await fixture.launches == before, "Invalid target reached host")
        try await control.cancelAllocatedGame()
        try check(await fixture.cancels == 1, "Explicit allocated game cancel")
        for fault in ["signature","short","final","wrong-pin"] {
            let bad = try HostFixture(fault: fault)
            let client = try HallowGameStreamControl(transport: bad, identity: identity, clientID: clientID, deviceName: "hallow-failure")
            try await rejected { _ = try await client.pair(pin: fault == "wrong-pin" ? "0000" : "1234", approve: { try await bad.approve($0) }) }
            try await rejected { _ = try await client.apps() }
            if fault != "final" { try check(await bad.receivedClientSecret == false, "Client secret disclosed before server proof") }
        }
        let malformedURL = try HostFixture(fault: "url")
        let urlClient = try HallowGameStreamControl(transport: malformedURL, identity: identity, clientID: clientID, deviceName: "hallow-url")
        _ = try await urlClient.pair(pin: "1234", approve: { try await malformedURL.approve($0) })
        try await rejected { _ = try await urlClient.launch(appID: "1001") }
        let badXML = ["<root></root>", "<root status_code=\"200\"><paired>1</paired><paired>0</paired></root>",
            "<!DOCTYPE root [<!ENTITY x SYSTEM \"file:///etc/passwd\">]><root status_code=\"200\">&x;</root>",
            "<root status_code=\"200\"><a><b><c><d>too deep</d></c></b></a></root>",
            "<root status_code=\"200\"><App><ID>1</ID><AppTitle>x</AppTitle></App><App><ID>1</ID><AppTitle>y</AppTitle></App></root>",
            String(repeating: "x", count: 1_048_577)]
        for value in badXML {
            var failed = false; do { _ = try HallowGameStreamXML(Data(value.utf8)) } catch { failed = true }
            try check(failed, "Malformed XML accepted")
        }
        // Compile the real URLSession transport. These local API checks reject
        // plaintext launch and invalid endpoints before opening a connection.
        let http = HallowGameStreamHTTP(endpoint: try HallowGameStreamEndpoint(host: "127.0.0.1"), identity: nil)
        try await rejected { _ = try await http.request("launch", query: [:], certificate: nil, timeout: 1) }
        try await rejected { _ = try await http.request("pair", query: ["phrase":"pairchallenge"], certificate: nil, timeout: 1) }
        print("{\"protocolFixture\":true,\"pairLaunchResumeCancel\":true,\"target120LaunchAndResume\":true,\"explicit60FallbackAnd90Resume\":true,\"invalidFPSRejectedBeforeLaunch\":true,\"wrongPINAndSignatureRejected\":true,\"malformedXMLCases\":6,\"pkcs12Restore\":true,\"liveSunshine\":false,\"keychainUsed\":false,\"phoneUsed\":false}")
    }
}
