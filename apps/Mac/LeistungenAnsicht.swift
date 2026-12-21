import AppKit
import ChairsideKern
import ChairsideUI
import Foundation
import Observation
import SwiftUI

/// „Leistungen“: was freigegebene Einträge an Leistungen enthalten, für einen Zeitraum (Tag der Freigabe).
/// Chairside rechnet nicht ab; die Liste dient zum Abgleich mit der Ordinationssoftware.
@MainActor
@Observable
final class LeistungenModell {
    let api: ApiClient

    var von: Date
    var bis: Date
    var gestricheneZeigen = false
    private(set) var zeilen: [LeistungZeile] = []
    private(set) var laedt = false
    var fehler: String?

    init(api: ApiClient) {
        self.api = api
        // Standard: dieser Monat bis heute
        let kal = Calendar(identifier: .gregorian)
        let heute = Date()
        von = kal.date(from: kal.dateComponents(in: Zeit.wien, from: heute).monatsanfang) ?? heute
        bis = heute
    }

    var sichtbar: [LeistungZeile] { gestricheneZeigen ? zeilen : zeilen.filter { !$0.gestrichen } }

    struct Tag: Identifiable {
        let tag: String
        let zeilen: [LeistungZeile]
        var id: String { tag }
    }

    /// Nach Tag der Freigabe, neueste zuerst
    var tage: [Tag] {
        let gruppen = Dictionary(grouping: sichtbar) { z in Zeit.lies(z.freigegebenAm).map(Zeit.isoTag) ?? "" }
        return gruppen.keys.sorted(by: >).map { Tag(tag: $0, zeilen: gruppen[$0] ?? []) }
    }

    /// Summe je Position (ohne gestrichene)
    struct Summe: Identifiable {
        let position: String
        let anzahl: Int
        var id: String { position }
    }

    var summen: [Summe] {
        let gueltig = zeilen.filter { !$0.gestrichen }
        return Dictionary(grouping: gueltig, by: \.position)
            .map { Summe(position: $0.key, anzahl: $0.value.reduce(0) { $0 + $1.anzahl }) }
            .sorted { $0.position < $1.position }
    }

    func laden() async {
        laedt = true
        defer { laedt = false }
        do {
            zeilen = try await api.leistungen(von: von, bis: max(von, bis))
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    /// Tabelle mit Tabulatoren (für Numbers/Excel)
    var tabellenText: String {
        var t = "Freigegeben\tPatient:in\tNummer\tÄrzt:in\tPosition\tAnzahl\tZahn\tStatus\n"
        for z in sichtbar {
            let datum = Zeit.lies(z.freigegebenAm).map(Zeit.isoTag) ?? z.freigegebenAm
            t += [datum, z.patient.name, z.patient.externeId, z.behandlerKuerzel, z.position, "\(z.anzahl)",
                  z.zahnFdi ?? "", LeistungenModell.statusText(z.status)].joined(separator: "\t") + "\n"
        }
        return t
    }

    static func statusText(_ s: String) -> String {
        switch s {
        case "vorgeschlagen": return "Vorgeschlagen"
        case "bestaetigt": return "Bestätigt"
        case "manuell": return "Manuell"
        case "gestrichen": return "Gestrichen"
        default: return s
        }
    }
}

private extension DateComponents {
    var monatsanfang: DateComponents {
        var d = DateComponents()
        d.timeZone = timeZone
        d.year = year
        d.month = month
        d.day = 1
        return d
    }
}

struct LeistungenAnsicht: View {
    @Bindable var modell: LeistungenModell
    @State private var kopiert = false

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .leistungen,
                       untertitel: "Leistungen aus freigegebenen Einträgen. Abgerechnet wird in der Ordinationssoftware.") {
                Button {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(modell.tabellenText, forType: .string)
                    kopiert = true
                } label: {
                    Label(kopiert ? "Kopiert" : "Als Tabelle kopieren", systemImage: kopiert ? "checkmark" : "doc.on.doc")
                }
                .buttonStyle(SekundaerKnopfStil())
                .disabled(modell.sichtbar.isEmpty)
                .help("Zum Einfügen in Numbers oder Excel")
            }
            HStack(spacing: 12) {
                DatePicker("Von", selection: $modell.von, displayedComponents: .date)
                    .frame(width: 180)
                DatePicker("Bis", selection: $modell.bis, in: modell.von..., displayedComponents: .date)
                    .frame(width: 180)
                Toggle("Gestrichene zeigen", isOn: $modell.gestricheneZeigen)
                Spacer()
                if modell.laedt { ProgressView().controlSize(.small) }
            }
            FehlerText(modell.fehler)
            if modell.zeilen.isEmpty {
                ContentUnavailableView("Keine Leistungen", systemImage: Bereich.leistungen.symbol,
                                       description: Text("In diesem Zeitraum wurde kein Eintrag mit Leistungen freigegeben. Höchstens drei Monate auf einmal."))
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                HStack(alignment: .top, spacing: 20) {
                    liste
                    summen.frame(width: 240)
                }
            }
        }
        .padding(28)
        .task(id: "\(Zeit.isoTag(modell.von))…\(Zeit.isoTag(modell.bis))") {
            kopiert = false
            await modell.laden()
        }
        .onChange(of: modell.gestricheneZeigen) { _, _ in kopiert = false }
    }

    private var liste: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 20) {
                ForEach(modell.tage) { t in
                    VStack(alignment: .leading, spacing: 0) {
                        Text(Zeit.tag(t.tag)).font(.headline).padding(.bottom, 8)
                        ForEach(t.zeilen) { z in zeile(z) }
                    }
                }
            }
        }
    }

    private func zeile(_ z: LeistungZeile) -> some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                Text(z.position).font(.body.monospaced()).frame(width: 110, alignment: .leading)
                Text("\(z.anzahl)×").monospacedDigit().frame(width: 36, alignment: .trailing)
                Text(z.zahnFdi.map { "Zahn \($0)" } ?? "").frame(width: 70, alignment: .leading)
                Text(z.patient.name).frame(maxWidth: .infinity, alignment: .leading)
                Text(z.behandlerKuerzel).foregroundStyle(Farbe.textGedaempft).frame(width: 50, alignment: .leading)
                StatusBadge(LeistungenModell.statusText(z.status),
                            art: z.gestrichen ? .neutral : (z.status == "vorgeschlagen" ? .info : .erledigt))
                    .frame(width: 120, alignment: .leading)
            }
            .strikethrough(z.gestrichen)
            .foregroundStyle(z.gestrichen ? Farbe.textGedaempft : Farbe.text)
            .lineLimit(1)
            .padding(.vertical, 9)
            Divider().overlay(Farbe.linieFein)
        }
    }

    private var summen: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Summe je Position").font(.headline)
            ForEach(modell.summen) { s in
                HStack {
                    Text(s.position).font(.body.monospaced())
                    Spacer()
                    Text("\(s.anzahl)").monospacedDigit()
                }
            }
            Text("Ohne gestrichene.").font(.caption).foregroundStyle(Farbe.textGedaempft).padding(.top, 4)
        }
        .padding(16)
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
    }
}
