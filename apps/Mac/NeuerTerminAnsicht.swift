import ChairsideKern
import ChairsideUI
import SwiftUI

/// Termin im manuellen Kalender anlegen: Person suchen (oder neu anlegen), Raum, Behandler:in, Zeit.
struct NeuerTerminAnsicht: View {
    let modell: KalenderModell
    @Environment(\.dismiss) private var schliessen
    @Environment(\.praxis) private var praxis

    @State private var suche = ""
    @State private var treffer: [Patient] = []
    @State private var patient: Patient?
    @State private var neuePerson = false
    @State private var raum = ""
    @State private var behandler = ""
    @State private var beginn = Date()
    @State private var dauer = 30
    @State private var titel = ""
    @State private var laeuft = false
    @State private var fehler: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Neuer Termin").font(.title2.weight(.semibold))

            Form {
                Section("Patient:in") {
                    if let p = patient {
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(p.name).font(.body.weight(.medium))
                                Text(p.externeId).font(.callout).foregroundStyle(Farbe.textGedaempft)
                            }
                            Spacer()
                            if p.einwilligung == nil { StatusBadge("Einwilligung fehlt", art: .offen) }
                            Button("Ändern") { patient = nil }
                        }
                    } else {
                        TextField("Suchen", text: $suche, prompt: Text("Name oder Nummer"))
                        ForEach(treffer.prefix(6)) { p in
                            Button {
                                patient = p
                            } label: {
                                HStack {
                                    Text(p.name)
                                    Text(p.externeId).foregroundStyle(Farbe.textGedaempft)
                                    Spacer()
                                    if p.einwilligung == nil { Text("ohne Einwilligung").font(.caption).foregroundStyle(Farbe.textGedaempft) }
                                }
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(ZeilenStil(radius: 6))
                        }
                        Button("Neue Patient:in anlegen …") { neuePerson = true }
                    }
                }

                Section("Termin") {
                    Picker("Raum", selection: $raum) {
                        ForEach(modell.stamm.raeume) { r in Text(praxis.raumname(r)).tag(r.id) }
                    }
                    Picker("Behandler:in", selection: $behandler) {
                        ForEach(modell.stamm.behandler) { b in Text("\(b.anzeigename) (\(b.kuerzel))").tag(b.id) }
                    }
                    HStack {
                        DatePicker("Beginn", selection: $beginn, displayedComponents: [.date, .hourAndMinute])
                            .environment(\.timeZone, Zeit.wien)
                        Button("Jetzt") { beginn = Date() }
                    }
                    Picker("Dauer", selection: $dauer) {
                        ForEach(modell.stamm.fach.termindauern, id: \.self) { d in Text("\(d) Min.").tag(d) }
                    }
                    TextField("Art", text: $titel, prompt: Text("z. B. Kontrolle"))
                }
            }
            .formStyle(.grouped)

            if patient?.einwilligung == nil && patient != nil {
                Text("Ohne Einwilligung lässt sich der Termin anlegen, aber nicht aufnehmen. Die Einwilligung wird in der Akte erfasst.")
                    .font(.footnote)
                    .foregroundStyle(Farbe.textGedaempft)
            }
            FehlerText(fehler)

            HStack {
                Spacer()
                Button("Abbrechen") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
                Button("Anlegen") { Task { await anlegen() } }
                    .buttonStyle(PrimaerKnopfStil())
                    .keyboardShortcut(.defaultAction)
                    .disabled(laeuft || patient == nil || raum.isEmpty || behandler.isEmpty)
            }
        }
        .padding(24)
        .frame(width: 560)
        .onAppear(perform: vorbelegen)
        .task(id: suche) { await suchen() }
        .sheet(isPresented: $neuePerson) {
            NeuePatientAnsicht(api: modell.api) { neu in
                patient = neu
                neuePerson = false
            }
            .environment(\.praxis, praxis)
            .preferredColorScheme(.light)
        }
    }

    private func vorbelegen() {
        dauer = modell.stamm.fach.standarddauer
        raum = modell.stamm.raeume.first?.id ?? ""
        behandler = modell.stamm.behandler.first { $0.id == modell.ich.benutzerId }?.id ?? modell.stamm.behandler.first?.id ?? ""
        // Heute: nächste Viertelstunde; anderer Tag: 8:00
        if modell.istHeute {
            beginn = Zeit.naechsteViertelstunde(Date())
        } else {
            var k = Calendar(identifier: .gregorian)
            k.timeZone = Zeit.wien
            beginn = k.date(bySettingHour: 8, minute: 0, second: 0, of: modell.tag) ?? modell.tag
        }
    }

    private func suchen() async {
        try? await Task.sleep(for: .milliseconds(250))
        guard !Task.isCancelled else { return }
        treffer = (try? await modell.api.patienten(suche: suche.trimmingCharacters(in: .whitespaces))) ?? []
    }

    private func anlegen() async {
        guard let patient else { return }
        laeuft = true
        defer { laeuft = false }
        do {
            let t = titel.trimmingCharacters(in: .whitespaces)
            _ = try await modell.api.terminAnlegen(patient: patient.id, raum: raum, behandler: behandler, beginn: beginn,
                                                   ende: beginn.addingTimeInterval(Double(dauer) * 60),
                                                   titel: t.isEmpty ? nil : t)
            modell.tag = beginn
            modell.meldung = "Termin angelegt."
            await modell.laden()
            schliessen()
        } catch {
            fehler = error.localizedDescription
        }
    }
}

