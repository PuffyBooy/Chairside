import ChairsideKern
import ChairsideUI
import SwiftUI

/// „Freigaben“: links die Einträge, rechts der gewählte Eintrag (Mockup design/gewaehlt/mac-Freigabe.png).
struct FreigabenAnsicht: View {
    @Bindable var modell: FreigabenModell
    @Environment(\.praxis) private var praxis

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .freigaben,
                       untertitel: "Nur Ärzt:innen können freigeben. Danach geht der Eintrag in die Ordinationssoftware.",
                       zusatz: modell.eintrag?.kontext.patientName) {
                suchfeld
            }

            HStack(spacing: 8) {
                ForEach(FreigabenModell.Filter.allCases) { f in chip(f) }
                Spacer()
                LadeAnzeige(modell.laedt)
            }

            FehlerText(modell.fehler)

            HStack(alignment: .top, spacing: 20) {
                liste.frame(width: 340)
                if let e = modell.eintrag {
                    EintragAnsicht(eintrag: e)
                } else {
                    ContentUnavailableView(modell.gefiltert.isEmpty ? "Nichts offen" : "Eintrag wählen",
                                           systemImage: "checkmark.seal",
                                           description: Text(modell.gefiltert.isEmpty
                                               ? "Hier erscheinen Einträge, sobald eine Aufnahme ausgewertet ist."
                                               : "Links einen Eintrag auswählen."))
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            }
            .frame(maxHeight: .infinity)
        }
        .padding(28)
    }

    private var suchfeld: some View {
        HStack(spacing: 6) {
            Image(systemName: "magnifyingglass").foregroundStyle(Farbe.textBlass)
            TextField("Suchen …", text: $modell.suche).textFieldStyle(.plain)
        }
        .padding(.horizontal, 10)
        .frame(width: 240, height: 34)
        .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).strokeBorder(Farbe.linie))
    }

    private func chip(_ f: FreigabenModell.Filter) -> some View {
        let aktiv = modell.filter == f
        return Button {
            modell.filtern(f)
        } label: {
            HStack(spacing: 8) {
                Text(f.titel).font(.body.weight(.medium))
                Text("\(modell.anzahl(f))")
                    .font(.caption.weight(.semibold))
                    .monospacedDigit()
                    .padding(.horizontal, 6)
                    .padding(.vertical, 1)
                    .background(Capsule().fill(aktiv ? Color.white.opacity(0.22) : Farbe.linieFein))
            }
            .foregroundStyle(aktiv ? .white : Farbe.text)
            .padding(.horizontal, 14)
            .frame(height: 34)
        }
        .buttonStyle(ChipStil(aktiv: aktiv))
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }

    private var liste: some View {
        AuswahlListe(ids: modell.gefiltert.map(\.id), auswahl: $modell.auswahl) {
            ForEach(modell.gefiltert) { b in karte(b) }
        }
    }

    private func karte(_ b: Behandlung) -> some View {
        let aktiv = modell.auswahl == b.id
        let zeit = Zeit.lies(b.statusSeit).map { Zeit.kurz($0) } ?? ""
        let unterzeile = [praxis.raumname(modell.raum(fuer: b)), Zeit.minuten(ms: b.dauerMs)].compactMap { $0 }.joined(separator: " · ")
        return Button {
            modell.auswahl = b.id
        } label: {
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Text(modell.name(fuer: b)).font(.headline)
                    Spacer()
                    Text(zeit).font(.callout).monospacedDigit().foregroundStyle(Farbe.textGedaempft)
                }
                HStack {
                    Text(unterzeile).font(.callout).foregroundStyle(Farbe.textGedaempft)
                    Spacer()
                    StatusBadge(status: b.zustand, offeneRueckfragen: b.offeneRueckfragen)
                }
            }
            .padding(16)
        }
        .buttonStyle(KartenStil(gewaehlt: aktiv))
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }
}

/// Filter-Chip: wie ein Sekundärknopf, aktiv in Akzent.
private struct ChipStil: ButtonStyle {
    let aktiv: Bool

    func makeBody(configuration: Configuration) -> some View {
        Flaeche(configuration: configuration, aktiv: aktiv)
    }

    private struct Flaeche: View {
        let configuration: ButtonStyleConfiguration
        let aktiv: Bool
        @State private var maus = false
        @Environment(\.praxis) private var praxis

        var body: some View {
            let form = RoundedRectangle(cornerRadius: Radius.steuerelement)
            configuration.label
                .background(form.fill(aktiv ? praxis.farben.basis
                        : (configuration.isPressed ? Farbe.linie : (maus ? Farbe.tabellenkopf : Farbe.flaeche))))
                .overlay(form.strokeBorder(aktiv ? praxis.farben.dunkel : (maus ? Farbe.linieStark : Farbe.linie)))
                .contentShape(Rectangle())
                .onHover { maus = $0 }
                .animation(Bewegung.kurz, value: maus)
                .animation(Bewegung.kurz, value: aktiv)
        }
    }
}
