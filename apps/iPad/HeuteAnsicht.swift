import ChairsideKern
import ChairsideUI
import SwiftUI

/// Erste Fassung des Tagesplans: Liste „Heute“ aus dem Kalender des Raums.
/// Gruppiert wie im Mockup, Aufnahme folgt in der nächsten Etappe.
struct HeuteAnsicht: View {
    @Environment(AppZustand.self) private var zustand
    @State private var termine: [TagesplanEintrag] = []
    @State private var auswahl: String?
    @State private var fehler: String?

    var body: some View {
        NavigationSplitView {
            List(selection: $auswahl) {
                if let fehler {
                    Section { FehlerText(fehler) }
                }
                ForEach(gruppen, id: \.titel) { g in
                    Section(g.titel) {
                        ForEach(g.termine) { t in zeile(t).tag(t.terminId) }
                    }
                }
            }
            .navigationTitle("Heute")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Button("Abmelden") { Task { await zustand.abmelden() } }
                    } label: {
                        Image(systemName: "person.crop.circle")
                    }
                }
            }
            .refreshable { await laden() }
        } detail: {
            if let t = termine.first(where: { $0.terminId == auswahl }) {
                detail(t)
            } else {
                ContentUnavailableView("Termin wählen", systemImage: "calendar")
            }
        }
        .task {
            while !Task.isCancelled {
                await laden()
                try? await Task.sleep(for: .seconds(15))
            }
        }
    }

    private struct Gruppe {
        let titel: String
        let termine: [TagesplanEintrag]
    }

    private var gruppen: [Gruppe] {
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
        if t.patient?.einwilligung == nil {
            StatusBadge("Einwilligung fehlt", art: .offen)
        } else if let b = t.behandlung {
            StatusBadge(status: Behandlungsstatus(roh: b.status))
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
                if let k = t.behandlerKuerzel { Text(k) }
                badge(t)
            }
            .font(.title3)
            .foregroundStyle(.secondary)
            Spacer()
            // Eine Hauptaktion, ganz unten, mindestens 96 pt (DESIGN.md). Aufnahme kommt in Etappe 2.
            Button {} label: {
                Label("Aufnahme starten", systemImage: "mic.fill")
                    .font(.title2.weight(.semibold))
                    .frame(maxWidth: .infinity, minHeight: 96)
            }
            .buttonStyle(.borderedProminent)
            .buttonBorderShape(.roundedRectangle(radius: Radius.ipadKnopf))
            .disabled(true)
            Text("Die Aufnahme kommt in der nächsten Etappe.")
                .font(.footnote)
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity)
        }
        .padding(32)
        .navigationBarTitleDisplayMode(.inline)
    }

    private func laden() async {
        guard let api = zustand.api, let raum = zustand.ich?.raumId ?? zustand.kopplung?.raumId else {
            fehler = "Dieses iPad ist keinem Raum zugeordnet. Beim Koppeln einen Raum wählen."
            return
        }
        do {
            termine = try await api.tagesplan(raumId: raum)
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }
}
