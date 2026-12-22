import ChairsideKern
import ChairsideUI
import SwiftUI

/// Raumgerät iPad: Tagesplan („Heute“), Aufnahme und – je nach Einstellung – gleich Prüfen und Freigeben.
struct HeuteAnsicht: View {
    @Environment(AppZustand.self) private var zustand
    @State private var raum: RaumModell?
    @State private var einstellungenOffen = false

    var body: some View {
        ZStack {
            if let raum {
                switch raum.schritt {
                case .plan:
                    PlanAnsicht(raum: raum, einstellungenOffen: $einstellungenOffen).transition(.einblenden)
                case let .aufnahme(a):
                    IPadAufnahmeAnsicht(aufnahme: a, darfVerwerfen: raum.ich.benutzerId == a.behandlerId)
                        .transition(.einblenden)
                case let .pruefen(e):
                    NavigationStack {
                        IPadEintragAnsicht(eintrag: e)
                            .toolbar {
                                ToolbarItem(placement: .topBarLeading) {
                                    Button {
                                        Task { await raum.zumPlan() }
                                    } label: {
                                        Label("Tagesplan", systemImage: "chevron.backward")
                                    }
                                }
                            }
                    }
                    .transition(.einblenden)
                }
            } else if let fehler = raumFehler {
                ContentUnavailableView("Kein Raum", systemImage: "door.left.hand.closed", description: Text(fehler))
            } else {
                ProgressView()
            }
        }
        .animation(Bewegung.mittel, value: raum?.schrittName)
        .onChange(of: zustand.ich) { _, neu in
            if let neu { raum?.ich = neu }
        }
        .background(BedienungsMelder { zustand.letzteBedienung = Date() })
        .task {
            // App-Sperre: nach 5 min ohne Berührung abmelden, nie während einer Aufnahme
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(10))
                if raum?.nimmtAuf == true { zustand.letzteBedienung = Date() }
                if Date().timeIntervalSince(zustand.letzteBedienung) > AppSperre.nachSekunden {
                    await zustand.abmelden()
                    zustand.anmeldeHinweis = "Gesperrt nach 5 Minuten ohne Bedienung."
                    return
                }
            }
        }
        .sheet(isPresented: $einstellungenOffen) {
            IPadEinstellungen().environment(zustand)
        }
        .task {
            guard let api = zustand.api, let ich = zustand.ich, let raumId = ich.raumId ?? zustand.kopplung?.raumId else { return }
            let r = RaumModell(api: api, ich: ich, raumId: raumId, praxis: zustand.praxis)
            raum = r
            // Tagesplan bei jedem Ereignis vom Server neu laden (sonst alle 15 s)
            while !Task.isCancelled {
                if case .plan = r.schritt { await r.laden() }
                await zustand.warteAufAenderung(sonst: .seconds(15))
            }
        }
    }

    private var raumFehler: String? {
        zustand.ich?.raumId ?? zustand.kopplung?.raumId == nil
            ? "Dieses iPad ist keinem Raum zugeordnet. Beim Koppeln einen Raum wählen." : nil
    }
}

// MARK: - Tagesplan

private struct PlanAnsicht: View {
    @Environment(AppZustand.self) private var zustand
    @Bindable var raum: RaumModell
    @Binding var einstellungenOffen: Bool

