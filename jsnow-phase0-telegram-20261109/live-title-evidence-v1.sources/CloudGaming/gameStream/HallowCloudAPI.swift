// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit
import Security

enum HallowCloudError: Error, LocalizedError {
    case malformed, transport, unauthorized, unavailable, unsupported, missingParts, expired, uploadConflict
    var errorDescription: String? {
        switch self {
        case .unauthorized: return "Reconnect your Telegram account to continue."
        case .unavailable: return "The game service is not available yet. Please try again later."
        case .unsupported: return "This game is not supported by the service yet."
        case .missingParts: return "This game's upload has not finished connecting to the game service."
        case .uploadConflict: return "This game already has a different upload connected. Your originals have been kept."
        case .expired: return "Game preparation took too long. Please try again."
        default: return "The game could not connect. Please try again."
        }
    }
}

struct HallowCloudCredentials: CustomStringConvertible, CustomDebugStringConvertible {
    let url: URL, fingerprint: Data?
    fileprivate let token: String
    var description: String { "HallowCloudCredentials(redacted)" }
    var debugDescription: String { description }
    init(link: String, nonce: String) throws {
        struct Reply:Decodable { let v:Int, nonce:String, token:String, api:String; let cert_sha256:String? }
        guard link.utf8.count <= 16384, link.hasPrefix("HALLOW-LINK "),
              let bytes = String(link.dropFirst(12)).data(using: .utf8),
              let value = try? JSONDecoder().decode(Reply.self,from:bytes),
              value.v == 1, value.nonce == nonce,
              nonce.range(of: "^[A-Za-z0-9_-]{8,64}$", options: .regularExpression) != nil,
              value.token.range(of: "^[A-Za-z0-9_-]{32,128}$", options: .regularExpression) != nil,
              value.api.utf8.count <= 2048,
              let parts = URLComponents(string: value.api), parts.scheme == "https", let host = parts.host, !host.isEmpty,
              parts.user == nil, parts.password == nil, parts.query == nil, parts.fragment == nil,
              ["", "/"].contains(parts.path), parts.port.map({ (1...65535).contains($0) }) ?? true,
              let url = parts.url else { throw HallowCloudError.malformed }
        self.url = url; self.token = value.token
        if let pin = value.cert_sha256 {
            guard pin.range(of: "^[0-9a-f]{64}$", options: .regularExpression) != nil else { throw HallowCloudError.malformed }
            fingerprint = try Data(hallowHex: pin)
        } else { fingerprint = nil }
    }
}

protocol HallowCloudTransport {
    func request(_ method: String, path: String, body: Data?) async throws -> Data
}

