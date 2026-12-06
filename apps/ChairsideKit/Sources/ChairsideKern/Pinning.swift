import Foundation
import Security

/// Prüft das Server-Zertifikat gegen die Praxis-CA, deren Fingerabdruck beim Koppeln im QR-Code steht
/// (Plan 8.2). Dem iPad/Mac wird nichts installiert, und keine andere CA wird akzeptiert.
///
/// Der Server schickt sein Zertifikat zusammen mit der CA (server.pem enthält beides). Die App sucht die
/// CA mit dem passenden Fingerabdruck in der Kette, setzt sie als einzigen Vertrauensanker und prüft dann
/// ganz normal (Signatur, Gültigkeit, Hostname).
final class PinningDelegate: NSObject, URLSessionDelegate {
    let caSha256: String?

    init(caSha256: String?) {
        self.caSha256 = caSha256.map(normalisiereFingerabdruck).flatMap { $0.isEmpty ? nil : $0 }
    }

    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              let vertrauen = challenge.protectionSpace.serverTrust
        else {
            completionHandler(.performDefaultHandling, nil)
            return
        }
        guard let caSha256, PinningDelegate.pruefe(vertrauen, caSha256: caSha256) else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        completionHandler(.useCredential, URLCredential(trust: vertrauen))
    }

    static func pruefe(_ vertrauen: SecTrust, caSha256: String) -> Bool {
        let kette = (SecTrustCopyCertificateChain(vertrauen) as? [SecCertificate]) ?? []
        guard let ca = kette.first(where: { sha256Hex(SecCertificateCopyData($0) as Data) == caSha256 }) else {
            return false
        }
        SecTrustSetAnchorCertificates(vertrauen, [ca] as CFArray)
        SecTrustSetAnchorCertificatesOnly(vertrauen, true)
        var fehler: CFError?
        return SecTrustEvaluateWithError(vertrauen, &fehler)
    }
}

/// Was nach dem Koppeln auf dem Gerät bleibt (keine Geheimnisse: der Schlüssel liegt im Schlüsselbund).
public struct Kopplung: Codable, Equatable, Sendable {
    public var server: String
    public var caSha256: String?
    public var geraetId: String
    public var typ: String
    public var raumId: String?
    public var name: String

    public init(server: String, caSha256: String?, geraetId: String, typ: String, raumId: String?, name: String) {
        self.server = server
        self.caSha256 = caSha256
        self.geraetId = geraetId
        self.typ = typ
        self.raumId = raumId
        self.name = name
    }

    static let schluessel = "chairside.kopplung"

    public static func laden() -> Kopplung? {
        guard let daten = UserDefaults.standard.data(forKey: schluessel) else { return nil }
        return try? JSONDecoder().decode(Kopplung.self, from: daten)
    }

    public func speichern() {
        UserDefaults.standard.set(try? JSONEncoder().encode(self), forKey: Self.schluessel)
    }

    public static func loeschen() {
        UserDefaults.standard.removeObject(forKey: schluessel)
    }

    /// Prüft die Server-Adresse. `http://` nur ohne Fingerabdruck und nur für localhost (Entwicklung).
    public static func serverURL(_ text: String, caSha256: String?) throws -> URL {
        var t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if !t.contains("://") { t = "https://" + t }
        guard let url = URL(string: t), let host = url.host, !host.isEmpty else {
            throw ApiFehler(status: 0, code: "adresse_ungueltig", titel: "Server-Adresse ungültig, z. B. https://praxis-server.local:8443")
        }
        let fp = caSha256.map(normalisiereFingerabdruck) ?? ""
        switch url.scheme {
        case "https":
            guard fp.count == 64 else {
                throw ApiFehler(status: 0, code: "fingerabdruck_fehlt",
                                titel: "Fingerabdruck der Praxis-CA fehlt oder ist unvollständig (64 Zeichen).")
            }
        case "http":
            guard ["localhost", "127.0.0.1"].contains(host) else {
                throw ApiFehler(status: 0, code: "unverschluesselt",
                                titel: "Ohne Verschlüsselung nur für localhost (Entwicklung). Bitte https verwenden.")
            }
        default:
            throw ApiFehler(status: 0, code: "adresse_ungueltig", titel: "Server-Adresse muss mit https:// beginnen.")
        }
        return url
    }
}
