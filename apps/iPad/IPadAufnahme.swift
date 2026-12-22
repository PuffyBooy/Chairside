import ChairsideKern
import ChairsideUI
import SwiftUI
import UIKit

/// Aufnahme am iPad: Name groß, Zeit, Pegel beider Sender, unten Pause und Beenden (je ≥ 96 pt).
/// Das Display bleibt während der Aufnahme an.
struct IPadAufnahmeAnsicht: View {
    let aufnahme: AufnahmeModell
    /// Nur die behandelnde Ärztin / der Arzt darf verwerfen (Server prüft das auch).
    let darfVerwerfen: Bool
    @State private var verwerfenFragen = false

    var body: some View {
        VStack(spacing: 28) {
            HStack {
                StatusBadge(aufnahme.phase == .pausiert ? "Pausiert" : "Aufnahme",
                            art: aufnahme.phase == .pausiert ? .neutral : .aufnahme, gross: true)
                Spacer()
                verbindung
            }
            VStack(spacing: 8) {
                Text(aufnahme.kontext.patientName).font(.system(size: 44, weight: .bold))
                Text([aufnahme.kontext.raumName, aufnahme.kontext.behandlerName].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(.title3).foregroundStyle(.secondary)
            }
            Text(Dauer.text(aufnahme.sekunden))
                .font(.system(size: 104, weight: .light))
                .monospacedDigit()
                .accessibilityLabel("Aufnahmezeit \(Dauer.text(aufnahme.sekunden))")

            PegelAnzeige(links: aufnahme.pegelLinks, rechts: aufnahme.pegelRechts,
                         uebersteuert: aufnahme.uebersteuert, mono: aufnahme.mono, hoehe: 16)
                .font(.title3)
                .frame(maxWidth: 560)
            if !aufnahme.eingang.isEmpty {
                Text(aufnahme.eingang).font(.footnote).foregroundStyle(.secondary)
            }
            if aufnahme.phase == .laeuft || aufnahme.phase == .pausiert {
                Button {
                    Task { await aufnahme.senderVertauschen() }
                } label: {
                    Label(aufnahme.senderVertauscht ? "Sender vertauscht: Sender 1 = Patient:in" : "Sender vertauscht?",
                          systemImage: "arrow.left.arrow.right")
                        .frame(minHeight: 44)
                }
                .buttonStyle(.bordered)
                .disabled(aufnahme.aktionLaeuft)
            }
            FehlerText(aufnahme.fehler)

            Spacer()
            knoepfe
        }
        .padding(40)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color(.systemGroupedBackground))
        .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
        .onDisappear { UIApplication.shared.isIdleTimerDisabled = false }
        .confirmationDialog("Aufnahme verwerfen?", isPresented: $verwerfenFragen, titleVisibility: .visible) {
            Button("Verwerfen und Audio löschen", role: .destructive) { Task { await aufnahme.verwerfen() } }
        } message: {
            Text("Es entsteht kein Eintrag. Das lässt sich nicht rückgängig machen.")
        }
    }

    @ViewBuilder private var verbindung: some View {
        if aufnahme.verbunden {
            Label(aufnahme.offeneBloecke > 3 ? "Wird übertragen (\(aufnahme.offeneBloecke) s)" : "Verbunden",
                  systemImage: "wifi")
                .foregroundStyle(.secondary)
        } else {
            Label("Keine Verbindung. Aufnahme läuft weiter, wird nachgeschickt.", systemImage: "wifi.slash")
                .foregroundStyle(BadgeArt.offen.schrift)
        }
    }

    @ViewBuilder private var knoepfe: some View {
        switch aufnahme.phase {
        case .laeuft, .pausiert:
            HStack(spacing: 20) {
                Button {
                    aufnahme.phase == .pausiert ? aufnahme.fortsetzen() : aufnahme.pausieren()
                } label: {
                    Label(aufnahme.phase == .pausiert ? "Weiter" : "Pause",
                          systemImage: aufnahme.phase == .pausiert ? "record.circle" : "pause.fill")
                        .font(.title2.weight(.semibold))
                        .frame(maxWidth: .infinity, minHeight: 96)
                }
                .buttonStyle(.bordered)
                Button {
                    aufnahme.beenden()
                } label: {
                    Label("Beenden", systemImage: "stop.fill")
                        .font(.title2.weight(.semibold))
                        .frame(maxWidth: .infinity, minHeight: 96)
                }
                .buttonStyle(.borderedProminent)
                .tint(Farbe.aufnahmeRot)
            }
            .buttonBorderShape(.roundedRectangle(radius: Radius.ipadKnopf))
            .disabled(aufnahme.aktionLaeuft)
            if darfVerwerfen {
                Button("Aufnahme verwerfen", role: .destructive) { verwerfenFragen = true }
                    .font(.body)
                    .frame(minHeight: 44)
            }
        case .beendet:
            VStack(spacing: 16) {
                ProgressView("Rest wird übertragen …").controlSize(.large)
                if aufnahme.stoppHaengt {
                    Text("Der Server bestätigt nicht. Fehlende Sekunden zählen sonst als Stille.")
                        .foregroundStyle(.secondary)
                    Button {
                        Task { await aufnahme.ueberServerBeenden() }
                    } label: {
                        Text("Trotzdem beenden").font(.title3.weight(.semibold)).frame(maxWidth: .infinity, minHeight: 64)
                    }
                    .buttonStyle(.bordered)
                    .disabled(aufnahme.aktionLaeuft)
                }
            }
        case .bereit, .fertig, .verworfen:
            ProgressView()
        }
    }
}
