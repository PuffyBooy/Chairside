import CryptoKit
import Foundation
import LocalAuthentication
import Security

/// Etwas, das mit ECDSA P-256 / SHA-256 signiert (Format wie am Server: DER, Base64 im JSON).
public protocol Signierer: Sendable {
    /// Öffentlicher Schlüssel als DER (SubjectPublicKeyInfo).
    var publicKeyDER: Data { get }
    /// Signatur als DER. Kann nach Touch ID fragen, deshalb `async`.
    func signieren(_ daten: Data) async throws -> Data
}

/// Wo der private Schlüssel liegt. Wird in den Einstellungen angezeigt.
public enum Schluesselort: String, Sendable {
    /// Im Secure Enclave des Geräts, nie auslesbar. So soll es im Betrieb sein.
    case secureEnclave
    /// Als Software-Schlüssel im Schlüsselbund. Nur Notlösung (Simulator, unsignierte Entwicklungs-Builds).
    case schluesselbund
}

public enum SchluesselFehler: LocalizedError {
    case abgebrochen
    case nichtVerfuegbar(String)

    public var errorDescription: String? {
        switch self {
        case .abgebrochen: return "Touch ID abgebrochen."
        case let .nichtVerfuegbar(text): return text
        }
    }
}

// MARK: - Schlüsselbund

/// Kleine Hülle um den Schlüsselbund (generische Passwörter, nur dieses Gerät, nur entsperrt).
public enum Schluesselbund {
    static let dienst = "at.chairside.app"

    public static func speichern(_ daten: Data, konto: String) throws {
        loeschen(konto: konto)
        let abfrage: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: dienst,
            kSecAttrAccount as String: konto,
            kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
            kSecValueData as String: daten,
        ]
        let status = SecItemAdd(abfrage as CFDictionary, nil)
        guard status == errSecSuccess else {
            throw SchluesselFehler.nichtVerfuegbar("Schlüsselbund: Speichern fehlgeschlagen (\(status)).")
        }
    }

    public static func laden(konto: String) -> Data? {
        let abfrage: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: dienst,
            kSecAttrAccount as String: konto,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var ergebnis: CFTypeRef?
        guard SecItemCopyMatching(abfrage as CFDictionary, &ergebnis) == errSecSuccess else { return nil }
        return ergebnis as? Data
    }

    public static func loeschen(konto: String) {
        let abfrage: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: dienst,
            kSecAttrAccount as String: konto,
        ]
        SecItemDelete(abfrage as CFDictionary)
    }
}

// MARK: - Geräteschlüssel

/// Der Schlüssel, mit dem sich das Gerät beim Server ausweist (Plan 8.2). Einer pro Gerät,
/// beim Koppeln erzeugt. Wenn möglich im Secure Enclave.
public struct Geraeteschluessel: Signierer {
    static let konto = "geraeteschluessel"

    private enum Art { case enclave(SecureEnclave.P256.Signing.PrivateKey), software(P256.Signing.PrivateKey) }
    private let art: Art

    public var ort: Schluesselort {
        if case .enclave = art { return .secureEnclave }
        return .schluesselbund
    }

    public var publicKeyDER: Data {
        switch art {
        case let .enclave(k): return k.publicKey.derRepresentation
        case let .software(k): return k.publicKey.derRepresentation
        }
    }

    public func signieren(_ daten: Data) async throws -> Data {
        switch art {
        case let .enclave(k): return try k.signature(for: daten).derRepresentation
        case let .software(k): return try k.signature(for: daten).derRepresentation
        }
    }

    /// Vorhandenen Schlüssel laden. `nil`, wenn das Gerät noch nicht gekoppelt ist.
    public static func laden() -> Geraeteschluessel? {
        guard let gespeichert = Schluesselbund.laden(konto: konto), let art = gespeichert.first else { return nil }
        let rest = Data(gespeichert.dropFirst())
        if art == 1, let k = try? SecureEnclave.P256.Signing.PrivateKey(dataRepresentation: rest) {
            return Geraeteschluessel(art: .enclave(k))
        }
        if art == 2, let k = try? P256.Signing.PrivateKey(rawRepresentation: rest) {
            return Geraeteschluessel(art: .software(k))
        }
        return nil
    }

    /// Neuen Schlüssel erzeugen und speichern (ersetzt einen alten). Secure Enclave, wenn es geht.
    public static func erzeugen() throws -> Geraeteschluessel {
        if SecureEnclave.isAvailable, let k = try? SecureEnclave.P256.Signing.PrivateKey() {
            try Schluesselbund.speichern(Data([1]) + k.dataRepresentation, konto: konto)
            return Geraeteschluessel(art: .enclave(k))
        }
        let k = P256.Signing.PrivateKey()
        try Schluesselbund.speichern(Data([2]) + k.rawRepresentation, konto: konto)
        return Geraeteschluessel(art: .software(k))
    }

    public static func loeschen() { Schluesselbund.loeschen(konto: konto) }
}

// MARK: - Touch ID (nur Mac)