final class HallowCloudHTTP: HallowCloudTransport {
    private let credentials: HallowCloudCredentials
    init(_ credentials: HallowCloudCredentials) { self.credentials = credentials }
    func request(_ method: String, path: String, body: Data?) async throws -> Data {
        guard ["GET","POST"].contains(method), path.hasPrefix("/v1/"), path.utf8.count <= 256,
              path.utf8.allSatisfy({ (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) || [45,46,47,95].contains($0) }),
              body.map({ $0.count <= (method=="POST" && path.hasSuffix("/handoff") ? 1_048_576:65536) }) ?? true else { throw HallowCloudError.malformed }
        var parts = URLComponents(url: credentials.url, resolvingAgainstBaseURL: false)!
        parts.path = path
        guard let url = parts.url else { throw HallowCloudError.malformed }
        let config = URLSessionConfiguration.ephemeral
        config.urlCache = nil; config.httpCookieStorage = nil; config.urlCredentialStorage = nil
        config.httpShouldSetCookies = false; config.tlsMinimumSupportedProtocolVersion = .TLSv12
        config.timeoutIntervalForRequest = 75; config.timeoutIntervalForResource = 75
        let delegate = Trust(host: parts.host!, port: parts.port ?? 443, fingerprint: credentials.fingerprint)
        let session = URLSession(configuration: config, delegate: delegate, delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalAndRemoteCacheData)
        request.httpMethod = method; request.httpBody = body
        request.setValue("Bearer " + credentials.token, forHTTPHeaderField: "Authorization")
        if body != nil { request.setValue("application/json", forHTTPHeaderField: "Content-Type") }
        do {
            let (stream, raw) = try await session.bytes(for: request,delegate:delegate)
            guard let response = raw as? HTTPURLResponse, response.url == url,
                  response.expectedContentLength <= 1_048_576 else { throw HallowCloudError.transport }
            var data = Data(); data.reserveCapacity(4096)
            for try await byte in stream {
                try Task.checkCancellation()
                guard data.count < 1_048_576 else { throw HallowCloudError.malformed }
                data.append(byte)
            }
            if response.statusCode == 401 { throw HallowCloudError.unauthorized }
            guard (200...299).contains(response.statusCode) else {
                // Deliberately discard server-provided error text/URLs/secrets.
                struct Envelope: Decodable { struct Failure: Decodable { let code: String }; let error: Failure }
                let code = (try? JSONDecoder().decode(Envelope.self,from:data))?.error.code ?? ""
                switch code {
                case "unknown_game": throw HallowCloudError.unsupported
                case "missing_parts", "not_uploaded": throw HallowCloudError.missingParts
                case "upload_conflict", "game_busy": throw HallowCloudError.uploadConflict
                case "no_hosts", "host_unavailable": throw HallowCloudError.unavailable
                default: throw HallowCloudError.transport
                }
            }
            return data
        } catch is CancellationError { throw CancellationError() }
        catch let error as HallowCloudError { throw error }
        catch { if Task.isCancelled { throw CancellationError() }; throw HallowCloudError.transport }
    }
    private final class Trust: NSObject, URLSessionDelegate, URLSessionTaskDelegate {
        let host: String, port: Int, fingerprint: Data?
        init(host: String, port: Int, fingerprint: Data?) { self.host = host; self.port = port; self.fingerprint = fingerprint }
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                        newRequest request: URLRequest, completionHandler: @Sendable @escaping (URLRequest?) -> Void) { completionHandler(nil) }
        func urlSession(_ session: URLSession, task:URLSessionTask, didReceive challenge:URLAuthenticationChallenge,
                        completionHandler:@Sendable @escaping (URLSession.AuthChallengeDisposition,URLCredential?) -> Void) {
            urlSession(session,didReceive:challenge,completionHandler:completionHandler)
        }
        func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                        completionHandler: @Sendable @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
            guard challenge.previousFailureCount == 0, challenge.protectionSpace.host == host,
                  challenge.protectionSpace.port == port,
                  challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
                  let trust = challenge.protectionSpace.serverTrust else { completionHandler(.cancelAuthenticationChallenge,nil); return }
            if let fingerprint {
                guard let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate], let leaf = chain.first,
                      Data(SHA256.hash(data: SecCertificateCopyData(leaf) as Data)).hallowConstantTimeEquals(fingerprint) else {
                    completionHandler(.cancelAuthenticationChallenge,nil); return
                }
                SecTrustSetPolicies(trust, SecPolicyCreateSSL(true,host as CFString))
                SecTrustSetAnchorCertificates(trust,[leaf] as CFArray)
                SecTrustSetAnchorCertificatesOnly(trust,true)
                guard SecTrustEvaluateWithError(trust,nil) else { completionHandler(.cancelAuthenticationChallenge,nil); return }
                completionHandler(.useCredential,URLCredential(trust:trust))
            } else { completionHandler(.performDefaultHandling,nil) }
        }
    }
}

struct HallowCloudGame: Decodable, Identifiable {
    let game: String, title: String, supported: Bool, ready: Bool, partsMissing: Int
    var id: String { game }
    enum CodingKeys: String,CodingKey { case game,title,supported,ready; case partsMissing = "parts_missing" }
}
struct HallowCloudLibrary: Decodable {
    let user: Int64, configuredWorkers: Int, games: [HallowCloudGame]
    enum CodingKeys: String,CodingKey { case user,games; case configuredWorkers = "configured_workers" }
}
struct HallowCloudSession: Decodable {
    struct Stream: Decodable { let address: String }
    let id: String, game: String, device: String, state: String, pairingName: String, app: String
    let stream: Stream?
    enum CodingKeys: String,CodingKey { case id,game,device,state,app,stream; case pairingName = "pairing_name" }
    func validate(game expectedGame: String, device expectedDevice: String) throws {
        guard id.range(of:"^[0-9a-f]{16}$",options:.regularExpression) != nil,
              game == expectedGame, device == expectedDevice, pairingName == "hallow-" + id,
              app == "HALLOW " + game,
              ["queued","allocating","starting_host","preparing","launching","waiting_for_client","streaming","reconnecting","ending","ended","failed"].contains(state) else { throw HallowCloudError.malformed }
        if let stream { _ = try HallowGameStreamEndpoint(host:stream.address) }
    }
}

