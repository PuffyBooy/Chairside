import ChairsideKern
import ChairsideUI
import SwiftUI

/// „Aufgaben“: Aufträge aus freigegebenen Einträgen zum Abhaken. Ohne Zitate und ohne Transkript.
struct AufgabenAnsicht: View {
    @Bindable var modell: AufgabenModell
    @Environment(\.praxis) private var praxis

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .aufgaben,
                       untertitel: "Aus freigegebenen Einträgen: Termine, Kostenvoranschläge, Labor. Erledigtes abhaken.") {
                Picker("Anzeige", selection: $modell.zeigeErledigte) {
                    Text("Offen (\(modell.offen.count))").tag(false)
                    Text("Erledigt").tag(true)
                }
                .pickerStyle(.segmented)
                .frame(width: 220)
                .labelsHidden()
            }
            FehlerText(modell.fehler)
            if modell.liste.isEmpty {
                ContentUnavailableView(modell.zeigeErledigte ? "Nichts erledigt" : "Alles erledigt",
                                       systemImage: "checklist",
                                       description: Text("Aufgaben entstehen, wenn eine Ärztin oder ein Arzt einen Eintrag freigibt."))
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 24) {
                        ForEach(modell.gruppen) { g in
                            VStack(alignment: .leading, spacing: 0) {
                                Label(Aufgabe.artText(g.art), systemImage: Aufgabe.symbol(g.art))
                                    .font(.headline)
                                    .padding(.bottom, 8)
                                ForEach(g.aufgaben) { a in zeile(a) }
                            }
                        }
                    }
                }
            }
        }
        .padding(28)
        .onChange(of: modell.zeigeErledigte) { _, _ in Task { await modell.laden() } }
    }

    private func zeile(_ a: Aufgabe) -> some View {
        VStack(spacing: 0) {
            HStack(alignment: .top, spacing: 14) {
                Button {
                    Task { await modell.umschalten(a) }
                } label: {
                    Image(systemName: a.erledigt ? "checkmark.circle.fill" : "circle")
                        .font(.title2)
                        .foregroundStyle(a.erledigt ? praxis.farben.basis : Farbe.textBlass)
                        .frame(width: 28, height: 28)
                }
                .buttonStyle(.plain)
                .disabled(modell.arbeitet.contains(a.id))
                .accessibilityLabel(a.erledigt ? "Wieder öffnen" : "Erledigt")

                VStack(alignment: .leading, spacing: 4) {
                    Text(a.text)
                        .strikethrough(a.erledigt)
                        .foregroundStyle(a.erledigt ? Farbe.textGedaempft : Farbe.text)
                    Text(details(a))
                        .font(.callout)
                        .foregroundStyle(Farbe.textGedaempft)
                }
                Spacer(minLength: 12)
                if let vorschlag = Zeit.zeitraum(von: a.terminVon, bis: a.terminBis), !a.erledigt {
                    StatusBadge("Vorschlag \(vorschlag)", art: .info)
                }
            }
            .padding(.vertical, 12)
            Divider().overlay(Farbe.linieFein)
        }
    }

    private func details(_ a: Aufgabe) -> String {
        var teile = [a.patient.name]
        if let f = a.frist { teile.append("gesagt: „\(f)“") }
        teile.append("Behandlung \(Zeit.tag(a.datum))" + (a.behandlerKuerzel.map { ", \($0)" } ?? ""))
        if a.erledigt, let von = a.erledigtVonKuerzel { teile.append("erledigt von \(von)") }
        return teile.joined(separator: " · ")
    }
}
