import ChairsideKern
import ChairsideUI
import Observation
import SwiftUI

/// „Patient:innen“: Suche links, Akte rechts (Einwilligung, Letztes Mal, Behandlungen).
@MainActor
@Observable
final class PatientenModell {
    let api: ApiClient
    let ich: Ich
    let stamm: Stammdaten

    var suche = ""
    private(set) var liste: [Patient] = []
    var auswahl: String?
    private(set) var akte: Patient?
    private(set) var behandlungen: [Behandlung] = []
    private(set) var arbeitet = false
    var fehler: String?

    init(api: ApiClient, ich: Ich, stamm: Stammdaten) {
        self.api = api
        self.ich = ich
        self.stamm = stamm
    }

    func suchen() async {
        do {
            if !stamm.geladen { try await stamm.laden() }
            liste = try await api.patienten(suche: suche.trimmingCharacters(in: .whitespaces))
            if auswahl == nil { auswahl = liste.first?.id }
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    func akteLaden() async {
        guard let id = auswahl else {
            akte = nil
            behandlungen = []
            return
        }
        do {
            let p = try await api.patient(id)
            // Behandlungen sehen nur Ärzt:innen und Assistenz (Verwaltung: nur die Stammdaten)
            if ich.darfBehandeln {
                behandlungen = try await api.behandlungen(patient: id)
            } else {
                behandlungen = []
            }
            akte = p
            if let i = liste.firstIndex(where: { $0.id == id }) { liste[i] = p }
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    func einwilligungErfassen(form: EinwilligungsForm, stilbeispiele: Bool) async {
        guard let id = auswahl else { return }
        await tun { try await self.api.einwilligungErfassen(patient: id, umfang: ["aufnahme": true, "stilbeispiele": stilbeispiele], form: form) }
    }

    func einwilligungWiderrufen() async {
        guard let e = akte?.einwilligung else { return }
        await tun { try await self.api.einwilligungWiderrufen(e.id) }
    }

    func angelegt(_ p: Patient) async {
        suche = ""
        auswahl = p.id
        await suchen()
        await akteLaden()
    }

    private func tun(_ arbeit: () async throws -> Void) async {
        arbeitet = true
        defer { arbeitet = false }
        do {
            try await arbeit()
        } catch {
            fehler = error.localizedDescription
        }
        await akteLaden()
    }

    func kontext(_ b: Behandlung, praxis: PraxisDarstellung) -> EintragModell.Kontext {
        .init(patientName: akte?.name ?? "", raumName: praxis.raumname(stamm.raum(b.raumId)),
              behandlerName: stamm.person(b.behandlerId)?.anzeigename ?? "")
    }
}

struct PatientenAnsicht: View {
    @Bindable var modell: PatientenModell
    @Environment(\.praxis) private var praxis
    @State private var neuePerson = false
    @State private var einwilligungErfassen = false
    @State private var widerrufFragen = false
    @State private var offenerEintrag: EintragModell?

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .patienten,
                       untertitel: "Stammdaten, Einwilligung zur Aufnahme und bisherige Behandlungen.",
                       zusatz: modell.akte?.name) {
                Button {
                    neuePerson = true
                } label: {
                    Label("Neue Patient:in", systemImage: "plus")
                }
                .buttonStyle(PrimaerKnopfStil())
            }
            FehlerText(modell.fehler)
            HStack(alignment: .top, spacing: 20) {
                liste.frame(width: 320)
                if let p = modell.akte {
                    akte(p)
                } else {
                    ContentUnavailableView(modell.liste.isEmpty ? "Noch niemand angelegt" : "Person wählen",
                                           systemImage: "person.2",
                                           description: Text(modell.liste.isEmpty
                                               ? "Mit „Neue Patient:in“ eine Platzhalter-Person anlegen."
                                               : "Links eine Person auswählen."))
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            }
            .frame(maxHeight: .infinity)
        }
        .padding(28)
        .task(id: modell.suche) {
            try? await Task.sleep(for: .milliseconds(250))
            guard !Task.isCancelled else { return }
            await modell.suchen()
        }
        .task(id: modell.auswahl) { await modell.akteLaden() }
        .sheet(isPresented: $neuePerson) {
            NeuePatientAnsicht(api: modell.api) { p in
                neuePerson = false
                Task { await modell.angelegt(p) }
            }
            .environment(\.praxis, praxis)
            .preferredColorScheme(.light)
        }
        .sheet(isPresented: $einwilligungErfassen) {
            EinwilligungAnsicht(name: modell.akte?.name ?? "") { form, stil in
                einwilligungErfassen = false
                Task { await modell.einwilligungErfassen(form: form, stilbeispiele: stil) }
            }
            .environment(\.praxis, praxis)
            .preferredColorScheme(.light)
        }
        .sheet(item: $offenerEintrag, onDismiss: { Task { await modell.akteLaden() } }) { e in
            EintragFenster(eintrag: e)
                .environment(\.praxis, praxis)
                .preferredColorScheme(.light)
        }
        .confirmationDialog("Einwilligung widerrufen?", isPresented: $widerrufFragen) {
            Button("Widerrufen", role: .destructive) { Task { await modell.einwilligungWiderrufen() } }
        } message: {
            Text("Danach wird nicht mehr aufgenommen. Laufende und nicht freigegebene Behandlungen werden abgebrochen, ihre Aufnahmen sofort gelöscht.")
        }
    }

    private var liste: some View {
        VStack(spacing: 10) {
            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass").foregroundStyle(Farbe.textBlass)
                TextField("Name oder Nummer …", text: $modell.suche).textFieldStyle(.plain)
            }
            .padding(.horizontal, 10)
            .frame(height: 34)
            .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).strokeBorder(Farbe.linie))
            ScrollView {
                LazyVStack(spacing: 8) {
                    ForEach(modell.liste) { p in zeile(p) }
                }
            }
        }
    }

    private func zeile(_ p: Patient) -> some View {
        let aktiv = modell.auswahl == p.id
        return Button {
            modell.auswahl = p.id
        } label: {
            HStack {
                VStack(alignment: .leading, spacing: 3) {
                    Text(p.name).font(.body.weight(.medium))
                    Text([p.externeId, p.geburtsjahr.map { "geb. \($0)" }].compactMap { $0 }.joined(separator: " · "))
                        .font(.callout)
                        .foregroundStyle(Farbe.textGedaempft)
                }
                Spacer()
                if p.einwilligung == nil { StatusBadge("Einwilligung fehlt", art: .offen) }
            }
            .padding(12)
            .background(RoundedRectangle(cornerRadius: Radius.karte).fill(aktiv ? praxis.farben.toenung : Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.karte)
                .strokeBorder(aktiv ? praxis.farben.basis : Farbe.linie, lineWidth: aktiv ? 1.5 : 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }

    private func akte(_ p: Patient) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 4) {
                    Text(p.name).font(.title2.weight(.semibold))
                    Text([p.externeId, p.geburtsjahr.map { "geboren \($0)" }].compactMap { $0 }.joined(separator: " · "))
                        .foregroundStyle(Farbe.textGedaempft)
                }

                abschnitt("Einwilligung zur Aufnahme") {
                    HStack(alignment: .center) {
                        if let e = p.einwilligung {
                            StatusBadge("Liegt vor", art: .erledigt)
                            Text(e.umfang["stilbeispiele"] == true ? "Aufnahme, Stilbeispiele zum Lernen" : "Aufnahme")
                                .foregroundStyle(Farbe.textGedaempft)
                            Spacer()
                            Button("Widerrufen …") { widerrufFragen = true }
                                .buttonStyle(SekundaerKnopfStil())
                        } else {
                            StatusBadge("Fehlt", art: .offen)
                            Text("Ohne Einwilligung startet keine Aufnahme.").foregroundStyle(Farbe.textGedaempft)
                            Spacer()
                            Button("Einwilligung erfassen …") { einwilligungErfassen = true }
                                .buttonStyle(PrimaerKnopfStil())
                        }
                    }
                    .disabled(modell.arbeitet)
                }

                if let k = p.letzteKurzfassung {
                    LetztesMal(k)
                }

                if modell.ich.darfBehandeln {
                    abschnitt("Behandlungen") {
                        if modell.behandlungen.isEmpty {
                            Text("Noch keine.").foregroundStyle(Farbe.textGedaempft)
                        }
                        ForEach(modell.behandlungen) { b in behandlungZeile(b) }
                    }
                }
            }
            .padding(20)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
    }

    private func behandlungZeile(_ b: Behandlung) -> some View {
        let datum = Zeit.lies(b.erstelltAm ?? b.statusSeit).map { "\(Zeit.datum($0)), \(Zeit.uhrzeit($0))" } ?? ""
        let teile = [praxis.raumname(modell.stamm.raum(b.raumId)), modell.stamm.person(b.behandlerId)?.kuerzel,
                     Zeit.minuten(ms: b.dauerMs)].compactMap { $0 }
        return Button {
            offenerEintrag = EintragModell(id: b.id, api: modell.api, ich: modell.ich, kontext: modell.kontext(b, praxis: praxis))
        } label: {
            VStack(spacing: 0) {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(datum).monospacedDigit()
                        Text(teile.joined(separator: " · ")).font(.callout).foregroundStyle(Farbe.textGedaempft)
                    }
                    Spacer()
                    StatusBadge(status: b.zustand, offeneRueckfragen: b.offeneRueckfragen)
                    Image(systemName: "chevron.right").foregroundStyle(Farbe.textBlass)
                }
                .padding(.vertical, 10)
                Divider().overlay(Farbe.linieFein)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(b.inhalteGeloescht || b.zustand == .abgebrochen)
    }

    private func abschnitt<Inhalt: View>(_ titel: String, @ViewBuilder inhalt: () -> Inhalt) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(titel).font(.headline)
            inhalt()
        }
    }
}

