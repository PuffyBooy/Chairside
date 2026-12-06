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
                       zusatz: modell.detail.map { modell.name(fuer: $0.behandlung) }) {
                suchfeld
            }

            HStack(spacing: 8) {
                ForEach(FreigabenModell.Filter.allCases) { f in chip(f) }
                Spacer()
                if modell.laedt { ProgressView().controlSize(.small) }
            }

            FehlerText(modell.fehler)

            HStack(alignment: .top, spacing: 20) {
                liste.frame(width: 340)
                if modell.detail != nil {
                    EintragAnsicht(modell: modell)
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
            modell.filter = f
            modell.auswahl = modell.gefiltert.first?.id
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
            .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(aktiv ? praxis.farben.basis : Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).strokeBorder(aktiv ? praxis.farben.dunkel : Farbe.linie))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }

    private var liste: some View {
        ScrollView {
            LazyVStack(spacing: 10) {
                ForEach(modell.gefiltert) { b in karte(b) }
            }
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
            .background(RoundedRectangle(cornerRadius: Radius.karte).fill(aktiv ? praxis.farben.toenung : Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.karte)
                .strokeBorder(aktiv ? praxis.farben.basis : Farbe.linie, lineWidth: aktiv ? 1.5 : 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }
}
