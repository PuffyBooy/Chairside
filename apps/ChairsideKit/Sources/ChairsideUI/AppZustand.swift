import ChairsideKern
import Foundation
import Observation

/// Gemeinsamer Zustand beider Apps: Kopplung, Anmeldung, Praxis-Darstellung.
///
/// Ablauf: nicht gekoppelt → Kopplung → Anmeldebildschirm (Personenkacheln) → angemeldet.
/// Läuft die Sitzung ab (Server antwortet 401), geht es zurück zur Anmeldung.
@MainActor
@Observable
public final class AppZustand {
    public enum Phase: Equatable { case koppeln, anmelden, angemeldet }

    public private(set) var kopplung: Kopplung?
    public private(set) var ich: Ich?
    public private(set) var api: ApiClient?
    public var praxis: PraxisDarstellung {
        didSet { Self.speichere(praxis) }
    }

    /// Hinweis auf dem Anmeldebildschirm, z. B. „Sitzung abgelaufen“.
    public var anmeldeHinweis: String?

    public var phase: Phase {
        if kopplung == nil || api == nil { return .koppeln }
        return ich == nil ? .anmelden : .angemeldet
    }

    public var geraeteschluessel: Geraeteschluessel? { Geraeteschluessel.laden() }

    public init() {
        praxis = Self.ladePraxis()
        if let k = Kopplung.laden(), Geraeteschluessel.laden() != nil, let url = URL(string: k.server) {
            kopplung = k
            api = neuerClient(url, caSha256: k.caSha256)
        }
    }

    private func neuerClient(_ url: URL, caSha256: String?) -> ApiClient {
        let c = ApiClient(basis: url, caSha256: caSha256)
        c.beiSitzungsende = { [weak self] in
            Task { @MainActor in self?.sitzungAbgelaufen() }
        }
        return c
    }

    // MARK: Kopplung

    /// Koppelt dieses Gerät mit dem Zentralserver. Erzeugt dafür einen neuen Geräteschlüssel.
    public func koppeln(server: String, code: String, caSha256: String?) async throws {
        let fp = caSha256.map(normalisiereFingerabdruck).flatMap { $0.isEmpty ? nil : $0 }
        let url = try Kopplung.serverURL(server, caSha256: fp)
        let client = neuerClient(url, caSha256: fp)
        let schluessel = try Geraeteschluessel.erzeugen()
        let antwort: KoppelAntwort
        do {
            antwort = try await client.koppeln(code: code.trimmingCharacters(in: .whitespaces), publicKeyDER: schluessel.publicKeyDER)
        } catch {
            Geraeteschluessel.loeschen()
            throw error
        }
        let k = Kopplung(server: url.absoluteString, caSha256: fp, geraetId: antwort.geraetId, typ: antwort.typ,
                         raumId: antwort.raumId, name: antwort.name)
        k.speichern()
        kopplung = k
        api = client
        ich = nil
    }

    /// Gerät vergessen (z. B. nach Widerruf am Server). Danach muss neu gekoppelt werden.
    public func entkoppeln() {
        Kopplung.loeschen()
        Geraeteschluessel.loeschen()
        kopplung = nil
        api = nil
        ich = nil
    }

    // MARK: Anmeldung

    public func kacheln() async throws -> [Kachel] {
        guard let api, let kopplung else { return [] }
        do {
            return try await api.kacheln(geraetId: kopplung.geraetId)
        } catch let f as ApiFehler where f.code == "geraet_unbekannt" {
            entkoppeln()
            throw f
        }
    }

    public func anmeldenPIN(kuerzel: String, pin: String) async throws {
        guard let api, let kopplung, let schluessel = geraeteschluessel else { throw nichtGekoppelt }
        ich = try await api.anmeldenPIN(geraetId: kopplung.geraetId, kuerzel: kuerzel, pin: pin, geraet: schluessel)
        anmeldeHinweis = nil
        angemeldetGeradeEben()
    }

