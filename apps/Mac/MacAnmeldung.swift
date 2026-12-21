import ChairsideKern
import ChairsideUI
import SwiftUI

/// Anmeldung am Mac: Karte mit Personenkacheln und PIN-Feld, Touch ID für eingerichtete Personen.
struct MacAnmeldung: View {
    @State private var modell: AnmeldeModell
    @Environment(\.praxis) private var praxis
    @FocusState private var pinFokus: Bool

    init(zustand: AppZustand) {
        _modell = State(initialValue: AnmeldeModell(zustand: zustand))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 24) {
            HStack(spacing: 12) {
                PraxisLogo(groesse: 40)
                VStack(alignment: .leading, spacing: 2) {
                    Text(praxis.name).font(.title3.weight(.semibold))
                    if !praxis.ort.isEmpty {
                        Text(praxis.ort).foregroundStyle(Farbe.textGedaempft)
                    }
                }
                Spacer()
                Button {
                    Task { await modell.laden() }
                } label: {
                    Image(systemName: "arrow.clockwise")
                }
                .buttonStyle(SekundaerKnopfStil())
                .help("Personen neu laden")
            }

            if let hinweis = modell.zustand.anmeldeHinweis {
                StatusBadge(hinweis, art: .offen, gross: true)
            }

            Text("Wer meldet sich an?").font(.headline)

            LazyVGrid(columns: [GridItem(.adaptive(minimum: 140), spacing: 12)], spacing: 12) {
                ForEach(modell.kacheln) { k in
                    personenKachel(k)
                }
            }

            if let gewaehlt = modell.gewaehlt {
                Divider()
                VStack(alignment: .leading, spacing: 12) {
                    Text("PIN für \(gewaehlt.anzeigename)").font(.headline)
                    HStack(spacing: 12) {
                        SecureField("PIN", text: Binding(get: { modell.pin }, set: { modell.setzePIN($0) }))
                            .textFieldStyle(.roundedBorder)
                            .font(.title3.monospacedDigit())
                            .frame(width: 180)
                            .focused($pinFokus)
                            .onSubmit { Task { await modell.mitPIN() } }
                        Button("Anmelden") { Task { await modell.mitPIN() } }
                            .buttonStyle(PrimaerKnopfStil())
                            .disabled(modell.pin.isEmpty || modell.laeuft)
                        if modell.hatTouchID {
                            Button {
                                Task { await modell.mitTouchID() }
                            } label: {
                                Label("Mit Touch ID", systemImage: "touchid")
                            }
                            .buttonStyle(SekundaerKnopfStil())
                            .disabled(modell.laeuft)
                        }
                        if modell.laeuft { ProgressView().controlSize(.small) }
                    }
                }
            }

            FehlerText(modell.fehler)
            if modell.zertifikatFalsch {
                NeuKoppelnHinweis(zustand: modell.zustand)
            }
        }
        .padding(32)
        .frame(width: 640)
        .background(RoundedRectangle(cornerRadius: Radius.inhalt).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.inhalt).strokeBorder(Farbe.linie))
        .task { await modell.laden() }
        .onChange(of: modell.gewaehlt) { _, neu in
            pinFokus = true
            if neu != nil, modell.hatTouchID { Task { await modell.mitTouchID() } }
        }
    }

    private func personenKachel(_ k: Kachel) -> some View {
        let aktiv = modell.gewaehlt == k
        return Button {
            modell.gewaehlt = k
        } label: {
            VStack(spacing: 10) {
                Avatar(k.anzeigename, groesse: 52)
                Text(k.anzeigename)
                    .font(.callout.weight(aktiv ? .semibold : .regular))
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
            }
            .frame(maxWidth: .infinity, minHeight: 116)
            .background(RoundedRectangle(cornerRadius: Radius.karte).fill(aktiv ? praxis.farben.toenung : Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.karte)
                .strokeBorder(aktiv ? praxis.farben.basis : Farbe.linie, lineWidth: aktiv ? 1.5 : 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }
}

/// Nach der ersten PIN-Anmeldung auf diesem Mac: Touch ID einrichten?
struct TouchIDAngebot: View {
    @Environment(AppZustand.self) private var zustand
    @State private var laeuft = false
    @State private var fehler: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Label("Touch ID einrichten?", systemImage: "touchid").font(.title3.weight(.semibold))
            Text("Dann geht die Anmeldung und die Freigabe von Einträgen auf diesem Mac mit dem Finger statt mit der PIN. "
                + "Der Schlüssel bleibt auf diesem Mac und gilt nur für dich.")
                .fixedSize(horizontal: false, vertical: true)
            Text("Wichtig: Touch ID kennt nur die Finger, die in macOS für dieses Benutzerkonto hinterlegt sind. "
                + "Teilen sich mehrere Personen ein macOS-Konto, kann jeder hinterlegte Finger auch deinen Schlüssel freigeben.")
                .font(.callout)
                .foregroundStyle(BadgeArt.offen.vordergrund)
                .padding(10)
                .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(BadgeArt.offen.hintergrund))
                .fixedSize(horizontal: false, vertical: true)
            FehlerText(fehler)
            HStack {
                Button("Nicht mehr fragen") { entscheiden(einrichten: false, nie: true) }
                    .buttonStyle(.link)
                Spacer()
                Button("Später") { entscheiden(einrichten: false) }
                    .buttonStyle(SekundaerKnopfStil())
                Button("Einrichten") { entscheiden(einrichten: true) }
                    .buttonStyle(PrimaerKnopfStil())
                    .keyboardShortcut(.defaultAction)
                    .disabled(laeuft)
            }
        }
        .padding(24)
        .frame(width: 480)
    }

    private func entscheiden(einrichten: Bool, nie: Bool = false) {
        laeuft = true
        Task {
            fehler = await zustand.touchIDEntscheiden(einrichten: einrichten, nie: nie)
            laeuft = false
        }
    }
}
