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
    /// Aufgaben aus freigegebenen Einträgen sehen und abhaken (Ärzt:innen, Assistenz, Verwaltung).
    public var siehtAufgaben: Bool { rollen.contains { ["arzt", "assistenz", "verwaltung"].contains($0) } }
    /// Kalender und Patient:innen (anlegen, Einwilligung, Termine): dieselben Rollen wie bei den Aufgaben.
    public var siehtPatienten: Bool { siehtAufgaben }
    /// Behandlungen anlegen (Aufnahme, Beispielgespräch im Testmodus)
    public var darfBehandeln: Bool { istArzt || istAssistenz }
    public var istAdmin: Bool { rollen.contains("admin") }

    /// Rollenbezeichnung für die Seitenleiste.
    public func rollenText(_ fach: Fach) -> String {
        if istArzt { return fach.arztTitel }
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
    /// Nach zu vielen falschen PINs gesperrt (nur in `GET /benutzer`)
    public var gesperrt: Bool? = nil

    public var istArzt: Bool { rollen.contains("arzt") }

    /// „Zahnärzt:in, Admin“
    public func rollenText(_ fach: Fach) -> String {
        rollen.map { Benutzer.rollenName($0, fach) }.joined(separator: ", ")
    }

    public static let alleRollen = ["arzt", "assistenz", "verwaltung", "admin"]

    public static func rollenName(_ rolle: String, _ fach: Fach) -> String {
        switch rolle {
        case "arzt": return fach.arztTitel
        case "assistenz": return "Assistenz"
        case "verwaltung": return "Verwaltung"
        case "admin": return "Admin"
        default: return rolle
        }
    }
}

/// Gekoppeltes Gerät (`GET /geraete`, nur Admin).
public struct Geraet: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    /// `ipad` oder `mac`
    public let typ: String
    public let name: String
    public let raumId: String?
    public let gekoppeltAm: String?
    public let zuletztGesehen: String?
    public let widerrufen: Bool

    public var typText: String {
        if typ == "ipad" { return "iPad" }
        return raumId == nil ? "Mac (Zentrale)" : "iMac im Raum"
    }
}

/// Neuer Kopplungscode (`POST /geraete/kopplungscode`). `qr` ist der Inhalt für den QR-Code.
public struct Kopplungscode: Codable, Hashable, Sendable {
    public struct QR: Codable, Hashable, Sendable {
        public let server: String?
        public let code: String
        public let caSha256: String?
    }

    public let code: String
    public let laeuftAb: String
    public let qr: QR

    /// Kopplungs-JSON wie im QR-Code. `server` ersetzt die Adresse (z. B. `https://localhost:8443` für den
    /// Simulator auf demselben Mac).
    public func json(server: String? = nil) -> String {
        let d = KopplungsDaten(server: server ?? qr.server ?? "", code: code, caSha256: qr.caSha256)
        let e = JSONCoding.encoder
        guard let daten = try? e.encode(d), let text = String(data: daten, encoding: .utf8) else { return code }
        return text
    }
}

/// Kurzer Systemstatus (`GET /system/status`), für alle angemeldeten Personen.
public struct SystemKurz: Codable, Hashable, Sendable {
    public let version: String
    /// Server läuft als `chairside server testmodus`: Beispielgespräch statt Aufnahme möglich
    public var testmodus: Bool? = nil
    /// Fachversion des Servers; ältere Server liefern sie nicht
    public var fach: String? = nil

    public var fachversion: Fach { Fach(roh: fach) }
}

/// Einwilligung zur Aufnahme erfassen (`POST /patienten/{id}/einwilligungen`).
public enum EinwilligungsForm: String, CaseIterable, Identifiable, Sendable {
    case papierScan = "papier_scan"
    case ipadUnterschrift = "ipad_unterschrift"
    case ordinationssoftware

    public var id: String { rawValue }

    public var titel: String {
        switch self {
        case .papierScan: return "Auf Papier unterschrieben"
        case .ipadUnterschrift: return "Am iPad unterschrieben"
        case .ordinationssoftware: return "In der Ordinationssoftware erfasst"
        }
    }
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
    /// Nur in `GET /patienten/{id}`, nur für Ärzt:innen und Assistenz.
    public let letzteKurzfassung: LetzteKurzfassung?

    public var name: String { anzeigename ?? externeId }
}

/// „Letztes Mal“: Kurzfassung der letzten freigegebenen Behandlung (Schema 1.1).
public struct LetzteKurzfassung: Codable, Hashable, Sendable {
    public let datum: String
    public let text: String
    public let behandlerKuerzel: String?
}