    var body: some View {
        NavigationSplitView {
            List(selection: $raum.auswahl) {
                if raum.fehler != nil || raum.hinweis != nil {
                    Section {
                        FehlerText(raum.fehler)
                        if let h = raum.hinweis {
                            Label(h, systemImage: "checkmark.circle").foregroundStyle(.secondary)
                        }
                    }
                }
                ForEach(raum.gruppen) { g in
                    Section(g.titel) {
                        ForEach(g.termine) { t in zeile(t).tag(t.terminId) }
                    }
                }
            }
            .navigationTitle(raum.raumName)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Text(zustand.ich?.anzeigename ?? "")
                        Button("Einstellungen", systemImage: "gearshape") { einstellungenOffen = true }
                        Button("Abmelden", systemImage: "rectangle.portrait.and.arrow.right") {
                            Task { await zustand.abmelden() }
                        }
                    } label: {
                        Image(systemName: "person.crop.circle")
                    }
                    .accessibilityLabel("Konto")
                }
            }
            .refreshable { await raum.laden() }
        } detail: {
            if let t = raum.gewaehlt {
                detail(t)
            } else {
                ContentUnavailableView("Termin wählen", systemImage: "calendar")
            }
        }
    }

    private func zeile(_ t: TagesplanEintrag) -> some View {
        HStack(spacing: 14) {
            Text(Zeit.lies(t.beginn).map(Zeit.uhrzeit) ?? "")
                .font(.headline)
                .monospacedDigit()
                .frame(width: 56, alignment: .leading)
            VStack(alignment: .leading, spacing: 2) {
                Text(t.patient?.name ?? "Platzhalter").font(.headline)
                if let titel = t.titel { Text(titel).font(.subheadline).foregroundStyle(.secondary) }
            }
            Spacer()
            badge(t)
        }
        .frame(minHeight: 64)
    }

    @ViewBuilder private func badge(_ t: TagesplanEintrag) -> some View {
        if let s = raum.status(t) {
            StatusBadge(status: s)
        } else if t.patient?.einwilligung == nil {
            StatusBadge("Einwilligung fehlt", art: .offen)
        } else {
            StatusBadge("Geplant", art: .neutral)
        }
    }

    private func detail(_ t: TagesplanEintrag) -> some View {
        VStack(alignment: .leading, spacing: 24) {
            Text(t.patient?.name ?? "Platzhalter").font(.largeTitle.weight(.bold))
            HStack(spacing: 12) {
                if let b = Zeit.lies(t.beginn), let e = Zeit.lies(t.ende) {
                    Text("\(Zeit.uhrzeit(b))–\(Zeit.uhrzeit(e))").monospacedDigit()
                }
                Text(raum.behandlerName(t))
                badge(t)
            }
            .font(.title3)
            .foregroundStyle(.secondary)
            if let titel = t.titel { Text(titel).font(.title3) }
            if let k = t.letzteKurzfassung { LetztesMal(k, gross: true) }
            Spacer()
            hauptaktion(t)
        }
        .padding(32)
        .navigationBarTitleDisplayMode(.inline)
    }

    /// Eine Hauptaktion, ganz unten, mindestens 96 pt (DESIGN.md).
    @ViewBuilder private func hauptaktion(_ t: TagesplanEintrag) -> some View {
        switch raum.moeglichkeit(t) {
        case .aufnehmen:
            grosserKnopf("Aufnahme starten", symbol: "mic.fill", laeuft: raum.startet) {
                Task { await raum.aufnahmeStarten(t) }
            }
            Text("Vor dem Start: Beide Sender eingeschaltet und angesteckt?")
                .font(.footnote).foregroundStyle(.secondary).frame(maxWidth: .infinity)
        case .einwilligungFehlt:
            grosserKnopf("Aufnahme starten", symbol: "mic.fill", laeuft: false) {}
                .disabled(true)
            Text("Ohne gültige Einwilligung keine Aufnahme. Bitte am Empfang erfassen.")
                .font(.footnote).foregroundStyle(.secondary).frame(maxWidth: .infinity)
        case .haengendeAufnahme:
            Text("Für diesen Termin läuft am Server noch eine Aufnahme, aber nicht auf diesem Gerät (z. B. nach einem Neustart der App).")
                .foregroundStyle(.secondary)
            grosserKnopf("Aufnahme beenden", symbol: "stop.fill", laeuft: false) {
                Task { await raum.haengendeBeenden(t) }
            }
        case .oeffnen:
            grosserKnopf("Eintrag öffnen", symbol: "doc.text", laeuft: false) { raum.oeffnen(t) }
        case .nichts:
            EmptyView()
        }
    }

    private func grosserKnopf(_ titel: String, symbol: String, laeuft: Bool, aktion: @escaping () -> Void) -> some View {
        Button(action: aktion) {
            HStack(spacing: 12) {
                if laeuft { ProgressView().tint(.white) } else { Image(systemName: symbol) }
                Text(titel)
            }
            .font(.title2.weight(.semibold))
            .frame(maxWidth: .infinity, minHeight: 96)
        }
        .buttonStyle(.borderedProminent)
        .buttonBorderShape(.roundedRectangle(radius: Radius.ipadKnopf))
        .disabled(laeuft)
    }
}

// MARK: - Einstellungen

struct IPadEinstellungen: View {
    @Environment(AppZustand.self) private var zustand
    @Environment(\.dismiss) private var schliessen
    @State private var fehler: String?
    @State private var laeuft = false

    var body: some View {
        NavigationStack {
            Form {
                if zustand.ich?.istArzt == true {
                    Section {
                        Picker("Nach der Aufnahme", selection: Binding(
                            get: { zustand.ich?.nachAufnahme ?? .sofort },
                            set: { wert in setzen(wert) })) {
                            Text("Gleich hier prüfen und freigeben").tag(Einstellungen.NachAufnahme.sofort)
                            Text("Speichern, später am Mac").tag(Einstellungen.NachAufnahme.spaeter)
                        }
                        .pickerStyle(.inline)
                        .labelsHidden()
                        .disabled(laeuft)
                    } header: {
                        Text("Nach der Aufnahme")
                    } footer: {
                        Text("Gilt für dich auf allen Geräten der Praxis. Rückfragen kannst du in beiden Fällen auch später beantworten.")
                    }
                    if let fehler { Section { FehlerText(fehler) } }
                }
                Section {
                    MikrofonWahl()
                } header: {
                    Text("Dieses iPad")
                } footer: {
                    Text("Für das DJI Mic 2 den Empfänger anstecken und hier wählen. Stereo: Sender 1 an die Ärztin / den Arzt, Sender 2 an die Patient:in. Das iPad sperrt sich nach 5 Minuten ohne Bedienung, außer während einer Aufnahme.")
                }
            }
            .navigationTitle("Einstellungen")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Fertig") { schliessen() } }
            }
        }
    }

    private func setzen(_ wert: Einstellungen.NachAufnahme) {
        laeuft = true
        Task {
            defer { laeuft = false }
            do {
                try await zustand.nachAufnahmeSetzen(wert)
                fehler = nil
            } catch {
                fehler = error.localizedDescription
            }
        }
    }
}
