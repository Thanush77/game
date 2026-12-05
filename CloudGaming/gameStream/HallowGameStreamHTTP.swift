// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Security

struct HallowGameStreamEndpoint {
    let host: String, httpPort: Int, httpsPort: Int
    init(host: String, httpPort: Int = 47989, httpsPort: Int = 47984) throws {
        guard !host.isEmpty, host.utf8.count <= 253, !host.contains(where: { $0.isWhitespace }),
              !host.contains("/"), !host.contains("@"), !host.contains("?"), !host.contains("#"),
              (1...65535).contains(httpPort), (1...65535).contains(httpsPort) else { throw HallowGameStreamError.malformed }
        var check = URLComponents(); check.scheme = "https"; check.host = host; check.port = httpsPort
        guard check.url != nil else { throw HallowGameStreamError.malformed }
        self.host = host; self.httpPort = httpPort; self.httpsPort = httpsPort
    }
}

final class HallowGameStreamHTTP: HallowGameStreamTransport {
    private let endpoint: HallowGameStreamEndpoint, identity: SecIdentity?
    init(endpoint: HallowGameStreamEndpoint, identity: SecIdentity?) { self.endpoint = endpoint; self.identity = identity }
    func request(_ path: String, query: [String: String], certificate: Data?, timeout: TimeInterval) async throws -> Data {
        let secure = certificate != nil
        guard ["serverinfo","pair","unpair","applist","launch","resume","cancel"].contains(path),
              (1...180).contains(timeout), query.count <= 24,
              query.allSatisfy({ !$0.key.isEmpty && $0.key.utf8.count <= 64 && $0.value.utf8.count <= 32768 }),
              secure || ["serverinfo","pair","unpair"].contains(path) else { throw HallowGameStreamError.malformed }
        // Only pairchallenge may use TLS on /pair. Pairing bootstrap sends
        // public certificates/challenges over the protocol's HTTP endpoint.
        if path == "pair", (query["phrase"] == "pairchallenge") != secure { throw HallowGameStreamError.malformed }
        if secure, certificate!.isEmpty || certificate!.count > 16384 { throw HallowGameStreamError.malformed }
        var components = URLComponents(); components.scheme = secure ? "https" : "http"
        components.host = endpoint.host; components.port = secure ? endpoint.httpsPort : endpoint.httpPort
        components.path = "/" + path
        components.queryItems = query.sorted(by: { $0.key < $1.key }).map { URLQueryItem(name: $0.key, value: $0.value) }
        guard let url = components.url, url.absoluteString.utf8.count <= 65536 else { throw HallowGameStreamError.malformed }
        let config = URLSessionConfiguration.ephemeral
        config.urlCache = nil; config.httpCookieStorage = nil; config.httpShouldSetCookies = false
        config.urlCredentialStorage = nil; config.httpMaximumConnectionsPerHost = 1
        config.timeoutIntervalForRequest = timeout; config.timeoutIntervalForResource = timeout
        config.tlsMinimumSupportedProtocolVersion = .TLSv12
        let delegate = Trust(endpoint: endpoint, certificate: certificate, identity: identity)
        let session = URLSession(configuration: config, delegate: delegate, delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        var request = URLRequest(url: url); request.timeoutInterval = timeout
        request.cachePolicy = .reloadIgnoringLocalAndRemoteCacheData
        do {
            let (stream, response) = try await session.bytes(for: request,delegate:delegate)
            guard let response = response as? HTTPURLResponse, response.statusCode == 200,
                  response.url?.host == url.host, response.url?.port == url.port, response.url?.scheme == url.scheme,
                  response.expectedContentLength <= 1_048_576 else { throw HallowGameStreamError.transport }
            var result = Data(), block = [UInt8](); block.reserveCapacity(4096)
            for try await byte in stream {
                try Task.checkCancellation()
                guard result.count + block.count < 1_048_576 else { throw HallowGameStreamError.malformed }
                block.append(byte)
                if block.count == 4096 { result.append(contentsOf: block); block.removeAll(keepingCapacity: true) }
            }
            result.append(contentsOf: block); return result
        } catch let error as HallowGameStreamError { throw error }
        catch is CancellationError { throw CancellationError() }
        catch { if Task.isCancelled { throw CancellationError() }; throw HallowGameStreamError.transport } // Never log URLs containing session input keys.
    }
    private final class Trust: NSObject, URLSessionDelegate, URLSessionTaskDelegate {
        let endpoint: HallowGameStreamEndpoint, certificate: Data?, identity: SecIdentity?
        private var verifiedServer = false
        init(endpoint: HallowGameStreamEndpoint, certificate: Data?, identity: SecIdentity?) {
            self.endpoint = endpoint; self.certificate = certificate; self.identity = identity
        }
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                        newRequest request: URLRequest, completionHandler: @Sendable @escaping (URLRequest?) -> Void) { completionHandler(nil) }
        func urlSession(_ session: URLSession, task:URLSessionTask, didReceive challenge:URLAuthenticationChallenge,
                        completionHandler:@Sendable @escaping (URLSession.AuthChallengeDisposition,URLCredential?) -> Void) {
            urlSession(session,didReceive:challenge,completionHandler:completionHandler)
        }
        func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                        completionHandler: @Sendable @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
            guard challenge.previousFailureCount == 0, challenge.protectionSpace.host == endpoint.host,
                  challenge.protectionSpace.port == endpoint.httpsPort, let expected = certificate else {
                completionHandler(.cancelAuthenticationChallenge, nil); return
            }
            switch challenge.protectionSpace.authenticationMethod {
            case NSURLAuthenticationMethodServerTrust:
                guard let trust = challenge.protectionSpace.serverTrust,
                      let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate], let leaf = chain.first,
                      (SecCertificateCopyData(leaf) as Data).hallowConstantTimeEquals(expected) else {
                    completionHandler(.cancelAuthenticationChallenge, nil); return
                }
                // Sunshine uses a paired self-signed identity. Its exact DER
                // pin was authenticated by the PIN/challenge protocol, rather
                // than the development Arena's separate CA/SAN trust policy.
                verifiedServer = true; completionHandler(.useCredential, URLCredential(trust: trust))
            case NSURLAuthenticationMethodClientCertificate:
                guard verifiedServer, let identity else { completionHandler(.cancelAuthenticationChallenge, nil); return }
                var certificate: SecCertificate?
                guard SecIdentityCopyCertificate(identity, &certificate) == errSecSuccess, let certificate else {
                    completionHandler(.cancelAuthenticationChallenge, nil); return
                }
                completionHandler(.useCredential, URLCredential(identity: identity, certificates: [certificate], persistence: .forSession))
            default: completionHandler(.cancelAuthenticationChallenge, nil)
            }
        }
    }
}

