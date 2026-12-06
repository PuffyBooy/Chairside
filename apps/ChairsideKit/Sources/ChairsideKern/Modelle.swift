import Foundation

// Antworten der REST-API (schemas/openapi.json, server/chairside/api.py).
// Die JSON-Schlüssel sind snake_case; der Decoder in `ApiClient` wandelt sie in camelCase um.
// Felder, die die Apps (noch) nicht brauchen, sind weggelassen: Der Decoder ignoriert sie.

// MARK: - Kopplung und Anmeldung

/// Inhalt des QR-Codes beim Koppeln (Plan 8.2): `{"server": …, "code": …, "ca_sha256": …}`.
public struct KopplungsDaten: Codable, Equatable, Sendable {
    public var server: String
    public var code: String
    public var caSha256: String?

    public init(server: String, code: String, caSha256: String?) {
        self.server = server
        self.code = code
        self.caSha256 = caSha256
    }

    /// Liest den QR-Inhalt (JSON). Gibt `nil` zurück, wenn es kein Kopplungs-JSON ist.
    public static func ausQR(_ text: String) -> KopplungsDaten? {
        guard let daten = text.trimmingCharacters(in: .whitespacesAndNewlines).data(using: .utf8) else { return nil }
        return try? JSONCoding.decoder.decode(KopplungsDaten.self, from: daten)
    }
}

public struct KoppelAntwort: Decodable, Sendable {
    public let geraetId: String
    public let typ: String
    public let raumId: String?
    public let name: String
}

struct ChallengeAntwort: Decodable {
    let challenge: String
}

/// Eine Personenkachel am Anmeldebildschirm.
public struct Kachel: Codable, Identifiable, Hashable, Sendable {
    public let kuerzel: String
    public let anzeigename: String
    public var id: String { kuerzel }

    public init(kuerzel: String, anzeigename: String) {
        self.kuerzel = kuerzel
        self.anzeigename = anzeigename
    }
}

/// Die angemeldete Person (`GET /ich`).
public struct Ich: Codable, Equatable, Sendable {
    public let benutzerId: String
    public let kuerzel: String
    public let anzeigename: String
    public let rollen: [String]
    public let geraetId: String
    public let geraetTyp: String
    public let raumId: String?
    public let methode: String?
    public let einstellungen: Einstellungen?

    public var istArzt: Bool { rollen.contains("arzt") }
    public var istAssistenz: Bool { rollen.contains("assistenz") }
    public var istAdmin: Bool { rollen.contains("admin") }

    /// Rollenbezeichnung für die Seitenleiste.
    public var rollenText: String {
        if istArzt { return "Zahnärzt:in" }
        if istAssistenz { return "Assistenz" }
        if rollen.contains("verwaltung") { return "Verwaltung" }
        if istAdmin { return "Admin" }
        return ""
    }
}

/// Einstellungen einer Person (`PUT /ich/einstellungen`).
public struct Einstellungen: Codable, Equatable, Sendable {
    /// Was nach dem Stopp der Aufnahme passiert.
    public enum NachAufnahme: String, Codable, Sendable, CaseIterable {
        /// Gleich am Gerät im Raum Rückfragen beantworten und freigeben.
        case sofort
        /// Speichern, später am Mac prüfen und freigeben.
        case spaeter
    }

    public var nachAufnahme: NachAufnahme

    public init(nachAufnahme: NachAufnahme) { self.nachAufnahme = nachAufnahme }
}

public extension Ich {
    /// Standard, wenn der Server (noch) nichts liefert: gleich im Raum prüfen.
    var nachAufnahme: Einstellungen.NachAufnahme { einstellungen?.nachAufnahme ?? .sofort }
}

struct AnmeldeAntwort: Decodable {
    let token: String
    let ich: Ich

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Schluessel.self)
        token = try c.decode(String.self, forKey: .token)
        ich = try Ich(from: decoder)
    }

    enum Schluessel: String, CodingKey { case token }
}

struct AnmeldeschluesselAntwort: Decodable {
    let anmeldeschluesselId: String
}

// MARK: - Stammdaten

public struct Raum: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let name: String
}

public struct Benutzer: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let kuerzel: String
    public let anzeigename: String
    public let rollen: [String]
    public let aktiv: Bool
}

public struct Einwilligung: Codable, Hashable, Sendable {
    public let id: String
    public let umfang: [String: Bool]
}

public struct Patient: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let externeId: String
    public let anzeigename: String?
    public let geburtsjahr: Int?
    public let einwilligung: Einwilligung?

    public var name: String { anzeigename ?? externeId }
}

public struct TagesplanEintrag: Codable, Identifiable, Hashable, Sendable {
    public struct KurzBehandlung: Codable, Hashable, Sendable {
        public let id: String
        public let status: String
    }

    public let terminId: String
    public let beginn: String
    public let ende: String
    public let titel: String?
    public let behandlerId: String
    public let behandlerKuerzel: String?
    public let patient: Patient?
    public let behandlung: KurzBehandlung?

    public var id: String { terminId }
}

// MARK: - Behandlung

/// Status einer Behandlung (`GET /behandlungen/{id}`).
public struct Behandlung: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let status: String
    public let statusSeit: String
    public let version: Int
    public let patientId: String
    public let raumId: String
    public let behandlerId: String
    public let terminId: String?
    public let dauerMs: Int?
    public let offeneRueckfragen: Int
    public let hinweis: String?
    public let audioGeloescht: Bool
    public let inhalteGeloescht: Bool
    public let unterbrochen: Bool?
    public let aufgenommenS: Double?
    public let asrFehler: String?

    public var zustand: Behandlungsstatus { Behandlungsstatus(roh: status) }
}