final class HallowCloudAPI {
    private let transport: HallowCloudTransport
    let owner: Int64
    init(transport: HallowCloudTransport, owner: Int64) { self.transport=transport; self.owner=owner }
    private func call<T:Decodable>(_ method:String,_ path:String,_ body:[String:Any]? = nil) async throws -> T {
        let bytes = try body.map { try JSONSerialization.data(withJSONObject:$0) }
        let response = try await transport.request(method,path:path,body:bytes)
        guard response.count <= 1_048_576 else { throw HallowCloudError.malformed }
        return try JSONDecoder().decode(T.self,from:response)
    }
    static func validGame(_ game:String) -> Bool { game.range(of:"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$",options:.regularExpression) != nil && ![".",".."].contains(game) }
    func registerUpload(_ plan:HallowCloudUploadPlan) async throws -> HallowCloudUploadStatus {
        guard plan.owner==owner else { throw HallowCloudError.unauthorized }
        let data=try await transport.request("POST",path:"/v1/games/"+plan.game+"/handoff",body:plan.body)
        guard data.count<=1_048_576 else { throw HallowCloudError.malformed }
        let status=try JSONDecoder().decode(HallowCloudUploadStatus.self,from:data)
        try plan.validate(status);return status
    }
    func uploadStatus(game:String) async throws -> HallowCloudUploadStatus {
        guard Self.validGame(game) else { throw HallowCloudError.malformed }
        return try await call("GET","/v1/games/"+game)
    }
    func library() async throws -> HallowCloudLibrary {
        let value:HallowCloudLibrary = try await call("GET","/v1/library")
        guard owner > 0, value.user == owner, (0...10000).contains(value.configuredWorkers), value.games.count <= 512,
              Set(value.games.map(\.game)).count == value.games.count,
              value.games.allSatisfy({ Self.validGame($0.game) && !$0.title.isEmpty && $0.title.utf8.count <= 1024 && $0.partsMissing >= 0 }) else { throw HallowCloudError.malformed }
        return value
    }
    func start(game:String,device:String) async throws -> HallowCloudSession {
        guard Self.validGame(game), device.range(of:"^[A-Za-z0-9 _.-]{1,64}$",options:.regularExpression) != nil else { throw HallowCloudError.malformed }
        let value:HallowCloudSession = try await call("POST","/v1/sessions",["game":game,"device":device])
        try value.validate(game:game,device:device); return value
    }
    func session(_ old:HallowCloudSession) async throws -> HallowCloudSession {
        let value:HallowCloudSession = try await call("GET","/v1/sessions/"+old.id)
        try value.validate(game:old.game,device:old.device); guard value.id == old.id else { throw HallowCloudError.malformed }; return value
    }
    func pair(_ session:HallowCloudSession,pin:String) async throws {
        let value:HallowCloudSession = try await call("POST","/v1/sessions/"+session.id+"/pair",["pin":pin])
        try value.validate(game:session.game,device:session.device); guard value.id == session.id else { throw HallowCloudError.malformed }
    }
    func event(_ session:HallowCloudSession,name:String) async throws {
        let value:HallowCloudSession = try await call("POST","/v1/sessions/"+session.id+"/events",["event":name,"scope":"client callback; game/display qualification separate"])
        try value.validate(game:session.game,device:session.device); guard value.id == session.id else { throw HallowCloudError.malformed }
    }
    func heartbeat(_ session:HallowCloudSession,stats:[String:Any] = [:]) async throws -> String {
        struct Reply:Decodable { let state:String }
        let value:Reply = try await call("POST","/v1/sessions/"+session.id+"/heartbeat",["stats":stats]); return value.state
    }
    func end(_ session:HallowCloudSession) async throws {
        let value:HallowCloudSession = try await call("POST","/v1/sessions/"+session.id+"/end",["reason":"player disconnected"])
        try value.validate(game:session.game,device:session.device)
        guard value.id == session.id, ["ended","failed"].contains(value.state) else { throw HallowCloudError.transport }
    }
}
