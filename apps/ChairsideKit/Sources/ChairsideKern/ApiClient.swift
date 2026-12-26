import CryptoKit
import Foundation

/// Fehler vom Server (application/problem+json) oder aus der Verbindung.
public struct ApiFehler: LocalizedError, Equatable, Sendable {
    public let status: Int
    public let code: String
    public let titel: String

    public init(status: Int, code: String, titel: String) {
        self.status = status
        self.code = code
        self.titel = titel
    }

    public var errorDescription: String? { titel }

    /// Sitzung abgelaufen oder ungültig: zurück zum Anmeldebildschirm.
    public var heisstAbmelden: Bool { status == 401 && ["nicht_angemeldet", "sitzung_abgelaufen", "sitzung_ungueltig"].contains(code) }

    static func aus(status: Int, daten: Data) -> ApiFehler {
        struct Problem: Decodable {
            let code: String?
            let title: String?
        }
        if let p = try? JSONDecoder().decode(Problem.self, from: daten), let code = p.code {
            return ApiFehler(status: status, code: code, titel: p.title ?? code)
        }
        if status == 422 {
            return ApiFehler(status: status, code: "validierung", titel: "Die Anfrage passt nicht zum API-Vertrag")
        }
        return ApiFehler(status: status, code: "http_\(status)", titel: "Server antwortet mit Fehler \(status)")
    }

    static func verbindung(_ fehler: Error) -> ApiFehler {
        let ns = fehler as NSError
        let text: String
        var code = "verbindung"
        switch ns.code {
        case NSURLErrorCannotConnectToHost, NSURLErrorCannotFindHost, NSURLErrorTimedOut:
            text = "Server nicht erreichbar. Läuft er, und ist das Gerät im Praxis-WLAN?"
        case NSURLErrorNotConnectedToInternet, NSURLErrorNetworkConnectionLost:
            text = "Keine Netzwerkverbindung."
        case NSURLErrorCancelled, NSURLErrorServerCertificateUntrusted, NSURLErrorSecureConnectionFailed:
            text = "Sichere Verbindung abgelehnt: Das Zertifikat passt nicht zum gekoppelten Server."
            code = "zertifikat"
        default:
            text = ns.localizedDescription
        }
        return ApiFehler(status: 0, code: code, titel: text)
    }
}

/// REST-Client für `/api/v1` (Plan 5). Fehler kommen als `ApiFehler`.
///
/// - `Authorization: Bearer <token>` für alles außer Kopplung und Anmeldung
/// - `Idempotency-Key` für Aufrufe, die etwas auslösen (Freigabe, Antwort, Übergabe)
/// - `If-Match` für Änderungen am Entwurf
public final class ApiClient: @unchecked Sendable {
    public let basis: URL
    public var token: String?
    /// Wird bei 401 (Sitzung abgelaufen) aufgerufen, damit die App zur Anmeldung zurückgeht.
    public var beiSitzungsende: (@Sendable () -> Void)?

    let session: URLSession
    private let pinning: PinningDelegate

    /// - Parameters:
    ///   - basis: z. B. `https://praxis-server.local:8443`
    ///   - caSha256: Fingerabdruck der Praxis-CA aus dem QR-Code. `nil` nur für `http://` beim Entwickeln.
    public init(basis: URL, caSha256: String?) {
        self.basis = basis
        pinning = PinningDelegate(caSha256: caSha256)
        let konfiguration = URLSessionConfiguration.ephemeral
        konfiguration.timeoutIntervalForRequest = 20
        konfiguration.requestCachePolicy = .reloadIgnoringLocalCacheData
        konfiguration.urlCache = nil
        session = URLSession(configuration: konfiguration, delegate: pinning, delegateQueue: nil)
    }

    deinit { session.invalidateAndCancel() }

    // MARK: Grundlage

    public struct Leer: Decodable, Sendable {}

    func url(_ pfad: String, abfrage: [String: String] = [:]) -> URL {
        var k = URLComponents(url: basis.appendingPathComponent("api/v1" + pfad), resolvingAgainstBaseURL: false)!
        if !abfrage.isEmpty {
            k.queryItems = abfrage.sorted { $0.key < $1.key }.map { URLQueryItem(name: $0.key, value: $0.value) }
        }
        return k.url!
    }

