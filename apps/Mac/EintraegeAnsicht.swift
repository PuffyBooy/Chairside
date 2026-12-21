import ChairsideKern
import ChairsideUI
import Foundation
import Observation
import SwiftUI

/// „Einträge“: alle Behandlungen (die letzten 200), mit Filter nach Stand, Ärzt:in und Name.
/// Ein Klick öffnet den Eintrag als Blatt, so wie aus der Akte.
@MainActor
@Observable
final class EintraegeModell {
    enum Stand: String, CaseIterable, Identifiable {
        case alle, inArbeit, offen, einfuegen, uebergeben, abgebrochen
        var id: String { rawValue }
        var titel: String {
            switch self {
            case .alle: return "Alle"
            case .inArbeit: return "In Arbeit"
            case .offen: return "Zu prüfen"
            case .einfuegen: return "Einfügen offen"
            case .uebergeben: return "Übergeben"
            case .abgebrochen: return "Abgebrochen"
            }
        }

        func passt(_ z: Behandlungsstatus) -> Bool {
            switch self {
            case .alle: return true
            case .inArbeit: return z.inArbeit || z == .angelegt || z == .aufnahme
            case .offen: return z.aenderbar
            case .einfuegen: return z.wartetAufEinfuegen
            case .uebergeben: return z.erledigt
            case .abgebrochen: return z == .abgebrochen
            }
        }
    }

    let api: ApiClient
    let ich: Ich
    let stamm: Stammdaten

    private(set) var behandlungen: [Behandlung] = []
    private(set) var patienten: [String: Patient] = [:]
    private(set) var laedt = false
    var stand: Stand = .alle
    /// Ärzt:in (Benutzer-ID) oder nil für alle
    var behandler: String?
    var suche = ""
    var fehler: String?

    init(api: ApiClient, ich: Ich, stamm: Stammdaten) {
        self.api = api
        self.ich = ich
        self.stamm = stamm
        // Ärzt:innen sehen zuerst ihre eigenen Einträge
        behandler = ich.istArzt ? ich.benutzerId : nil
    }

    func name(_ b: Behandlung) -> String { patienten[b.patientId]?.name ?? "…" }

    var gefiltert: [Behandlung] {
        let s = suche.trimmingCharacters(in: .whitespaces).lowercased()
        return behandlungen
            .filter { stand.passt($0.zustand) }
            .filter { s.isEmpty || name($0).lowercased().contains(s) || (patienten[$0.patientId]?.externeId.lowercased().contains(s) ?? false) }
    }

    func anzahl(_ st: Stand) -> Int { behandlungen.filter { st.passt($0.zustand) }.count }