enum HallowGameStreamIdentityStore {
    private static let service = "local.PCGameRuntime.gamestream.identity"
    struct Stored: Codable { let clientID: String, password: String, bundle: Data }
    static func loadOrCreate() throws -> Stored {
        var query: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
            kSecAttrAccount as String: "client-v1", kSecReturnData as String: true, kSecMatchLimit as String: kSecMatchLimitOne]
        var result: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        if status == errSecSuccess {
            guard let data = result as? Data, data.count <= 65536 else { throw HallowGameStreamError.crypto }
            let stored = try JSONDecoder().decode(Stored.self, from: data)
            _ = try HallowGameStreamIdentity(bundle: stored.bundle, password: stored.password)
            return stored
        }
        guard status == errSecItemNotFound else { throw HallowGameStreamError.crypto }
        let identity = try HallowGameStreamIdentity(), password = try HallowGameStreamIdentity.random(24).hallowHex
        let stored = Stored(clientID: UUID().uuidString.replacingOccurrences(of: "-", with: ""), password: password,
                            bundle: try identity.exported(2, password: password))
        query.removeValue(forKey: kSecReturnData as String); query.removeValue(forKey: kSecMatchLimit as String)
        query[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        query[kSecValueData as String] = try JSONEncoder().encode(stored)
        guard SecItemAdd(query as CFDictionary, nil) == errSecSuccess else { throw HallowGameStreamError.crypto }
        return stored
    }
    static func tlsIdentity(_ stored: Stored) throws -> SecIdentity {
        var options: [String: Any] = [kSecImportExportPassphrase as String: stored.password]
        #if os(macOS)
        // Avoid importing diagnostic private keys into the user's login keychain
        // on the macOS14 development host; use injected protocol fixtures there.
        if #available(macOS 15, *) { options[kSecImportToMemoryOnly as String] = true }
        else { throw HallowGameStreamError.incompatible }
        #endif
        var items: CFArray?
        guard SecPKCS12Import(stored.bundle as CFData, options as CFDictionary, &items) == errSecSuccess,
              let dictionaries = items as? [[String: Any]], let raw = dictionaries.first?[kSecImportItemIdentity as String],
              CFGetTypeID(raw as CFTypeRef) == SecIdentityGetTypeID() else { throw HallowGameStreamError.crypto }
        return (raw as! SecIdentity)
    }
}