/// Neue Patient:in, auf Wunsch gleich mit Einwilligung zur Aufnahme. Nur Platzhalter verwenden, solange getestet wird.
struct NeuePatientAnsicht: View {
    let api: ApiClient
    let fertig: (Patient) -> Void
    @Environment(\.dismiss) private var schliessen

    @State private var nummer = ""
    @State private var name = ""
    @State private var geburtsjahr = ""
    @State private var einwilligung = true
    @State private var form: EinwilligungsForm = .papierScan
    @State private var laeuft = false
    @State private var fehler: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Neue Patient:in").font(.title2.weight(.semibold))
            Form {
                TextField("Nummer", text: $nummer, prompt: Text("Nummer aus der Ordinationssoftware, z. B. P-0001"))
                TextField("Name", text: $name, prompt: Text("z. B. Platzhalter A"))
                TextField("Geburtsjahr", text: $geburtsjahr, prompt: Text("optional"))
                Toggle("Einwilligung zur Aufnahme liegt vor", isOn: $einwilligung)
                if einwilligung {
                    Picker("Form", selection: $form) {
                        ForEach(EinwilligungsForm.allCases) { f in Text(f.titel).tag(f) }
                    }
                }
            }
            .formStyle(.grouped)
            Text("Beim Testen nur erfundene Platzhalter eintragen, keine echten Patient:innen.")
                .font(.footnote)
                .foregroundStyle(Farbe.textGedaempft)
            FehlerText(fehler)
            HStack {
                Spacer()
                Button("Abbrechen") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
                Button("Anlegen") { Task { await anlegen() } }
                    .buttonStyle(PrimaerKnopfStil())
                    .keyboardShortcut(.defaultAction)
                    .disabled(laeuft || nummer.trimmingCharacters(in: .whitespaces).isEmpty || name.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }
        .padding(24)
        .frame(width: 480)
    }

    private func anlegen() async {
        let jahr = geburtsjahr.trimmingCharacters(in: .whitespaces)
        guard jahr.isEmpty || Int(jahr) != nil else {
            fehler = "Geburtsjahr als Zahl, z. B. 1980."
            return
        }
        laeuft = true
        defer { laeuft = false }
        do {
            var p = try await api.patientAnlegen(externeId: nummer.trimmingCharacters(in: .whitespaces),
                                                 anzeigename: name.trimmingCharacters(in: .whitespaces),
                                                 geburtsjahr: Int(jahr))
            if einwilligung {
                try await api.einwilligungErfassen(patient: p.id, umfang: ["aufnahme": true], form: form)
                p = try await api.patient(p.id)
            }
            fertig(p)
        } catch {
            fehler = error.localizedDescription
        }
    }
}