public struct TagesplanEintrag: Codable, Identifiable, Hashable, Sendable {
    public struct KurzBehandlung: Codable, Hashable, Sendable {
        public let id: String
        public let status: String
    }

    public let terminId: String
    /// Neu im Kalender der Zentrale; ältere Server liefern ihn nicht
    public var raumId: String? = nil
    public let beginn: String
    public let ende: String
    public let titel: String?
    public let behandlerId: String
    public let behandlerKuerzel: String?
    public let patient: Patient?
    public let behandlung: KurzBehandlung?
    /// Was beim letzten Mal war (null für Verwaltung oder beim ersten Termin).
    public let letzteKurzfassung: LetzteKurzfassung?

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
    /// Wann die Behandlung angelegt wurde (ISO, UTC)
    public var erstelltAm: String? = nil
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
    /// Nur Anamnese der Urologie: `beschwerden`, `medikament`, `allergie`, `vorerkrankung` oder `sonstiges`
    public var art: String? = nil

    /// Überschrift einer Anamnese-Zeile, z. B. „Beschwerden“
    public var anamneseTitel: String {
        switch art {
        case "beschwerden": return "Beschwerden"
        case "medikament": return "Medikament"
        case "allergie": return "Allergie"
        case "vorerkrankung": return "Vorerkrankung"
        default: return "Anamnese"
        }
    }
}

public struct Befund: Codable, Hashable, Sendable {
    public let zahnFdi: String?
    public let flaechen: [String]
    public let beschreibung: String
    public let belege: [Beleg]
    /// Zahn nicht wörtlich im Satz, aus dem Gespräch davor übernommen (setzt die Prüfung am Server)
    public let zahnAngenommen: Bool?
    // Urologie
    public let untersuchung: String?
    public let organ: String?
    /// `links`, `rechts`, `beidseits` oder null (nicht gesagt)
    public let seite: String?
    public let messwerte: [Messwert]

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        zahnFdi = try c.decodeIfPresent(String.self, forKey: .zahnFdi)
        flaechen = try c.decodeIfPresent([String].self, forKey: .flaechen) ?? []
        beschreibung = try c.decode(String.self, forKey: .beschreibung)
        belege = try c.decode([Beleg].self, forKey: .belege)
        zahnAngenommen = try c.decodeIfPresent(Bool.self, forKey: .zahnAngenommen)
        untersuchung = try c.decodeIfPresent(String.self, forKey: .untersuchung)
        organ = try c.decodeIfPresent(String.self, forKey: .organ)
        seite = try c.decodeIfPresent(String.self, forKey: .seite)
        messwerte = try c.decodeIfPresent([Messwert].self, forKey: .messwerte) ?? []
    }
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
    /// wie bei `Befund`
    public let zahnAngenommen: Bool?
    // Urologie
    public let organ: String?
    public let seite: String?
    public let medikament: Medikament?

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        typ = try c.decode(String.self, forKey: .typ)
        zahnFdi = try c.decodeIfPresent(String.self, forKey: .zahnFdi)
        flaechen = try c.decodeIfPresent([String].self, forKey: .flaechen) ?? []
        material = try c.decodeIfPresent(String.self, forKey: .material)
        anaesthesie = try c.decodeIfPresent(Anaesthesie.self, forKey: .anaesthesie)
        beschreibung = try c.decode(String.self, forKey: .beschreibung)
        belege = try c.decode([Beleg].self, forKey: .belege)
        zahnAngenommen = try c.decodeIfPresent(Bool.self, forKey: .zahnAngenommen)
        organ = try c.decodeIfPresent(String.self, forKey: .organ)
        seite = try c.decodeIfPresent(String.self, forKey: .seite)
        medikament = try c.decodeIfPresent(Medikament.self, forKey: .medikament)
    }
}