    func laden() async {
        laedt = true
        defer { laedt = false }
        do {
            if !stamm.geladen { try await stamm.laden() }
            let neu = try await api.behandlungen(behandler: behandler)
            for pid in Set(neu.map(\.patientId)) where patienten[pid] == nil {
                if let p = try? await api.patient(pid) { patienten[pid] = p }
            }
            behandlungen = neu
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    func kontext(_ b: Behandlung, praxis: PraxisDarstellung) -> EintragModell.Kontext {
        .init(patientName: name(b), raumName: praxis.raumname(stamm.raum(b.raumId)),
              behandlerName: stamm.person(b.behandlerId)?.anzeigename ?? "")
    }
}

struct EintraegeAnsicht: View {
    @Bindable var modell: EintraegeModell
    @Environment(AppZustand.self) private var zustand
    @Environment(\.praxis) private var praxis
    @Environment(\.testmodus) private var testmodus
    @State private var offen: EintragModell?

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .eintraege, untertitel: "Alle Behandlungen mit ihrem Stand. Die letzten 200.") {
                if modell.laedt { ProgressView().controlSize(.small) }
            }
            filterleiste
            FehlerText(modell.fehler)
            if modell.gefiltert.isEmpty {
                ContentUnavailableView("Keine Einträge", systemImage: Bereich.eintraege.symbol,
                                       description: Text(modell.behandlungen.isEmpty
                                           ? "Einträge entstehen bei einer Aufnahme (oder im Testmodus mit einem Beispielgespräch im Kalender)."
                                           : "Mit diesem Filter gibt es keine."))
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                tabelle
            }
        }
        .padding(28)
        .task(id: modell.behandler) {
            while !Task.isCancelled {
                await modell.laden()
                await zustand.warteAufAenderung(sonst: .seconds(15))
            }
        }
        .sheet(item: $offen, onDismiss: { Task { await modell.laden() } }) { e in
            EintragFenster(eintrag: e)
                .environment(\.praxis, praxis)
                .environment(\.testmodus, testmodus)
                .preferredColorScheme(.light)
        }
    }

    private var filterleiste: some View {
        HStack(spacing: 12) {
            Picker("Stand", selection: $modell.stand) {
                ForEach(EintraegeModell.Stand.allCases) { s in
                    Text(s == .alle ? s.titel : "\(s.titel) (\(modell.anzahl(s)))").tag(s)
                }
            }
            .frame(width: 220)
            Picker("Ärzt:in", selection: $modell.behandler) {
                Text("Alle").tag(String?.none)
                ForEach(modell.stamm.behandler) { b in Text(b.anzeigename).tag(Optional(b.id)) }
            }
            .frame(width: 240)
            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass").foregroundStyle(Farbe.textBlass)
                TextField("Name oder Nummer …", text: $modell.suche).textFieldStyle(.plain)
            }
            .padding(.horizontal, 10)
            .frame(width: 240, height: 30)
            .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).strokeBorder(Farbe.linie))
            Spacer()
        }
    }

    private var tabelle: some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                Text("Datum").frame(width: 140, alignment: .leading)
                Text("Patient:in").frame(maxWidth: .infinity, alignment: .leading)
                Text("Raum").frame(width: 120, alignment: .leading)
                Text("Ärzt:in").frame(width: 70, alignment: .leading)
                Text("Dauer").frame(width: 60, alignment: .leading)
                Text("Stand").frame(width: 150, alignment: .leading)
            }
            .font(.callout.weight(.semibold))
            .foregroundStyle(Farbe.textGedaempft)
            .padding(.horizontal, 14)
            .frame(height: 36)
            .background(Farbe.tabellenkopf)
            Divider()
            ScrollView {
                LazyVStack(spacing: 0) {
                    ForEach(modell.gefiltert) { b in zeile(b) }
                }
            }
        }
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .clipShape(RoundedRectangle(cornerRadius: Radius.karte))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
    }

    private func zeile(_ b: Behandlung) -> some View {
        let datum = Zeit.lies(b.erstelltAm ?? b.statusSeit).map { "\(Zeit.datum($0)), \(Zeit.uhrzeit($0))" } ?? ""
        return Button {
            offen = EintragModell(id: b.id, api: modell.api, ich: modell.ich, kontext: modell.kontext(b, praxis: praxis))
        } label: {
            VStack(spacing: 0) {
                HStack(spacing: 12) {
                    Text(datum).monospacedDigit().frame(width: 140, alignment: .leading)
                    Text(modell.name(b)).fontWeight(.medium).frame(maxWidth: .infinity, alignment: .leading)
                    Text(praxis.raumname(modell.stamm.raum(b.raumId))).frame(width: 120, alignment: .leading)
                    Text(modell.stamm.person(b.behandlerId)?.kuerzel ?? "").frame(width: 70, alignment: .leading)
                    Text(Zeit.minuten(ms: b.dauerMs) ?? "–").monospacedDigit().frame(width: 60, alignment: .leading)
                    StatusBadge(status: b.zustand, offeneRueckfragen: b.offeneRueckfragen)
                        .frame(width: 150, alignment: .leading)
                }
                .lineLimit(1)
                .padding(.horizontal, 14)
                .frame(height: 44)
                Divider().overlay(Farbe.linieFein)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}
