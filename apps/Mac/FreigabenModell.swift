import ChairsideKern
import ChairsideUI
import Foundation
import Observation

/// Liste für „Freigaben“: offene Einträge links, der gewählte Eintrag (`EintragModell`) rechts.
@MainActor
@Observable
final class FreigabenModell {
    enum Filter: String, CaseIterable, Identifiable {
        case offen, rueckfrage, heuteFreigegeben
        var id: String { rawValue }
        var titel: String {
            switch self {
            case .offen: return "Offen"
            case .rueckfrage: return "Mit Rückfrage"
            case .heuteFreigegeben: return "Heute freigegeben"
            }
        }
    }

    let api: ApiClient
    let ich: Ich

    private(set) var behandlungen: [Behandlung] = []
    private(set) var patienten: [String: Patient] = [:]
    private(set) var raeume: [String: Raum] = [:]
    private(set) var benutzer: [String: Benutzer] = [:]
    private(set) var eintrag: EintragModell?
    private(set) var laedt = false
    var praxis: PraxisDarstellung = .standard
    var filter: Filter = .offen
    var suche = ""
    var auswahl: String? {
        didSet { if oldValue != auswahl { waehle(auswahl) } }
    }

    var fehler: String?

    init(api: ApiClient, ich: Ich) {
        self.api = api
        self.ich = ich
    }

    // MARK: Ableitungen

    private func passt(_ b: Behandlung, _ f: Filter) -> Bool {
        let z = b.zustand
        switch f {
        case .offen: return z.inArbeit || z.aenderbar || z.wartetAufEinfuegen
        case .rueckfrage: return z == .rueckfragen
        case .heuteFreigegeben:
            return (z.erledigt || z.wartetAufEinfuegen) && Zeit.lies(b.statusSeit).map { Zeit.istHeute($0) } == true
        }
    }

    /// Der gewählte Eintrag bleibt in der Liste, auch wenn er nicht mehr zum Filter passt: Wer unter
    /// „Mit Rückfrage“ die letzte beantwortet, will genau diesen Eintrag gleich freigeben.
    /// Erst wenn er übergeben ist, rückt der nächste nach.
    var gefiltert: [Behandlung] {
        let s = suche.trimmingCharacters(in: .whitespaces).lowercased()
        return behandlungen
            .filter { passt($0, filter) || (s.isEmpty && $0.id == auswahl && ($0.zustand.aenderbar || $0.zustand.wartetAufEinfuegen)) }
            .filter { s.isEmpty || name(fuer: $0).lowercased().contains(s) }
    }

    func filtern(_ f: Filter) {
        filter = f
        auswahl = behandlungen.first { passt($0, f) }?.id
    }

    var zaehler: (offen: Int, rueckfrage: Int, heute: Int) {
        (behandlungen.filter { passt($0, .offen) }.count,
         behandlungen.filter { passt($0, .rueckfrage) }.count,
         behandlungen.filter { passt($0, .heuteFreigegeben) }.count)
    }

    func anzahl(_ f: Filter) -> Int {
        switch f {
        case .offen: return zaehler.offen
        case .rueckfrage: return zaehler.rueckfrage
        case .heuteFreigegeben: return zaehler.heute
        }
    }

    func name(fuer b: Behandlung) -> String { patienten[b.patientId]?.name ?? "…" }
    func raum(fuer b: Behandlung) -> Raum? { raeume[b.raumId] }
    func behandler(fuer b: Behandlung) -> String { benutzer[b.behandlerId]?.anzeigename ?? "" }

    func kontext(_ b: Behandlung) -> EintragModell.Kontext {
        .init(patientName: name(fuer: b), raumName: praxis.raumname(raum(fuer: b)), behandlerName: behandler(fuer: b))
    }

    // MARK: Laden

    /// Lädt die Liste. Wird alle paar Sekunden aufgerufen, solange jemand angemeldet ist.
    func laden() async {
        laedt = true
        defer { laedt = false }
        do {
            if raeume.isEmpty {
                raeume = Dictionary(uniqueKeysWithValues: try await api.raeume().map { ($0.id, $0) })
            }
            if benutzer.isEmpty {
                benutzer = Dictionary(uniqueKeysWithValues: try await api.benutzer().map { ($0.id, $0) })
            }
            let neu = try await api.behandlungen(behandler: ich.istArzt ? ich.benutzerId : nil)
            for pid in Set(neu.map(\.patientId)) where patienten[pid] == nil {
                if let p = try? await api.patient(pid) { patienten[pid] = p }
            }
            let alt = Dictionary(uniqueKeysWithValues: behandlungen.map { ($0.id, $0.version) })
            behandlungen = neu
            fehler = nil
            if auswahl == nil || !gefiltert.contains(where: { $0.id == auswahl }) {
                auswahl = gefiltert.first?.id
            } else if let e = eintrag, let aktuell = neu.first(where: { $0.id == e.id }) {
                e.kontext = kontext(aktuell)
                if alt[aktuell.id] != aktuell.version { await e.laden() }
            }
        } catch {
            fehler = error.localizedDescription
        }
    }

    private func waehle(_ id: String?) {
        guard let id, let b = behandlungen.first(where: { $0.id == id }) else {
            eintrag = nil
            return
        }
        let e = EintragModell(id: id, api: api, ich: ich, kontext: kontext(b), vorab: b)
        eintrag = e
        Task { await e.laden() }
    }
}
