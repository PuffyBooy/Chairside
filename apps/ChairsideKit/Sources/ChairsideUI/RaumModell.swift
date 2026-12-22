import ChairsideKern
import Foundation
import Observation

/// Ablauf am Raumgerät (iPad oder iMac im Behandlungsraum, nie beides):
/// Tagesplan → Aufnahme → je nach Einstellung der Ärztin / des Arztes gleich prüfen oder zurück zum Tagesplan.
@MainActor
@Observable
public final class RaumModell {
    public enum Schritt {
        case plan
        case aufnahme(AufnahmeModell)
        case pruefen(EintragModell)
    }

    public let api: ApiClient
    /// Wird nachgeführt, wenn die Person ihre Einstellungen ändert.
    public var ich: Ich
    public let raumId: String
    public var praxis: PraxisDarstellung

    public private(set) var termine: [TagesplanEintrag] = []
    public private(set) var schritt: Schritt = .plan
    /// Name des Schritts, für den Übergang zwischen Tagesplan, Aufnahme und Prüfen
    public var schrittName: String {
        switch schritt {
        case .plan: return "plan"
        case .aufnahme: return "aufnahme"
        case .pruefen: return "pruefen"
        }
    }

    public private(set) var startet = false
    public var auswahl: String?
    public var fehler: String?
    /// Kurzer Hinweis nach der Aufnahme, z. B. „Gespeichert, Prüfung später am Mac“.
    public var hinweis: String?

    @ObservationIgnored private var raum: Raum?
    @ObservationIgnored private var benutzer: [String: Benutzer] = [:]

    public init(api: ApiClient, ich: Ich, raumId: String, praxis: PraxisDarstellung) {
        self.api = api
        self.ich = ich
        self.raumId = raumId
        self.praxis = praxis
    }

    public var gewaehlt: TagesplanEintrag? { termine.first { $0.terminId == auswahl } }
    public var raumName: String { praxis.raumname(raum) }

    /// Läuft gerade eine Aufnahme auf diesem Gerät?
    public var nimmtAuf: Bool {
        if case let .aufnahme(a) = schritt { return a.phase != .fertig && a.phase != .verworfen }
        return false
    }

    // MARK: Gruppen für den Tagesplan

    public struct Gruppe: Identifiable {
        public let titel: String
        public let termine: [TagesplanEintrag]
        public var id: String { titel }
    }

    public var gruppen: [Gruppe] {
        let jetzt = Date()
        var erledigt: [TagesplanEintrag] = [], aktuell: [TagesplanEintrag] = [], spaeter: [TagesplanEintrag] = []
        for t in termine {
            let beginn = Zeit.lies(t.beginn) ?? jetzt
            let ende = Zeit.lies(t.ende) ?? jetzt
            let status = t.behandlung.map { Behandlungsstatus(roh: $0.status) }
            if let status, status != .angelegt, status != .aufnahme, status != .abgebrochen {
                erledigt.append(t)
            } else if status == .aufnahme || (beginn <= jetzt && jetzt < ende) {
                aktuell.append(t)
            } else if ende <= jetzt {
                erledigt.append(t)
            } else {
                spaeter.append(t)
            }
        }
        return [Gruppe(titel: "Jetzt", termine: aktuell), Gruppe(titel: "Später", termine: spaeter),
                Gruppe(titel: "Erledigt", termine: erledigt)].filter { !$0.termine.isEmpty }
    }

    public func status(_ t: TagesplanEintrag) -> Behandlungsstatus? {
        t.behandlung.map { Behandlungsstatus(roh: $0.status) }
    }

    /// Was am Termin möglich ist.
    public enum Moeglichkeit: Equatable {
        case aufnehmen
        case einwilligungFehlt
        /// Aufnahme läuft am Server, aber nicht in dieser App (App neu gestartet)
        case haengendeAufnahme
        case oeffnen
        case nichts
    }