/// Touch-ID-Schlüssel einer Person auf diesem Mac (Plan 8.4). Jede Signatur verlangt den Finger.
/// Gespeichert wird: Server-ID des Schlüssels + Schlüsseldaten, je Kürzel.
public struct TouchIDSchluessel: Signierer {
    public let anmeldeschluesselId: String
    public let kuerzel: String
    private let enclaveDaten: Data?
    private let software: P256.Signing.PrivateKey?
    public let publicKeyDER: Data
    /// Grund, der im Touch-ID-Fenster steht.
    public var grund = "Bei Chairside anmelden"

    public var ort: Schluesselort { enclaveDaten != nil ? .secureEnclave : .schluesselbund }

    static func konto(_ kuerzel: String) -> String { "touchid.\(kuerzel)" }

    /// Ist auf diesem Gerät Touch ID (oder Face ID) eingerichtet?
    public static var verfuegbar: Bool {
        LAContext().canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: nil)
    }

    public func mitGrund(_ text: String) -> TouchIDSchluessel {
        var kopie = self
        kopie.grund = text
        return kopie
    }

    public func signieren(_ daten: Data) async throws -> Data {
        let kontext = LAContext()
        kontext.localizedReason = grund
        if let enclaveDaten {
            // Signieren mit Zugriffskontrolle blockiert, bis Touch ID durch ist: nicht auf dem Haupt-Thread.
            return try await Task.detached {
                do {
                    let k = try SecureEnclave.P256.Signing.PrivateKey(dataRepresentation: enclaveDaten, authenticationContext: kontext)
                    return try k.signature(for: daten).derRepresentation
                } catch let fehler as LAError where fehler.code == .userCancel || fehler.code == .appCancel || fehler.code == .systemCancel {
                    throw SchluesselFehler.abgebrochen
                }
            }.value
        }
        guard let software else { throw SchluesselFehler.nichtVerfuegbar("Kein Touch-ID-Schlüssel.") }
        // Notlösung ohne Secure Enclave: erst Touch ID, dann mit dem Software-Schlüssel signieren.
        do {
            _ = try await kontext.evaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, localizedReason: grund)
        } catch {
            throw SchluesselFehler.abgebrochen
        }
        return try software.signature(for: daten).derRepresentation
    }

    /// Gespeicherten Schlüssel einer Person laden.
    public static func laden(kuerzel: String) -> TouchIDSchluessel? {
        guard let gespeichert = Schluesselbund.laden(konto: konto(kuerzel)),
              let eintrag = try? JSONDecoder().decode(Gespeichert.self, from: gespeichert)
        else { return nil }
        if eintrag.art == "enclave", let k = try? SecureEnclave.P256.Signing.PrivateKey(dataRepresentation: eintrag.daten) {
            return TouchIDSchluessel(anmeldeschluesselId: eintrag.id, kuerzel: kuerzel, enclaveDaten: eintrag.daten,
                                     software: nil, publicKeyDER: k.publicKey.derRepresentation)
        }
        if eintrag.art == "software", let k = try? P256.Signing.PrivateKey(rawRepresentation: eintrag.daten) {
            return TouchIDSchluessel(anmeldeschluesselId: eintrag.id, kuerzel: kuerzel, enclaveDaten: nil,
                                     software: k, publicKeyDER: k.publicKey.derRepresentation)
        }
        return nil
    }

    /// Erzeugt einen neuen Schlüssel. Danach beim Server registrieren und mit `gespeichert(id:)` sichern.
    public static func neu(kuerzel: String) throws -> TouchIDSchluessel {
        if SecureEnclave.isAvailable {
            var fehler: Unmanaged<CFError>?
            if let zugriff = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
                                                             [.privateKeyUsage, .biometryCurrentSet], &fehler),
               let k = try? SecureEnclave.P256.Signing.PrivateKey(accessControl: zugriff) {
                return TouchIDSchluessel(anmeldeschluesselId: "", kuerzel: kuerzel, enclaveDaten: k.dataRepresentation,
                                         software: nil, publicKeyDER: k.publicKey.derRepresentation)
            }
        }
        let k = P256.Signing.PrivateKey()
        return TouchIDSchluessel(anmeldeschluesselId: "", kuerzel: kuerzel, enclaveDaten: nil,
                                 software: k, publicKeyDER: k.publicKey.derRepresentation)
    }

    /// Mit der Server-ID speichern.
    public func gespeichert(id: String) throws -> TouchIDSchluessel {
        let eintrag = Gespeichert(id: id, art: enclaveDaten != nil ? "enclave" : "software",
                                  daten: enclaveDaten ?? software?.rawRepresentation ?? Data())
        try Schluesselbund.speichern(try JSONEncoder().encode(eintrag), konto: Self.konto(kuerzel))
        return TouchIDSchluessel(anmeldeschluesselId: id, kuerzel: kuerzel, enclaveDaten: enclaveDaten,
                                 software: software, publicKeyDER: publicKeyDER)
    }

    public static func loeschen(kuerzel: String) { Schluesselbund.loeschen(konto: konto(kuerzel)) }

    private struct Gespeichert: Codable {
        let id: String
        let art: String
        let daten: Data
    }
}
