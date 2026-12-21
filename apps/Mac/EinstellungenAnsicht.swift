import AppKit
import ChairsideKern
import ChairsideUI
import SwiftUI

/// Einstellungen: Aussehen der Ordination (vorerst lokal), Gerät, Touch ID.
struct EinstellungenAnsicht: View {
    @Environment(AppZustand.self) private var zustand
    @State private var hex = ""
    @State private var entkoppelnFragen = false
    @State private var touchIDDa = false
    @State private var einstellungLaeuft = false
    @State private var einstellungFehler: String?

    var body: some View {
        @Bindable var zustand = zustand
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                Seitenkopf(bereich: .einstellungen, untertitel: "Aussehen der Ordination und dieses Gerät.") { EmptyView() }

                if zustand.ich?.istArzt == true {
                    abschnitt("Nach der Aufnahme") {
                        Form {
                            Picker("Nach der Aufnahme", selection: nachAufnahme) {
                                Text("Gleich am Gerät im Raum prüfen und freigeben").tag(Einstellungen.NachAufnahme.sofort)
                                Text("Speichern, später am Mac prüfen").tag(Einstellungen.NachAufnahme.spaeter)
                            }
                            .pickerStyle(.radioGroup)
                            .labelsHidden()
                            .disabled(einstellungLaeuft)
                            FehlerText(einstellungFehler)
                        }
                        .formStyle(.grouped)
                        Text("Gilt für dich auf allen Geräten der Praxis (iPad oder iMac im Raum).")
                            .font(.footnote)
                            .foregroundStyle(Farbe.textGedaempft)
                    }
                }

                abschnitt("Ordination") {
                    Form {
                        TextField("Name", text: $zustand.praxis.name)
                        TextField("Ort", text: $zustand.praxis.ort)
                        HStack {
                            TextField("Akzentfarbe", text: $hex, prompt: Text("#4E7D5B"))
                                .font(.body.monospaced())
                                .frame(width: 220)
                                .onSubmit(farbeUebernehmen)
                            ColorPicker("", selection: farbwahl, supportsOpacity: false).labelsHidden()
                            Button("Übernehmen", action: farbeUebernehmen).buttonStyle(SekundaerKnopfStil())
                        }
                        farbPruefung
                    }
                    .formStyle(.grouped)
                    Text("Kommt später vom Zentralserver, damit alle Geräte gleich aussehen. Bis dahin pro Gerät.")
                        .font(.footnote)
                        .foregroundStyle(Farbe.textGedaempft)
                }

                abschnitt("Dieses Gerät") {
                    Form {
                        if let k = zustand.kopplung {
                            LabeledContent("Name", value: k.name)
                            LabeledContent("Server", value: k.server)
                            LabeledContent("Geräte-ID", value: k.geraetId)
                            LabeledContent("Praxis-CA", value: k.caSha256.map { String($0.prefix(16)) + "…" } ?? "keine (nur Entwicklung)")
                        }
                        LabeledContent("Geräteschlüssel", value: schluesselort(zustand.geraeteschluessel?.ort))
                        if zustand.kopplung?.raumId != nil {
                            MikrofonWahl()
                        }
                        if let ich = zustand.ich {
                            LabeledContent("Touch ID für \(ich.anzeigename)") {
                                HStack {
                                    Text(touchIDDa ? "eingerichtet" : "nicht eingerichtet")
                                    if touchIDDa {
                                        Button("Entfernen") {
                                            zustand.touchIDEntfernen()
                                            touchIDDa = false
                                        }
                                    }
                                }
                            }
                        }
                    }
                    .formStyle(.grouped)
                    HStack {
                        Spacer()
                        Button("Gerät entkoppeln …") { entkoppelnFragen = true }
                            .buttonStyle(SekundaerKnopfStil())
                    }
                }
            }
            .padding(28)
            .frame(maxWidth: 820, alignment: .leading)
        }
        .onAppear {
            hex = zustand.praxis.akzentHex
            touchIDDa = zustand.ich.flatMap { zustand.touchIDSchluessel(fuer: $0.kuerzel) } != nil
        }
        .confirmationDialog("Gerät wirklich entkoppeln?", isPresented: $entkoppelnFragen) {
            Button("Entkoppeln", role: .destructive) { zustand.entkoppeln() }
        } message: {
            Text("Der Geräteschlüssel wird gelöscht. Danach braucht es einen neuen Kopplungscode. "
                + "Am Server sollte das Gerät zusätzlich widerrufen werden.")
        }
    }

    private var nachAufnahme: Binding<Einstellungen.NachAufnahme> {
        Binding(
            get: { zustand.ich?.nachAufnahme ?? .sofort },
            set: { wert in
                einstellungLaeuft = true
                Task {
                    defer { einstellungLaeuft = false }
                    do {
                        try await zustand.nachAufnahmeSetzen(wert)
                        einstellungFehler = nil
                    } catch {
                        einstellungFehler = error.localizedDescription
                    }
                }
            }
        )
    }

    private func abschnitt<Inhalt: View>(_ titel: String, @ViewBuilder inhalt: () -> Inhalt) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(titel).font(.system(size: 14.5, weight: .semibold))
            inhalt()
        }
    }

    private var farbwahl: Binding<Color> {
        Binding(
            get: { Color(RGB(hex: hex) ?? Akzent.salbei.basis) },
            set: { neu in
                if let c = NSColor(neu).usingColorSpace(.sRGB) {
                    hex = RGB(r: c.redComponent, g: c.greenComponent, b: c.blueComponent).hex
                }
            }
        )
    }

    @ViewBuilder private var farbPruefung: some View {
        if let rgb = RGB(hex: hex) {
            let probleme = Akzent.pruefe(rgb)
            if probleme.isEmpty {
                StatusBadge("Farbe passt (Kontrast \(String(format: "%.1f", rgb.kontrast(zu: .weiss))) : 1)", art: .erledigt)
            } else {
                ForEach(Array(probleme.enumerated()), id: \.offset) { _, p in
                    switch p {
                    case let .kontrastZuGering(k):
                        StatusBadge("Zu hell: weiße Schrift hat nur \(String(format: "%.1f", k)) : 1, nötig sind 4,5 : 1", art: .offen)
                    case .rotOderOrange:
                        StatusBadge("Rot- und Orangetöne sind für „Aufnahme“ reserviert", art: .offen)
                    }
                }
            }
        } else {
            StatusBadge("Farbe als #RRGGBB angeben", art: .neutral)
        }
    }

    private func farbeUebernehmen() {
        guard let rgb = RGB(hex: hex), Akzent.pruefe(rgb).isEmpty else { return }
        zustand.praxis.akzentHex = rgb.hex
    }

    private func schluesselort(_ ort: Schluesselort?) -> String {
        switch ort {
        case .secureEnclave: return "Secure Enclave"
        case .schluesselbund: return "Schlüsselbund (Notlösung, kein Secure Enclave)"
        case nil: return "fehlt"
        }
    }
}