    public func touchIDSchluessel(fuer kuerzel: String) -> TouchIDSchluessel? {
        guard kopplung?.typ == "mac" else { return nil }
        return TouchIDSchluessel.laden(kuerzel: kuerzel)
    }

    public func anmeldenTouchID(kuerzel: String) async throws {
        guard let api, let kopplung, let schluessel = touchIDSchluessel(fuer: kuerzel) else { throw nichtGekoppelt }
        do {
            ich = try await api.anmeldenTouchID(geraetId: kopplung.geraetId, anmeldeschluesselId: schluessel.anmeldeschluesselId,
                                               schluessel: schluessel.mitGrund("Als \(kuerzel) bei Chairside anmelden"))
        } catch let f as ApiFehler where f.code == "anmeldung_fehlgeschlagen" {
            // Schlüssel am Server widerrufen oder Touch ID neu eingerichtet: Schlüssel vergessen, PIN nehmen
            TouchIDSchluessel.loeschen(kuerzel: kuerzel)
            throw ApiFehler(status: f.status, code: f.code, titel: "Touch ID passt nicht mehr. Bitte mit PIN anmelden und neu einrichten.")
        }
        anmeldeHinweis = nil
        angemeldetGeradeEben()
    }

    // MARK: Touch ID einrichten (Mac)

    /// Nach einer PIN-Anmeldung am Mac: anbieten, Touch ID einzurichten.
    public var touchIDAngebot = false
    /// Die PIN bleibt nur bis zur Entscheidung im Speicher (der Server verlangt sie zum Registrieren).
    @ObservationIgnored private var pinFuerEinrichtung: String?

    func touchIDAnbieten(pin: String) {
        guard let ich, kopplung?.typ == "mac", TouchIDSchluessel.verfuegbar,
              touchIDSchluessel(fuer: ich.kuerzel) == nil,
              !UserDefaults.standard.bool(forKey: "chairside.touchid.nie.\(ich.kuerzel)")
        else { return }
        pinFuerEinrichtung = pin
        touchIDAngebot = true
    }

    /// Antwort auf das Angebot. `nie` merkt sich die Ablehnung für diese Person auf diesem Mac.
    /// Gibt eine Fehlermeldung zurück, sonst `nil` (dann ist das Angebot erledigt).
    public func touchIDEntscheiden(einrichten: Bool, nie: Bool = false) async -> String? {
        if nie, let k = ich?.kuerzel {
            UserDefaults.standard.set(true, forKey: "chairside.touchid.nie.\(k)")
        }
        guard einrichten, let pin = pinFuerEinrichtung else {
            touchIDAngebotSchliessen()
            return nil
        }
        do {
            try await touchIDEinrichten(pin: pin)
            touchIDAngebotSchliessen()
            return nil
        } catch {
            return error.localizedDescription
        }
    }

    public func touchIDAngebotSchliessen() {
        pinFuerEinrichtung = nil
        touchIDAngebot = false
    }

    /// Touch ID für die angemeldete Person auf diesem Mac einrichten. Braucht die PIN (Server prüft sie).
    public func touchIDEinrichten(pin: String) async throws {
        guard let api, let ich, kopplung?.typ == "mac" else { throw nichtGekoppelt }
        let neu = try TouchIDSchluessel.neu(kuerzel: ich.kuerzel)
        let id = try await api.anmeldeschluesselRegistrieren(publicKeyDER: neu.publicKeyDER, pin: pin)
        _ = try neu.gespeichert(id: id)
    }

    /// Touch ID für die angemeldete Person auf diesem Mac entfernen (lokal).
    public func touchIDEntfernen() {
        guard let k = ich?.kuerzel else { return }
        TouchIDSchluessel.loeschen(kuerzel: k)
    }

    // MARK: Einstellungen

    /// „Nach der Aufnahme“: gleich am Raumgerät prüfen oder später am Mac. Gilt für die Person, auf allen Geräten.
    public func nachAufnahmeSetzen(_ wert: Einstellungen.NachAufnahme) async throws {
        guard let api else { throw nichtGekoppelt }
        ich = try await api.einstellungenSetzen(Einstellungen(nachAufnahme: wert))
    }