/// Antwort auf `POST /behandlungen`: Status und das Aufnahme-Token (gilt nur für dieses Gerät und diese Behandlung).
public struct AngelegteBehandlung: Decodable, Sendable {
    public let behandlung: Behandlung
    public let aufnahmeToken: String

    public init(from decoder: Decoder) throws {
        behandlung = try Behandlung(from: decoder)
        let c = try decoder.container(keyedBy: Schluessel.self)
        aufnahmeToken = try c.decode(String.self, forKey: .aufnahmeToken)
    }

    enum Schluessel: String, CodingKey { case aufnahmeToken }
}

// MARK: - Entwurf (server/chairside/schemas/eintrag.schema.json)

public struct Beleg: Codable, Hashable, Sendable {
    public let abschnitt: String
    public let zitat: String
}

public struct TextFeld: Codable, Hashable, Sendable {
    public let text: String
    public let belege: [Beleg]
}

public struct Befund: Codable, Hashable, Sendable {
    public let zahnFdi: String?
    public let flaechen: [String]
    public let beschreibung: String
    public let belege: [Beleg]
}

public struct Anaesthesie: Codable, Hashable, Sendable {
    public let art: String?
    public let praeparat: String?
    public let menge: String?
}

public struct Therapie: Codable, Hashable, Sendable {
    public let typ: String
    public let zahnFdi: String?
    public let flaechen: [String]
    public let material: String?
    public let anaesthesie: Anaesthesie?
    public let beschreibung: String
    public let belege: [Beleg]
}

public struct Aufklaerung: Codable, Hashable, Sendable {
    public let thema: String
    public let inhalt: String
    public let patientReaktion: String?
    public let belege: [Beleg]
}

public struct Folgetermin: Codable, Hashable, Sendable {
    public let wann: String
    public let zweck: String?
    public let belege: [Beleg]
}

public struct NichtZuordenbar: Codable, Hashable, Sendable {
    public let abschnitt: String
    public let zitat: String
    public let grund: String
}

public struct Eintrag: Codable, Hashable, Sendable {
    public let schemaVersion: String
    public let anlass: TextFeld?
    public let anamneseAenderungen: [TextFeld]
    public let befunde: [Befund]
    public let therapie: [Therapie]
    public let aufklaerung: [Aufklaerung]
    public let folgetermin: Folgetermin?
    public let nichtZuordenbar: [NichtZuordenbar]
}

public struct Leistung: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let position: String
    public let anzahl: Int
    public let zahnFdi: String?
    public let regelId: String?
    public let status: String

    public var gestrichen: Bool { status == "gestrichen" }
}

public struct Entwurf: Codable, Hashable, Sendable {
    public let behandlungId: String
    public let version: Int
    public let status: String
    public let inhalt: Eintrag
    public let leistungen: [Leistung]
    public let offeneRueckfragen: Int
    public let hinweis: String?
    public let karteiText: String
}

// MARK: - Rückfragen

/// Ein Zitat aus dem Gespräch mit Zeitstempel (`zeit`, z. B. „03:12“).
public struct Zitat: Codable, Hashable, Sendable {
    public let abschnitt: String
    public let zitat: String
    public let zeit: String?
}

public struct Rueckfrage: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let nr: Int
    public let typ: String
    public let regel: String?
    public let feld: String
    public let frage: String
    public let zitate: [Zitat]
    public let knoepfe: [String]
    public let beantwortet: Bool
    public let antwortArt: String?
    public let antwort: String?

    /// Ob die Antwort ein Freitext sein darf, den der Server ins Feld übernimmt (Zahn, Flächen).
    public var erlaubtFreitext: Bool { typ == "zahn_unklar" || typ == "flaeche_unklar" }

    /// Beschriftung für den Freitext-Knopf.
    public var freitextBeschriftung: String { typ == "zahn_unklar" ? "Anderer Zahn" : "Flächen angeben" }
}

/// Mögliche Antworten (`POST …/rueckfragen/{id}/antwort`).
public enum AntwortArt: String, Codable, Sendable {
    case vorschlag
    case freitext
    case nichtDokumentieren = "nicht_dokumentieren"
    case bestaetigt
}

public struct AntwortErgebnis: Decodable, Sendable {
    public let rueckfragen: [Rueckfrage]
    public let status: Behandlung
}

// MARK: - Freigabe und Übergabe

public struct FreigabeChallenge: Decodable, Sendable {
    public let challenge: String
    public let entwurfVersion: Int
    public let eintragSha256: String
    public let karteiText: String
    /// Genau diese Zeichenkette (UTF-8) wird mit dem Touch-ID-Schlüssel signiert.
    public let zuSignieren: String
}

public struct FreigabeErgebnis: Decodable, Sendable {
    public let freigabeId: String
    public let eintragSha256: String
    public let status: Behandlung
}

public struct KarteiText: Decodable, Sendable {
    public let behandlungId: String
    public let freigegeben: Bool
    public let text: String
}

// MARK: - JSON

public enum JSONCoding {
    public static var decoder: JSONDecoder {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }

    public static var encoder: JSONEncoder {
        let e = JSONEncoder()
        e.keyEncodingStrategy = .convertToSnakeCase
        e.outputFormatting = [.sortedKeys]
        return e
    }
}