/// Aufklärungsprotokoll (Schema 1.1): was zu einem Thema besprochen wurde, jeweils mit Zitat.
public struct Aufklaerung: Codable, Hashable, Sendable {
    public let thema: String
    public let inhalt: String
    public let risiken: [TextFeld]
    public let alternativen: [TextFeld]
    public let kosten: [TextFeld]
    public let fragen: [PatientenFrage]
    public let zustimmung: Zustimmung?
    public let belege: [Beleg]
    /// Nur in alten Entwürfen (Schema 1.0); der Server hebt sie beim Lesen an.
    public let patientReaktion: String?

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        thema = try c.decode(String.self, forKey: .thema)
        inhalt = try c.decode(String.self, forKey: .inhalt)
        risiken = try c.decodeIfPresent([TextFeld].self, forKey: .risiken) ?? []
        alternativen = try c.decodeIfPresent([TextFeld].self, forKey: .alternativen) ?? []
        kosten = try c.decodeIfPresent([TextFeld].self, forKey: .kosten) ?? []
        fragen = try c.decodeIfPresent([PatientenFrage].self, forKey: .fragen) ?? []
        zustimmung = try c.decodeIfPresent(Zustimmung.self, forKey: .zustimmung)
        belege = try c.decode([Beleg].self, forKey: .belege)
        patientReaktion = try c.decodeIfPresent(String.self, forKey: .patientReaktion)
    }
}

public struct PatientenFrage: Codable, Hashable, Sendable {
    public let frage: String
    public let antwort: String?
    public let belege: [Beleg]
}

public struct Zustimmung: Codable, Hashable, Sendable {
    /// `zugestimmt`, `abgelehnt` oder `bedenkzeit`
    public let ergebnis: String
    public let belege: [Beleg]

    public var text: String { Zustimmung.text(ergebnis) }

    public static func text(_ ergebnis: String) -> String {
        switch ergebnis {
        case "zugestimmt": return "Zugestimmt"
        case "abgelehnt": return "Abgelehnt"
        case "bedenkzeit": return "Bedenkzeit erbeten"
        default: return ergebnis
        }
    }
}

/// Auftrag im Entwurf (Schema 1.1). Wird erst bei der Freigabe zur `Aufgabe` in der Zentrale.
public struct EntwurfAufgabe: Codable, Hashable, Sendable {
    public let art: String
    public let text: String
    public let frist: String?
    public let belege: [Beleg]
}

/// Aufgabe für die Assistenz (`GET /aufgaben`). Ohne Zitate und ohne Transkript.
public struct Aufgabe: Codable, Identifiable, Hashable, Sendable {
    public struct PatientKurz: Codable, Hashable, Sendable {
        public let id: String
        public let externeId: String
        public let anzeigename: String?

        public var name: String { anzeigename ?? externeId }
    }

    public let id: String
    public let behandlungId: String
    public let art: String
    public let text: String
    public let frist: String?
    /// Terminvorschlag aus der gesagten Frist (YYYY-MM-DD), sonst null
    public let terminVon: String?
    public let terminBis: String?
    public let status: String
    public let erledigtAm: String?
    public let erledigtVonKuerzel: String?
    public let patient: PatientKurz
    public let behandlerKuerzel: String?
    public let datum: String

    public var erledigt: Bool { status == "erledigt" }
    public var artText: String { Aufgabe.artText(art) }

    public static func artText(_ art: String) -> String {
        switch art {
        case "termin": return "Termin"
        case "kostenvoranschlag": return "Kostenvoranschlag"
        case "labor": return "Labor"
        case "rezept": return "Rezept"
        case "ueberweisung": return "Überweisung"
        case "rueckruf": return "Rückruf"
        default: return "Sonstiges"
        }
    }