    public func moeglichkeit(_ t: TagesplanEintrag) -> Moeglichkeit {
        guard let s = status(t), s != .abgebrochen else {
            return t.patient?.einwilligung == nil ? .einwilligungFehlt : .aufnehmen
        }
        switch s {
        case .angelegt, .aufnahme: return .haengendeAufnahme
        case .unbekannt: return .nichts
        default: return .oeffnen
        }
    }

    public func behandlerName(_ t: TagesplanEintrag) -> String {
        benutzer[t.behandlerId]?.anzeigename ?? t.behandlerKuerzel ?? ""
    }

    private func kontext(_ t: TagesplanEintrag) -> EintragModell.Kontext {
        .init(patientName: t.patient?.name ?? "Platzhalter", raumName: raumName, behandlerName: behandlerName(t))
    }

    // MARK: Laden

    public func laden() async {
        do {
            if raum == nil { raum = try await api.raeume().first { $0.id == raumId } }
            if benutzer.isEmpty { benutzer = Dictionary(uniqueKeysWithValues: try await api.benutzer().map { ($0.id, $0) }) }
            termine = try await api.tagesplan(raumId: raumId)
            if auswahl == nil || gewaehlt == nil {
                auswahl = gruppen.first?.termine.first?.terminId
            }
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    // MARK: Aufnahme

    public func aufnahmeStarten(_ t: TagesplanEintrag) async {
        guard !startet, !nimmtAuf else { return }
        startet = true
        defer { startet = false }
        hinweis = nil
        guard await AufnahmeModell.mikrofonErlaubt() else {
            fehler = AufnahmeModell.mikrofonHinweis
            return
        }
        do {
            let angelegt = try await api.behandlungAnlegen(terminId: t.terminId)
            let a = AufnahmeModell(api: api, angelegt: angelegt, kontext: kontext(t))
            a.starten()
            if a.phase == .bereit {
                // Mikrofon ging nicht: Behandlung wieder freigeben, sonst ist der Raum belegt
                fehler = a.fehler
                try? await api.abbrechen(a.id, grund: "Mikrofon nicht verfügbar")
                await laden()
                return
            }
            a.beiEnde = { [weak self, weak a] in
                guard let self, let a else { return }
                Task { await self.aufnahmeAbgeschlossen(a) }
            }
            schritt = .aufnahme(a)
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    /// Nach dem Stopp: Hat die Ärztin / der Arzt „gleich prüfen“ eingestellt und ist selbst angemeldet,
    /// geht es direkt zum Eintrag. Sonst zurück zum Tagesplan; der Eintrag wartet in „Freigaben“.
    public func aufnahmeAbgeschlossen(_ a: AufnahmeModell) async {
        if a.phase == .verworfen {
            hinweis = "Aufnahme verworfen. Das Audio ist gelöscht."
            schritt = .plan
        } else if ich.istArzt, a.behandlerId == ich.benutzerId, ich.nachAufnahme == .sofort {
            let e = EintragModell(id: a.id, api: api, ich: ich, kontext: a.kontext)
            schritt = .pruefen(e)
            Task { await e.warteAufEntwurf() }
        } else {
            hinweis = "Aufnahme gespeichert. Der Eintrag kann später geprüft und freigegeben werden."
            schritt = .plan
        }
        await laden()
    }

    /// Eintrag eines erledigten Termins öffnen (z. B. später doch hier prüfen).
    public func oeffnen(_ t: TagesplanEintrag) {
        guard let b = t.behandlung else { return }
        let e = EintragModell(id: b.id, api: api, ich: ich, kontext: kontext(t))
        schritt = .pruefen(e)
        Task { await e.laden() }
    }

    /// Aufnahme, die am Server noch läuft, aber nicht mehr in der App (z. B. nach einem Absturz), beenden.
    public func haengendeBeenden(_ t: TagesplanEintrag) async {
        guard let b = t.behandlung else { return }
        do {
            if Behandlungsstatus(roh: b.status) == .angelegt {
                try await api.abbrechen(b.id, grund: "Aufnahme nicht gestartet")
            } else {
                _ = try await api.stopp(b.id)
            }
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
        await laden()
    }

    public func zumPlan() async {
        schritt = .plan
        await laden()
    }
}
