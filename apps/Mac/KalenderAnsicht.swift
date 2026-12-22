import ChairsideKern
import ChairsideUI
import SwiftUI

/// „Kalender“: ein Tag, eine Spalte pro Raum (Mockup design/gewaehlt/mac-Kalender.png, vereinfacht).
/// Termine anlegen und stornieren, bis die Ordinationssoftware den Kalender liefert.
struct KalenderAnsicht: View {
    @Bindable var modell: KalenderModell
    /// Zur Akte der Person springen
    let oeffneAkte: (String) -> Void
    @Environment(\.praxis) private var praxis
    @Environment(AppZustand.self) private var zustand
    @State private var neuerTermin = false
    @State private var gewaehlt: TagesplanEintrag?

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .kalender, untertitel: Zeit.langesDatum(modell.tag)) {
                HStack(spacing: 8) {
                    LadeAnzeige(modell.laedt)
                    Button { modell.blaettern(-1) } label: { Image(systemName: "chevron.left") }
                        .buttonStyle(SekundaerKnopfStil())
                        .accessibilityLabel("Tag davor")
                    Button("Heute") { modell.blaettern(0) }
                        .buttonStyle(SekundaerKnopfStil())
                        .disabled(modell.istHeute)
                    Button { modell.blaettern(1) } label: { Image(systemName: "chevron.right") }
                        .buttonStyle(SekundaerKnopfStil())
                        .accessibilityLabel("Tag danach")
                    Button {
                        neuerTermin = true
                    } label: {
                        Label("Neuer Termin", systemImage: "plus")
                    }
                    .buttonStyle(PrimaerKnopfStil())
                    .disabled(modell.stamm.raeume.isEmpty || modell.stamm.behandler.isEmpty)
                }
            }

            FehlerText(modell.fehler)
            if let m = modell.meldung, modell.fehler == nil {
                Label(m, systemImage: "checkmark.circle").foregroundStyle(BadgeArt.erledigt.vordergrund)
                    .transition(.opacity)
            }

            if modell.stamm.geladen && (modell.stamm.raeume.isEmpty || modell.stamm.behandler.isEmpty) {
                ContentUnavailableView("Noch keine Räume oder Ärzt:innen", systemImage: "calendar",
                                       description: Text("Als Admin anmelden und unter „Räume & Geräte“ und „Personen“ anlegen."))
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                KalenderRaster(modell: modell) { t in
                    modell.meldung = nil
                    gewaehlt = t
                }
            }
        }
        .padding(28)
        .animation(Bewegung.mittel, value: modell.meldung)
        .task(id: modell.meldung) {
            // Bestätigung nach einer Weile wieder ausblenden
            guard modell.meldung != nil else { return }
            try? await Task.sleep(for: .seconds(8))
            if !Task.isCancelled { modell.meldung = nil }
        }
        .task(id: Zeit.isoTag(modell.tag)) {
            // Bei jedem Ereignis vom Server neu laden (Termine, Status der Behandlungen), sonst alle 15 s
            while !Task.isCancelled {
                await modell.laden()
                await zustand.warteAufAenderung(sonst: .seconds(15))
            }
        }
        .sheet(isPresented: $neuerTermin) {
            NeuerTerminAnsicht(modell: modell)
                .environment(\.praxis, praxis)
                .preferredColorScheme(.light)
        }
        .sheet(item: $gewaehlt) { t in
            TerminAnsicht(termin: t, modell: modell, oeffneAkte: { pid in
                gewaehlt = nil
                oeffneAkte(pid)
            })
            .environment(\.praxis, praxis)
            .preferredColorScheme(.light)
        }
    }
}

/// Ein Termin: Angaben, zur Akte, stornieren, im Testmodus das Beispielgespräch.
private struct TerminAnsicht: View {
    let termin: TagesplanEintrag
    let modell: KalenderModell
    let oeffneAkte: (String) -> Void
    @Environment(\.dismiss) private var schliessen
    @Environment(\.praxis) private var praxis
    @State private var stornoFragen = false

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack {
                Text(termin.patient?.name ?? "Termin").font(.title2.weight(.semibold))
                Spacer()
                let b = KalenderModell.badge(termin)
                StatusBadge(b.text, art: b.art)
            }
            Form {
                LabeledContent("Zeit", value: zeit)
                LabeledContent("Raum", value: praxis.raumname(modell.stamm.raum(raumId)))
                LabeledContent("Behandler:in", value: modell.stamm.person(termin.behandlerId)?.anzeigename ?? termin.behandlerKuerzel ?? "")
                if let titel = termin.titel { LabeledContent("Art", value: titel) }
                if let p = termin.patient {
                    LabeledContent("Nummer", value: p.externeId)
                    LabeledContent("Einwilligung", value: p.einwilligung == nil ? "fehlt (in der Akte erfassen)" : "liegt vor")
                }
            }
            .formStyle(.grouped)

            if let k = termin.letzteKurzfassung { LetztesMal(k) }

            if modell.stamm.testmodus && termin.behandlung == nil && modell.ich.darfBehandeln && termin.patient?.einwilligung != nil {
                VStack(alignment: .leading, spacing: 6) {
                    Button {
                        Task {
                            await modell.beispielEinspielen(termin)
                            schliessen()
                        }
                    } label: {
                        Label("Beispielgespräch einspielen", systemImage: "text.bubble")
                    }
                    .buttonStyle(SekundaerKnopfStil())
                    Text("Nur im Testmodus: Statt einer Aufnahme nimmt der Server ein Rollenspiel-Transkript (nur Platzhalter). Danach den Eintrag unter „Freigaben“ prüfen.")
                        .font(.footnote)
                        .foregroundStyle(Farbe.textGedaempft)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }

            HStack {
                if termin.behandlung == nil {
                    Button("Stornieren", role: .destructive) { stornoFragen = true }
                        .buttonStyle(SekundaerKnopfStil())
                }
                Spacer()
                Button("Schließen") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
                if let p = termin.patient {
                    Button("Zur Akte") { oeffneAkte(p.id) }
                        .buttonStyle(PrimaerKnopfStil())
                        .keyboardShortcut(.defaultAction)
                }
            }
        }
        .padding(24)
        .frame(width: 520)
        .disabled(modell.arbeitet.contains(termin.terminId))
        .confirmationDialog("Termin stornieren?", isPresented: $stornoFragen) {
            Button("Stornieren", role: .destructive) {
                Task {
                    await modell.stornieren(termin)
                    schliessen()
                }
            }
        } message: {
            Text("Der Termin verschwindet aus dem Tagesplan des Raums.")
        }
    }

    private var raumId: String { termin.raumId ?? "" }

    private var zeit: String {
        guard let b = Zeit.lies(termin.beginn), let e = Zeit.lies(termin.ende) else { return "" }
        return "\(Zeit.datum(b)), \(Zeit.uhrzeit(b))–\(Zeit.uhrzeit(e))"
    }
}