    public static func symbol(_ art: String) -> String {
        switch art {
        case "termin": return "calendar.badge.plus"
        case "kostenvoranschlag": return "eurosign.circle"
        case "labor": return "shippingbox"
        case "rezept": return "pills"
        case "ueberweisung": return "arrow.turn.up.right"
        case "rueckruf": return "phone"
        default: return "checklist"
        }
    }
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
    public let fach: Fach
    /// 2–3 Sätze oben im Eintrag (Schema 1.1)
    public let kurzfassung: TextFeld?
    public let anlass: TextFeld?
    public let anamneseAenderungen: [TextFeld]
    public let befunde: [Befund]
    /// Nur Urologie: ausgesprochene Diagnosen
    public let diagnosen: [Diagnose]
    public let therapie: [Therapie]
    public let aufklaerung: [Aufklaerung]
    public let folgetermin: Folgetermin?
    /// Aufträge für die Assistenz (Schema 1.1)
    public let aufgaben: [EntwurfAufgabe]
    public let nichtZuordenbar: [NichtZuordenbar]

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        schemaVersion = try c.decode(String.self, forKey: .schemaVersion)
        fach = Fach(roh: try c.decodeIfPresent(String.self, forKey: .fach))
        kurzfassung = try c.decodeIfPresent(TextFeld.self, forKey: .kurzfassung)
        anlass = try c.decodeIfPresent(TextFeld.self, forKey: .anlass)
        anamneseAenderungen = try c.decode([TextFeld].self, forKey: .anamneseAenderungen)
        befunde = try c.decode([Befund].self, forKey: .befunde)
        diagnosen = try c.decodeIfPresent([Diagnose].self, forKey: .diagnosen) ?? []
        therapie = try c.decode([Therapie].self, forKey: .therapie)
        aufklaerung = try c.decode([Aufklaerung].self, forKey: .aufklaerung)
        folgetermin = try c.decodeIfPresent(Folgetermin.self, forKey: .folgetermin)
        aufgaben = try c.decodeIfPresent([EntwurfAufgabe].self, forKey: .aufgaben) ?? []
        nichtZuordenbar = try c.decode([NichtZuordenbar].self, forKey: .nichtZuordenbar)
    }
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

    /// Ob die Antwort ein Freitext sein darf, den der Server ins Feld übernimmt (Zahn, Flächen, Messwert).
    public var erlaubtFreitext: Bool { ["zahn_unklar", "flaeche_unklar", "wert_unklar"].contains(typ) }

    /// Beschriftung eines Antwortknopfs (Zustimmung: „Bedenkzeit erbeten“ statt `bedenkzeit`).
    public func knopfTitel(_ knopf: String) -> String {
        switch typ {
        case "zustimmung_unklar": return Zustimmung.text(knopf)
        case "diagnose_unklar": return Diagnose.sicherheitText(knopf)
        case "seite_unklar": return knopf.prefix(1).uppercased() + knopf.dropFirst()
        default: return knopf
        }
    }

    /// Beschriftung für „so lassen“. Bei der Seite steht im Entwurf bewusst keine mehr, bis jemand antwortet.
    public var bestaetigenTitel: String { typ == "seite_unklar" ? "Ohne Seitenangabe" : "Ja, stimmt so" }

    /// Beschriftung für den Freitext-Knopf.
    public var freitextBeschriftung: String {
        switch typ {
        case "zahn_unklar": return "Anderer Zahn"
        case "wert_unklar": return "Anderer Wert"
        default: return "Flächen angeben"
        }
    }

    public var freitextPlatzhalter: String {
        switch typ {
        case "zahn_unklar": return "Zahn nach FDI, z. B. 36"
        case "wert_unklar": return "Zahl, z. B. 4,8"
        default: return "Flächen, z. B. MOD"
        }
    }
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

/// Briefentwurf an die Zuweiser:in (`GET …/arztbrief`, nur Urologie, erst nach der Freigabe).
public struct Arztbrief: Decodable, Sendable {
    public let behandlungId: String
    public let text: String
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

// MARK: - Zentrale: Leistungen, Lernen, Golden Set

/// Eine Leistung aus einem freigegebenen Eintrag (`GET /leistungen`). Ohne Zitate und ohne Inhalte des Eintrags.
public struct LeistungZeile: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let behandlungId: String
    public let position: String
    public let anzahl: Int
    public let zahnFdi: String?
    /// `vorgeschlagen`, `bestaetigt`, `manuell` oder `gestrichen`
    public let status: String
    public let regelId: String?
    public let freigegebenAm: String
    public let patient: Aufgabe.PatientKurz
    public let behandlerKuerzel: String

    public var gestrichen: Bool { status == "gestrichen" }
}

/// Lern-Baustein (`GET /lernbausteine`): bisher nur Wörter für die Spracherkennung (Typ `vokabular`).
/// Ein Wort wirkt erst, wenn eine Ärztin oder ein Arzt es übernommen hat.
public struct Lernbaustein: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let version: Int
    public let typ: String
    public let wort: String
    /// `korrektur:N` (aus N Korrekturen vorgeschlagen) oder `manuell:<benutzer>`
    public let herkunft: String
    /// `vorgeschlagen`, `aktiv`, `abgelehnt` oder `abgeloest`
    public let status: String
    public let entschiedenAm: String?

    /// Aus wie vielen Behandlungen der Vorschlag stammt (nur bei Vorschlägen aus Korrekturen).
    public var korrekturen: Int? {
        guard herkunft.hasPrefix("korrektur:") else { return nil }
        return Int(herkunft.dropFirst("korrektur:".count))
    }
}

/// Antwort auf `POST /test/behandlungen/{id}/golden`: wohin der Ordner geschrieben wurde.
public struct GoldenErgebnis: Codable, Hashable, Sendable {
    public let ordner: String
    public let name: String
}
