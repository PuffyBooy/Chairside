import ChairsideKern
import Foundation
import Observation

/// Kalender (manuell, bis die Ordinationssoftware angebunden ist): ein Tag, alle Räume.
@MainActor
@Observable
final class KalenderModell {
    let api: ApiClient
    let ich: Ich
    let stamm: Stammdaten

    var tag = Date()
    /// Termine pro Raum-ID, nach Beginn sortiert
    private(set) var plan: [String: [TagesplanEintrag]] = [:]
    /// Tag, zu dem `plan` gehört. Beim Blättern sind die alten Termine sofort weg, nicht erst nach dem Laden.
    private(set) var planTag: String?
    private(set) var laedt = false
    private(set) var arbeitet: Set<String> = []
    var fehler: String?
    /// Kurze Bestätigung, z. B. „Beispielgespräch eingespielt“
    var meldung: String?

    init(api: ApiClient, ich: Ich, stamm: Stammdaten) {
        self.api = api
        self.ich = ich
        self.stamm = stamm
    }

    var istHeute: Bool { Zeit.istHeute(tag) }
    var anzahl: Int { plan.values.reduce(0) { $0 + $1.count } }

    /// Termine des angezeigten Tages sind da.
    var geladen: Bool { planTag == Zeit.isoTag(tag) }

    func termine(raum: String) -> [TagesplanEintrag] { geladen ? plan[raum] ?? [] : [] }

    /// Alle Termine des Tages als Zeitblöcke, für die sichtbaren Stunden
    var raster: Tagesraster {
        Tagesraster(bloecke: stamm.raeume.flatMap { termine(raum: $0.id) }.compactMap(Tagesraster.block))
    }

    func laden() async {
        laedt = true
        defer { laedt = false }
        let isoTag = Zeit.isoTag(tag)
        do {
            if !stamm.geladen { try await stamm.laden() }
            var neu: [String: [TagesplanEintrag]] = [:]
            for r in stamm.raeume {
                neu[r.id] = try await api.tagesplan(raumId: r.id, datum: isoTag)
            }
            // Inzwischen weitergeblättert: Antwort gehört zu einem anderen Tag
            guard isoTag == Zeit.isoTag(tag) else { return }
            plan = neu
            planTag = isoTag
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    func blaettern(_ tage: Int) {
        tag = tage == 0 ? Date() : Zeit.tag(tag, plus: tage)
    }

    func stornieren(_ t: TagesplanEintrag) async {
        await tun(t.terminId) {
            try await self.api.terminStornieren(t.terminId)
            self.meldung = "Termin storniert."
        }
    }

    /// Testmodus: Beispiel-Transkript statt Aufnahme. Danach steht der Eintrag unter „Freigaben“.
    func beispielEinspielen(_ t: TagesplanEintrag) async {
        await tun(t.terminId) {
            _ = try await self.api.beispielgespraech(termin: t.terminId)
            self.meldung = "Beispielgespräch eingespielt. Der Eintrag erscheint gleich unter „Freigaben“."
        }
    }

    private func tun(_ id: String, _ arbeit: () async throws -> Void) async {
        arbeitet.insert(id)
        defer { arbeitet.remove(id) }
        do {
            try await arbeit()
            fehler = nil
        } catch {
            fehler = error.localizedDescription
            meldung = nil
        }
        await laden()
    }

    /// Statuswort für einen Termin: Behandlung, sonst Einwilligung fehlt, sonst geplant.
    static func badge(_ t: TagesplanEintrag) -> (text: String, art: BadgeArt) {
        if let b = t.behandlung { return Behandlungsstatus(roh: b.status).badge() }
        if t.patient?.einwilligung == nil { return ("Einwilligung fehlt", .offen) }
        return ("Geplant", .neutral)
    }
}