    func roh(_ methode: String, _ pfad: String, abfrage: [String: String] = [:], body: Data? = nil,
             idempotent: Bool = false, ifMatch: Int? = nil) async throws -> Data {
        var a = URLRequest(url: url(pfad, abfrage: abfrage))
        a.httpMethod = methode
        a.setValue("application/json", forHTTPHeaderField: "Accept")
        if let token { a.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        if let body {
            a.httpBody = body
            a.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        if idempotent { a.setValue(UUID().uuidString, forHTTPHeaderField: "Idempotency-Key") }
        if let ifMatch { a.setValue("\"\(ifMatch)\"", forHTTPHeaderField: "If-Match") }
        let daten: Data
        let antwort: URLResponse
        do {
            (daten, antwort) = try await session.data(for: a)
        } catch {
            throw ApiFehler.verbindung(error)
        }
        let status = (antwort as? HTTPURLResponse)?.statusCode ?? 0
        guard (200 ..< 300).contains(status) else {
            let fehler = ApiFehler.aus(status: status, daten: daten)
            if fehler.heisstAbmelden { beiSitzungsende?() }
            throw fehler
        }
        return daten
    }

    func json<T: Decodable>(_ methode: String, _ pfad: String, abfrage: [String: String] = [:], body: (any Encodable)? = nil,
                            idempotent: Bool = false, ifMatch: Int? = nil) async throws -> T {
        let koerper = try body.map { try JSONCoding.encoder.encode($0) }
        let daten = try await roh(methode, pfad, abfrage: abfrage, body: koerper, idempotent: idempotent, ifMatch: ifMatch)
        do {
            return try JSONCoding.decoder.decode(T.self, from: daten)
        } catch {
            throw ApiFehler(status: 0, code: "antwort_unerwartet",
                            titel: "Antwort des Servers passt nicht zur App-Version (\(pfad)). Server und App aktualisieren.")
        }
    }

    // MARK: Kopplung und Anmeldung

    public func koppeln(code: String, publicKeyDER: Data) async throws -> KoppelAntwort {
        struct A: Encodable { let code: String; let publicKey: String }
        return try await json("POST", "/geraete/koppeln", body: A(code: code, publicKey: publicKeyDER.base64EncodedString()))
    }

    public func kacheln(geraetId: String) async throws -> [Kachel] {
        try await json("GET", "/anmelden/kacheln", abfrage: ["geraet_id": geraetId])
    }

    func challenge(geraetId: String) async throws -> String {
        struct A: Encodable { let geraetId: String }
        let c: ChallengeAntwort = try await json("POST", "/anmelden/challenge", body: A(geraetId: geraetId))
        return c.challenge
    }

    /// Anmeldung mit PIN. Das Gerät beweist mit seinem Schlüssel, dass es gekoppelt ist.
    public func anmeldenPIN(geraetId: String, kuerzel: String, pin: String, geraet: Signierer) async throws -> Ich {
        token = nil
        let ch = try await challenge(geraetId: geraetId)
        let sig = try await geraet.signieren(Nachrichten.anmelden(challenge: ch))
        struct A: Encodable { let geraetId, kuerzel, pin, challenge, geraeteSignatur: String }
        let antwort: AnmeldeAntwort = try await json("POST", "/anmelden/pin", body: A(
            geraetId: geraetId, kuerzel: kuerzel, pin: pin, challenge: ch, geraeteSignatur: sig.base64EncodedString()))
        token = antwort.token
        return antwort.ich
    }

    /// Anmeldung mit Touch ID (Mac). `schluessel` fragt beim Signieren nach dem Finger.
    public func anmeldenTouchID(geraetId: String, anmeldeschluesselId: String, schluessel: Signierer) async throws -> Ich {
        token = nil
        let ch = try await challenge(geraetId: geraetId)
        let sig = try await schluessel.signieren(Nachrichten.anmelden(challenge: ch))
        struct A: Encodable { let geraetId, anmeldeschluesselId, challenge, signatur: String }
        let antwort: AnmeldeAntwort = try await json("POST", "/anmelden/touchid", body: A(
            geraetId: geraetId, anmeldeschluesselId: anmeldeschluesselId, challenge: ch, signatur: sig.base64EncodedString()))
        token = antwort.token
        return antwort.ich
    }

    /// Touch-ID-Schlüssel der angemeldeten Person für diesen Mac registrieren (braucht die PIN).
    public func anmeldeschluesselRegistrieren(publicKeyDER: Data, pin: String) async throws -> String {
        struct A: Encodable { let publicKey, pin: String }
        let a: AnmeldeschluesselAntwort = try await json("POST", "/anmeldeschluessel",
                                                          body: A(publicKey: publicKeyDER.base64EncodedString(), pin: pin))
        return a.anmeldeschluesselId
    }

    public func abmelden() async {
        _ = try? await roh("POST", "/abmelden")
        token = nil
    }

    public func ich() async throws -> Ich { try await json("GET", "/ich") }

    /// Eigene Einstellungen setzen. Antwort ist das aktualisierte `Ich`.
    public func einstellungenSetzen(_ e: Einstellungen) async throws -> Ich {
        try await json("PUT", "/ich/einstellungen", body: e)
    }

    // MARK: Stammdaten

    public func raeume() async throws -> [Raum] { try await json("GET", "/raeume") }
    public func benutzer() async throws -> [Benutzer] { try await json("GET", "/benutzer") }
    public func patient(_ id: String) async throws -> Patient { try await json("GET", "/patienten/\(id)") }

    public func tagesplan(raumId: String, datum: String? = nil) async throws -> [TagesplanEintrag] {
        try await json("GET", "/raeume/\(raumId)/tagesplan", abfrage: datum.map { ["datum": $0] } ?? [:])
    }

    public func systemKurz() async throws -> SystemKurz { try await json("GET", "/system/status") }

    // MARK: Patient:innen, Einwilligung, Kalender (Ärzt:innen, Assistenz, Verwaltung)

    /// Suche nach Name oder externer ID (höchstens 50 Treffer). Leer = die ersten 50.
    public func patienten(suche: String = "") async throws -> [Patient] {
        try await json("GET", "/patienten", abfrage: suche.isEmpty ? [:] : ["suche": suche])
    }

    public func patientAnlegen(externeId: String, anzeigename: String, geburtsjahr: Int?) async throws -> Patient {
        struct A: Encodable { let externeId, anzeigename: String; let geburtsjahr: Int? }
        return try await json("POST", "/patienten", body: A(externeId: externeId, anzeigename: anzeigename, geburtsjahr: geburtsjahr))
    }

    /// Einwilligung zur Aufnahme erfassen. `umfang` braucht mindestens `aufnahme`.
    public func einwilligungErfassen(patient: String, umfang: [String: Bool], form: EinwilligungsForm) async throws {
        struct A: Encodable { let umfang: [String: Bool]; let form: String }
        _ = try await roh("POST", "/patienten/\(patient)/einwilligungen",
                          body: try JSONCoding.encoder.encode(A(umfang: umfang, form: form.rawValue)))
    }

    /// Widerruf: Der Server bricht alle nicht freigegebenen Behandlungen der Person ab und löscht deren Audio.
    public func einwilligungWiderrufen(_ id: String) async throws {
        _ = try await roh("POST", "/einwilligungen/\(id)/widerruf")
    }

    public func terminAnlegen(patient: String, raum: String, behandler: String, beginn: Date, ende: Date,
                              titel: String?) async throws -> String {
        struct A: Encodable { let patientId, raumId, behandlerId, beginn, ende: String; let titel: String? }
        struct Id: Decodable { let id: String }
        let a = A(patientId: patient, raumId: raum, behandlerId: behandler,
                  beginn: Zeit.iso(beginn), ende: Zeit.iso(ende), titel: titel)
        let antwort: Id = try await json("POST", "/termine", body: a)
        return antwort.id
    }

    public func terminStornieren(_ id: String) async throws {
        _ = try await roh("POST", "/termine/\(id)/stornieren")
    }

    /// Behandlungen einer Person (Akte), neueste zuerst.
    public func behandlungen(patient: String) async throws -> [Behandlung] {
        try await json("GET", "/behandlungen", abfrage: ["patient": patient])
    }

    /// Nur im Testmodus: Behandlung zum Termin anlegen und ein Beispiel-Transkript statt einer Aufnahme einspielen.
    public func beispielgespraech(termin: String) async throws -> Behandlung {
        struct A: Encodable { let terminId: String }
        return try await json("POST", "/test/beispielgespraech", body: A(terminId: termin))
    }

    // MARK: Verwaltung (Admin)

    public func raumAnlegen(name: String) async throws -> Raum {
        struct A: Encodable { let name: String }
        return try await json("POST", "/raeume", body: A(name: name))
    }

    public func benutzerAnlegen(anzeigename: String, kuerzel: String, rollen: [String], pin: String) async throws {
        struct A: Encodable { let anzeigename, kuerzel: String; let rollen: [String]; let pin: String }
        _ = try await roh("POST", "/benutzer", body: try JSONCoding.encoder.encode(
            A(anzeigename: anzeigename, kuerzel: kuerzel, rollen: rollen, pin: pin)))
    }

    public func pinZuruecksetzen(benutzer: String, pin: String) async throws {
        struct A: Encodable { let pin: String }
        _ = try await roh("POST", "/benutzer/\(benutzer)/pin-zuruecksetzen", body: try JSONCoding.encoder.encode(A(pin: pin)))
    }

    public func entsperren(benutzer: String) async throws {
        _ = try await roh("POST", "/benutzer/\(benutzer)/entsperren")
    }

    public func deaktivieren(benutzer: String) async throws {
        _ = try await roh("POST", "/benutzer/\(benutzer)/deaktivieren")
    }

    public func geraete() async throws -> [Geraet] { try await json("GET", "/geraete") }

    /// Einmal-Code zum Koppeln (gilt einige Minuten). `typ`: `ipad` (braucht Raum) oder `mac` (mit Raum = iMac im Raum).
    public func kopplungscode(typ: String, name: String, raum: String?) async throws -> Kopplungscode {
        struct A: Encodable { let typ, name: String; let raumId: String? }
        return try await json("POST", "/geraete/kopplungscode", body: A(typ: typ, name: name, raumId: raum))
    }

    public func geraetWiderrufen(_ id: String) async throws {
        _ = try await roh("POST", "/geraete/\(id)/widerrufen")
    }

    // MARK: Aufgaben für die Assistenz (entstehen bei der Freigabe)

    /// Offene (Standard) oder erledigte Aufgaben.
    public func aufgaben(erledigt: Bool = false) async throws -> [Aufgabe] {
        try await json("GET", "/aufgaben", abfrage: ["status": erledigt ? "erledigt" : "offen"])
    }

    /// Abhaken oder wieder öffnen.
    public func aufgabeSetzen(_ id: String, erledigt: Bool) async throws -> Aufgabe {
        struct A: Encodable { let erledigt: Bool }
        return try await json("POST", "/aufgaben/\(id)/erledigt", body: A(erledigt: erledigt))
    }

    // MARK: Zentrale: Leistungen, Lernen

    /// Leistungen freigegebener Einträge, Tage der Freigabe `von` bis einschließlich `bis` (höchstens 3 Monate).
    public func leistungen(von: Date, bis: Date) async throws -> [LeistungZeile] {
        try await json("GET", "/leistungen", abfrage: ["von": Zeit.isoTag(von), "bis": Zeit.isoTag(bis)])
    }

    /// Lern-Bausteine (nur Ärzt:innen). Der Server rechnet dabei neue Vorschläge aus den Korrekturen aus.
    public func lernbausteine() async throws -> [Lernbaustein] {
        try await json("GET", "/lernbausteine")
    }

    /// Wort direkt eintragen. Wirkt sofort (das Eintragen gilt als Zustimmung).
    public func lernbausteinAnlegen(wort: String) async throws -> Lernbaustein {
        struct A: Encodable { let typ: String; let wort: String }
        return try await json("POST", "/lernbausteine", body: A(typ: "vokabular", wort: wort))
    }

    /// `uebernehmen` oder `ablehnen` (Vorschlag), `entfernen` (aktives Wort).
    public func lernbausteinEntscheiden(_ id: String, aktion: String) async throws -> Lernbaustein {
        struct A: Encodable { let aktion: String }
        return try await json("POST", "/lernbausteine/\(id)/entscheiden", body: A(aktion: aktion))
    }

    /// Nur im Testmodus: Rollenspiel samt freigegebenem Eintrag als Golden-Set-Ordner ablegen.
    public func insGoldenSet(_ behandlung: String, szenario: Int?, notizen: String) async throws -> GoldenErgebnis {
        struct A: Encodable { let szenario: Int?; let notizen: String }
        return try await json("POST", "/test/behandlungen/\(behandlung)/golden", body: A(szenario: szenario, notizen: notizen))
    }

    // MARK: Behandlung, Entwurf, Rückfragen

    public func behandlungen(status: String? = nil, datum: String? = nil, behandler: String? = nil) async throws -> [Behandlung] {
        var abfrage: [String: String] = [:]
        if let status { abfrage["status"] = status }
        if let datum { abfrage["datum"] = datum }
        if let behandler { abfrage["behandler"] = behandler }
        return try await json("GET", "/behandlungen", abfrage: abfrage)
    }

    /// Behandlung zu einem Termin anlegen. Liefert das Aufnahme-Token für den WebSocket.
    public func behandlungAnlegen(terminId: String) async throws -> AngelegteBehandlung {
        struct A: Encodable { let terminId: String }
        return try await json("POST", "/behandlungen", body: A(terminId: terminId))
    }

    /// Aufnahme über REST beenden, falls der WebSocket nicht mehr erreichbar ist.
    public func stopp(_ id: String) async throws -> Behandlung {
        try await json("POST", "/behandlungen/\(id)/stopp", idempotent: true)
    }

    /// Sender vertauscht: welche Rolle auf welchem Kanal spricht (`arzt`, `patient`, `assistenz`, `unbekannt`).
    /// Gilt auch rückwirkend für schon erkannte Abschnitte. Nur bis kurz nach dem Stopp.
    public func kanaeleSetzen(_ id: String, links: String, rechts: String) async throws {
        struct A: Encodable { let L, R: String }
        let daten = try JSONEncoder().encode(A(L: links, R: rechts))
        _ = try await roh("PUT", "/behandlungen/\(id)/kanaele", body: daten)
    }

    /// Behandlung verwerfen (nur die eigene, vor der Freigabe). Löscht das Audio sofort.
    public func abbrechen(_ id: String, grund: String) async throws {
        struct A: Encodable { let grund: String }
        _ = try await roh("POST", "/behandlungen/\(id)/abbrechen", body: try JSONCoding.encoder.encode(A(grund: grund)))
    }

    /// Text eines Feldes ändern (JSON-Patch). `version` ist die Entwurfsversion, die man gesehen hat.
    public func entwurfAendern(_ id: String, version: Int, patch: [[String: String]]) async throws -> Entwurf {
        let daten = try JSONSerialization.data(withJSONObject: patch)
        let antwort = try await roh("PATCH", "/behandlungen/\(id)/entwurf", body: daten, ifMatch: version)
        do {
            return try JSONCoding.decoder.decode(Entwurf.self, from: antwort)
        } catch {
            throw ApiFehler(status: 0, code: "antwort_unerwartet", titel: "Antwort des Servers passt nicht zur App-Version.")
        }
    }

    /// WebSocket für die Live-Aufnahme (gleiche Sitzung, also gleiches Zertifikats-Pinning).
    public func aufnahmeSocket(behandlung: String, token: String) -> URLSessionWebSocketTask {
        var k = URLComponents(url: basis.appendingPathComponent("ws/aufnahme/\(behandlung)"), resolvingAgainstBaseURL: false)!
        k.scheme = basis.scheme == "https" ? "wss" : "ws"
        k.queryItems = [URLQueryItem(name: "aufnahme_token", value: token)]
        let task = session.webSocketTask(with: k.url!)
        task.maximumMessageSize = 1 << 20
        return task
    }

    /// WebSocket für Ereignisse (nur IDs und Status, Plan 5.4). Jede Nachricht heißt: etwas hat sich geändert.
    public func ereignisSocket(token: String) -> URLSessionWebSocketTask {
        var k = URLComponents(url: basis.appendingPathComponent("ws/ereignisse"), resolvingAgainstBaseURL: false)!
        k.scheme = basis.scheme == "https" ? "wss" : "ws"
        k.queryItems = [URLQueryItem(name: "token", value: token)]
        return session.webSocketTask(with: k.url!)
    }

    public func behandlung(_ id: String) async throws -> Behandlung { try await json("GET", "/behandlungen/\(id)") }
    public func entwurf(_ id: String) async throws -> Entwurf { try await json("GET", "/behandlungen/\(id)/entwurf") }
    public func rueckfragen(_ id: String) async throws -> [Rueckfrage] { try await json("GET", "/behandlungen/\(id)/rueckfragen") }

    public func beantworten(behandlung: String, rueckfrage: String, art: AntwortArt, wert: String?) async throws -> AntwortErgebnis {
        struct A: Encodable { let art: AntwortArt; let wert: String? }
        return try await json("POST", "/behandlungen/\(behandlung)/rueckfragen/\(rueckfrage)/antwort",
                              body: A(art: art, wert: wert), idempotent: true)
    }

    /// Leistung streichen (`gestrichen`) oder wieder aufnehmen (`vorgeschlagen`).
    public func leistungSetzen(behandlung: String, leistung: String, status: String) async throws -> Entwurf {
        struct A: Encodable { let status: String }
        return try await json("PATCH", "/behandlungen/\(behandlung)/leistungen/\(leistung)", body: A(status: status))
    }

    /// Nachhören (nur Ärzt:in): ein Abschnitt als WAV, 5 s davor, 2 s danach.
    public func abschnittAudio(behandlung: String, abschnitt: String) async throws -> Data {
        try await roh("GET", "/behandlungen/\(behandlung)/abschnitte/\(abschnitt)/audio")
    }

    // MARK: Freigabe und Übergabe

    public func freigabeChallenge(_ id: String) async throws -> FreigabeChallenge {
        try await json("POST", "/behandlungen/\(id)/freigabe/challenge")
    }

    /// Freigabe mit Touch ID: signiert `zu_signieren` (Hash des Eintrags + Challenge).
    public func freigebenTouchID(_ id: String, challenge c: FreigabeChallenge, schluessel: Signierer) async throws -> FreigabeErgebnis {
        let sig = try await schluessel.signieren(Data(c.zuSignieren.utf8))
        struct A: Encodable { let entwurfVersion: Int; let challenge, methode, signatur: String }
        return try await json("POST", "/behandlungen/\(id)/freigabe", body: A(
            entwurfVersion: c.entwurfVersion, challenge: c.challenge, methode: "touchid", signatur: sig.base64EncodedString()),
            idempotent: true)
    }

    public func freigebenPIN(_ id: String, challenge c: FreigabeChallenge, pin: String) async throws -> FreigabeErgebnis {
        struct A: Encodable { let entwurfVersion: Int; let challenge, methode, pin: String }
        return try await json("POST", "/behandlungen/\(id)/freigabe", body: A(
            entwurfVersion: c.entwurfVersion, challenge: c.challenge, methode: "pin", pin: pin), idempotent: true)
    }

    public func karteiText(_ id: String) async throws -> KarteiText { try await json("GET", "/behandlungen/\(id)/kartei-text") }

    /// Arztbrief-Entwurf aus dem freigegebenen Eintrag (nur Urologie, sonst 404).
    public func arztbrief(_ id: String) async throws -> Arztbrief { try await json("GET", "/behandlungen/\(id)/arztbrief") }

    /// „In die Ordinationssoftware eingefügt“: Der Server löscht danach sofort das Audio.
    public func uebergabeBestaetigen(_ id: String) async throws -> Behandlung {
        try await json("POST", "/behandlungen/\(id)/uebergabe/bestaetigen", idempotent: true)
    }
}

/// Zeichenketten, die signiert werden (server/chairside/auth.py). Müssen byte-genau passen.
public enum Nachrichten {
    public static func anmelden(challenge: String) -> Data { Data("chairside-anmelden|\(challenge)".utf8) }
}

/// Fingerabdruck eines Zertifikats wie am Server: SHA-256 über DER, klein geschrieben, hex.
public func sha256Hex(_ daten: Data) -> String {
    SHA256.hash(data: daten).map { String(format: "%02x", $0) }.joined()
}

/// Bereinigt einen eingetippten Fingerabdruck („AB:CD …“ → „abcd…“).
public func normalisiereFingerabdruck(_ text: String) -> String {
    text.lowercased().filter { $0.isHexDigit }
}