    public func abmelden() async {
        ereignisseStoppen()
        touchIDAngebotSchliessen()
        await api?.abmelden()
        ich = nil
    }

    private func sitzungAbgelaufen() {
        guard ich != nil else { return }
        ereignisseStoppen()
        ich = nil
        api?.token = nil
        anmeldeHinweis = "Sitzung abgelaufen. Bitte neu anmelden."
    }

    // MARK: Ereignisse (WebSocket statt ständigem Nachfragen)

    /// Zählt Ereignisse vom Server. Ansichten warten mit `warteAufAenderung` darauf und laden dann neu.
    public private(set) var ereignisZaehler = 0
    /// WebSocket steht: Ansichten fragen dann nur noch selten nach (Sicherheitsnetz).
    public private(set) var ereignisseVerbunden = false
    @ObservationIgnored private var ereignisTask: Task<Void, Never>?
    /// Letzte Bedienung (App-Sperre am iPad)
    public var letzteBedienung = Date()

    private func angemeldetGeradeEben() {
        letzteBedienung = Date()
        ereignisseStarten()
    }

    func ereignisseStarten() {
        ereignisTask?.cancel()
        guard let api, let token = api.token else { return }
        ereignisTask = Task { [weak self] in
            var pause = 1.0
            while !Task.isCancelled {
                let ws = api.ereignisSocket(token: token)
                ws.resume()
                do {
                    try await Self.ping(ws)
                    self?.ereignisseVerbunden = true
                    pause = 1
                    while !Task.isCancelled {
                        _ = try await ws.receive()
                        self?.ereignisZaehler += 1
                    }
                } catch {}
                ws.cancel(with: .goingAway, reason: nil)
                self?.ereignisseVerbunden = false
                try? await Task.sleep(for: .seconds(pause))
                pause = min(pause * 2, 30)
            }
        }
    }

    private static func ping(_ ws: URLSessionWebSocketTask) async throws {
        try await withCheckedThrowingContinuation { (c: CheckedContinuation<Void, Error>) in
            ws.sendPing { fehler in
                if let fehler { c.resume(throwing: fehler) } else { c.resume() }
            }
        }
    }

    func ereignisseStoppen() {
        ereignisTask?.cancel()
        ereignisTask = nil
        ereignisseVerbunden = false
    }

    /// Wartet, bis ein Ereignis kommt, höchstens 60 s (mit WebSocket) bzw. `sonst` (ohne).
    /// Für Schleifen, die eine Liste aktuell halten.
    public func warteAufAenderung(sonst: Duration) async {
        let start = ereignisZaehler
        let frist = ContinuousClock.now + (ereignisseVerbunden ? .seconds(60) : sonst)
        while !Task.isCancelled, ContinuousClock.now < frist, ereignisZaehler == start {
            try? await Task.sleep(for: .milliseconds(400))
        }
        // Mehrere Ereignisse kurz hintereinander zusammenfassen
        if ereignisZaehler != start { try? await Task.sleep(for: .milliseconds(300)) }
    }

    private var nichtGekoppelt: ApiFehler {
        ApiFehler(status: 0, code: "nicht_gekoppelt", titel: "Dieses Gerät ist nicht gekoppelt.")
    }

    // MARK: Praxis-Darstellung (bis der Server sie liefert, lokal)

    private static let praxisSchluessel = "chairside.praxis"

    private static func ladePraxis() -> PraxisDarstellung {
        guard let d = UserDefaults.standard.data(forKey: praxisSchluessel),
              let p = try? JSONDecoder().decode(PraxisDarstellung.self, from: d)
        else { return .standard }
        return p
    }

    private static func speichere(_ p: PraxisDarstellung) {
        UserDefaults.standard.set(try? JSONEncoder().encode(p), forKey: praxisSchluessel)
    }
}
