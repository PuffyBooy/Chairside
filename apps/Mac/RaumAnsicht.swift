import ChairsideKern
import ChairsideUI
import SwiftUI

/// Raum-Mac (iMac im Behandlungsraum statt iPad): links der Tagesplan, rechts Termin, Aufnahme oder Eintrag.
/// Gleicher Ablauf wie am iPad (`RaumModell`), im Stil „Klar“.
struct RaumAnsicht: View {
    @Bindable var raum: RaumModell
    @Environment(\.praxis) private var praxis
    @Environment(AppZustand.self) private var zustand

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .raum, untertitel: "Heute in \(raum.raumName). Aufnahme, Rückfragen und Freigabe direkt hier.",
                       zusatz: zusatz) {
                if raum.startet { ProgressView().controlSize(.small) }
            }
            FehlerText(raum.fehler)
            if let h = raum.hinweis {
                StatusBadge(h, art: .erledigt, gross: true)
            }
            HStack(alignment: .top, spacing: 20) {
                plan.frame(width: 340)
                rechts.frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            .frame(maxHeight: .infinity)
        }
        .padding(28)
        .task {
            while !Task.isCancelled {
                if case .plan = raum.schritt { await raum.laden() }
                await zustand.warteAufAenderung(sonst: .seconds(15))
            }
        }
    }

    private var zusatz: String? {
        switch raum.schritt {
        case .plan: return nil
        case let .aufnahme(a): return a.kontext.patientName
        case let .pruefen(e): return e.kontext.patientName
        }
    }

    // MARK: Tagesplan

    private var plan: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 10) {
                ForEach(raum.gruppen) { g in
                    Text(g.titel.uppercased())
                        .font(.system(size: 11.5, weight: .semibold))
                        .tracking(0.6)
                        .foregroundStyle(Farbe.textBlass)
                        .padding(.top, 6)
                    ForEach(g.termine) { t in karte(t) }
                }
                if raum.termine.isEmpty {
                    Text("Heute keine Termine in diesem Raum.").foregroundStyle(Farbe.textGedaempft)
                }
            }
        }
        .disabled(raum.nimmtAuf)
    }

    private func karte(_ t: TagesplanEintrag) -> some View {
        let aktiv = raum.auswahl == t.terminId
        return Button {
            raum.auswahl = t.terminId
            if case .pruefen = raum.schritt { Task { await raum.zumPlan() } }
        } label: {
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Text(t.patient?.name ?? "Platzhalter").font(.headline)
                    Spacer()
                    Text(Zeit.lies(t.beginn).map(Zeit.uhrzeit) ?? "").font(.callout).monospacedDigit()
                        .foregroundStyle(Farbe.textGedaempft)
                }
                HStack {
                    Text([t.titel, raum.behandlerName(t)].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "))
                        .font(.callout).foregroundStyle(Farbe.textGedaempft)
                    Spacer()
                    badge(t)
                }
            }
            .padding(16)
            .background(RoundedRectangle(cornerRadius: Radius.karte).fill(aktiv ? praxis.farben.toenung : Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.karte)
                .strokeBorder(aktiv ? praxis.farben.basis : Farbe.linie, lineWidth: aktiv ? 1.5 : 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(aktiv ? .isSelected : [])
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

    // MARK: Rechte Seite

    @ViewBuilder private var rechts: some View {
        switch raum.schritt {
        case .plan:
            if let t = raum.gewaehlt {
                termin(t)
            } else {
                ContentUnavailableView("Termin wählen", systemImage: "calendar")
            }
        case let .aufnahme(a):
            MacAufnahmeAnsicht(aufnahme: a, darfVerwerfen: raum.ich.benutzerId == a.behandlerId)
        case let .pruefen(e):
            EintragAnsicht(eintrag: e)
        }
    }

    private func termin(_ t: TagesplanEintrag) -> some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Text(t.patient?.name ?? "Platzhalter").font(.system(size: 24, weight: .semibold))
                Spacer()
                badge(t)
            }
            let zeit = Zeit.lies(t.beginn).flatMap { b in Zeit.lies(t.ende).map { "\(Zeit.uhrzeit(b))–\(Zeit.uhrzeit($0))" } }
            Text([zeit, t.titel, raum.behandlerName(t)].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "))
                .foregroundStyle(Farbe.textGedaempft)
            if let k = t.letzteKurzfassung { LetztesMal(k) }
            Spacer()
            HStack {
                Spacer()
                switch raum.moeglichkeit(t) {
                case .aufnehmen:
                    Text("Vor dem Start: Beide Sender eingeschaltet und angesteckt?").foregroundStyle(Farbe.textGedaempft)
                    Button {
                        Task { await raum.aufnahmeStarten(t) }
                    } label: {
                        Label("Aufnahme starten", systemImage: "mic.fill").frame(minWidth: 200, minHeight: 44)
                    }
                    .buttonStyle(PrimaerKnopfStil())
                    .disabled(raum.startet)
                    .keyboardShortcut(.return, modifiers: [.command])
                case .einwilligungFehlt:
                    Text("Ohne gültige Einwilligung keine Aufnahme.").foregroundStyle(Farbe.textGedaempft)
                case .haengendeAufnahme:
                    Text("Am Server läuft noch eine Aufnahme, aber nicht in dieser App.").foregroundStyle(Farbe.textGedaempft)
                    Button("Aufnahme beenden") { Task { await raum.haengendeBeenden(t) } }
                        .buttonStyle(SekundaerKnopfStil())
                case .oeffnen:
                    Button("Eintrag öffnen") { raum.oeffnen(t) }
                        .buttonStyle(PrimaerKnopfStil())
                case .nichts:
                    EmptyView()
                }
            }
        }
        .padding(24)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
    }
}