/// Einwilligung erfassen: Form und Umfang. Aufnahme ist immer dabei.
private struct EinwilligungAnsicht: View {
    let name: String
    let fertig: (EinwilligungsForm, Bool) -> Void
    @Environment(\.dismiss) private var schliessen
    @State private var form: EinwilligungsForm = .papierScan
    @State private var stilbeispiele = false

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Einwilligung von \(name)").font(.title2.weight(.semibold))
            Form {
                Picker("Form", selection: $form) {
                    ForEach(EinwilligungsForm.allCases) { f in Text(f.titel).tag(f) }
                }
                LabeledContent("Aufnahme der Behandlung", value: "ja")
                Toggle("Gespräche dürfen als Stilbeispiele zum Lernen dienen", isOn: $stilbeispiele)
            }
            .formStyle(.grouped)
            Text("Gilt, bis sie widerrufen wird oder sich der Einwilligungstext wesentlich ändert.")
                .font(.footnote)
                .foregroundStyle(Farbe.textGedaempft)
            HStack {
                Spacer()
                Button("Abbrechen") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
                Button("Erfassen") { fertig(form, stilbeispiele) }
                    .buttonStyle(PrimaerKnopfStil())
                    .keyboardShortcut(.defaultAction)
            }
        }
        .padding(24)
        .frame(width: 480)
    }
}

/// Ein Eintrag als eigenes Blatt (aus Akte oder Kalender), mit Schließen-Knopf.
struct EintragFenster: View {
    let eintrag: EintragModell
    @Environment(\.dismiss) private var schliessen

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Spacer()
                Button("Schließen") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
            }
            .padding(12)
            EintragAnsicht(eintrag: eintrag)
        }
        .frame(minWidth: 860, minHeight: 640)
        .task { await eintrag.laden() }
    }
}
