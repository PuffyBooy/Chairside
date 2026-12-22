import ChairsideKern
import ChairsideUI
import SwiftUI

/// Anmeldung am iPad: runde Personen-Avatare in einer Reihe, darunter Code-Eingabe mit runden
/// Zifferntasten wie am Sperrbildschirm (Mockup design/gewaehlt/ipad-Login.png).
struct IPadAnmeldung: View {
    @State private var modell: AnmeldeModell
    @Environment(\.praxis) private var praxis

    init(zustand: AppZustand) {
        _modell = State(initialValue: AnmeldeModell(zustand: zustand))
    }

    var body: some View {
        VStack(spacing: 32) {
            HStack(spacing: 12) {
                PraxisLogo(groesse: 44)
                Text(praxis.name).font(.title2.weight(.semibold))
            }
            .padding(.top, 40)

            if let hinweis = modell.zustand.anmeldeHinweis {
                StatusBadge(hinweis, art: .offen, gross: true)
            }

            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 36) {
                    ForEach(modell.kacheln) { k in person(k) }
                }
                .padding(.horizontal, 40)
                .padding(.vertical, 8)
                .frame(minWidth: 600)
            }
            .frame(height: 170)

            if let g = modell.gewaehlt {
                VStack(spacing: 20) {
                    Text("Code für \(g.anzeigename) eingeben").font(.title3)
                    PINPunkte(anzahl: modell.pin.count, laenge: AnmeldeModell.pinLaenge, fehlversuche: modell.fehlversuche)
                    // Fester Platz, damit die Tasten beim Prüfen nicht springen
                    LadeAnzeige(modell.laeuft)
                    FehlerText(modell.fehler)
                    Zifferntasten(groesse: 84, eingabe: modell.ziffer, loeschen: modell.loeschen)
                        .disabled(modell.laeuft)
                }
            } else {
                Text("Bitte Person antippen").font(.title3).foregroundStyle(.secondary)
                FehlerText(modell.fehler)
                if modell.zertifikatFalsch {
                    NeuKoppelnHinweis(zustand: modell.zustand).frame(maxWidth: 520)
                }
            }
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color(.systemGroupedBackground))
        .task { await modell.laden() }
        .refreshable { await modell.laden() }
    }

    private func person(_ k: Kachel) -> some View {
        let aktiv = modell.gewaehlt == k
        return Button {
            modell.gewaehlt = k
        } label: {
            VStack(spacing: 10) {
                Avatar(k.anzeigename, groesse: 104, stil: .grau)
                    .padding(5)
                    .overlay(Circle().strokeBorder(aktiv ? praxis.farben.basis : .clear, lineWidth: 4))
                Text(k.anzeigename)
                    .font(.body.weight(aktiv ? .semibold : .regular))
                    .foregroundStyle(aktiv ? .primary : .secondary)
            }
            .frame(minWidth: 120)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }
}