// MARK: - Aufnahme am Mac

private struct MacAufnahmeAnsicht: View {
    let aufnahme: AufnahmeModell
    let darfVerwerfen: Bool
    @State private var verwerfenFragen = false

    var body: some View {
        VStack(alignment: .leading, spacing: 24) {
            HStack {
                StatusBadge(aufnahme.phase == .pausiert ? "Pausiert" : "Aufnahme",
                            art: aufnahme.phase == .pausiert ? .neutral : .aufnahme, gross: true)
                Spacer()
                if aufnahme.verbunden {
                    Label(aufnahme.offeneBloecke > 3 ? "Wird übertragen (\(aufnahme.offeneBloecke) s)" : "Verbunden", systemImage: "network")
                        .foregroundStyle(Farbe.textGedaempft)
                } else {
                    Label("Keine Verbindung. Aufnahme läuft weiter, wird nachgeschickt.", systemImage: "network.slash")
                        .foregroundStyle(BadgeArt.offen.vordergrund)
                }
            }
            Text(Dauer.text(aufnahme.sekunden))
                .font(.system(size: 64, weight: .semibold, design: .rounded))
                .monospacedDigit()
            PegelAnzeige(links: aufnahme.pegelLinks, rechts: aufnahme.pegelRechts,
                         uebersteuert: aufnahme.uebersteuert, mono: aufnahme.mono)
                .frame(maxWidth: 520)
            if !aufnahme.eingang.isEmpty {
                Text("Eingang: \(aufnahme.eingang). Anderes Mikrofon unter Einstellungen › Dieses Gerät.")
                    .font(.footnote).foregroundStyle(Farbe.textGedaempft)
            }
            if aufnahme.phase == .laeuft || aufnahme.phase == .pausiert {
                Button {
                    Task { await aufnahme.senderVertauschen() }
                } label: {
                    Label(aufnahme.senderVertauscht ? "Sender vertauscht: Sender 1 = Patient:in" : "Sender vertauscht?",
                          systemImage: "arrow.left.arrow.right")
                }
                .buttonStyle(SekundaerKnopfStil())
                .disabled(aufnahme.aktionLaeuft)
            }
            FehlerText(aufnahme.fehler)
            Spacer()
            HStack(spacing: 12) {
                switch aufnahme.phase {
                case .laeuft, .pausiert:
                    if darfVerwerfen {
                        Button("Verwerfen …") { verwerfenFragen = true }.buttonStyle(SekundaerKnopfStil())
                    }
                    Spacer()
                    Button(aufnahme.phase == .pausiert ? "Weiter" : "Pause") {
                        aufnahme.phase == .pausiert ? aufnahme.fortsetzen() : aufnahme.pausieren()
                    }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.space, modifiers: [])
                    Button {
                        aufnahme.beenden()
                    } label: {
                        Label("Beenden", systemImage: "stop.fill").frame(minWidth: 160, minHeight: 44)
                    }
                    .buttonStyle(PrimaerKnopfStil())
                    .keyboardShortcut(.return, modifiers: [.command])
                case .beendet:
                    ProgressView().controlSize(.small)
                    Text("Rest wird übertragen …").foregroundStyle(Farbe.textGedaempft)
                    Spacer()
                    if aufnahme.stoppHaengt {
                        Button("Trotzdem beenden") { Task { await aufnahme.ueberServerBeenden() } }
                            .buttonStyle(SekundaerKnopfStil())
                            .help("Fehlende Sekunden zählen dann als Stille.")
                    }
                case .bereit, .fertig, .verworfen:
                    ProgressView().controlSize(.small)
                }
            }
            .disabled(aufnahme.aktionLaeuft)
        }
        .padding(24)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
        .confirmationDialog("Aufnahme verwerfen?", isPresented: $verwerfenFragen) {
            Button("Verwerfen und Audio löschen", role: .destructive) { Task { await aufnahme.verwerfen() } }
        } message: {
            Text("Es entsteht kein Eintrag. Das lässt sich nicht rückgängig machen.")
        }
    }
}
