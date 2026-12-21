import ChairsideKern
import ChairsideUI
import SwiftUI

/// „Übersicht“: der heutige Tag auf einen Blick. Zahlen aus Kalender, Freigaben und Aufgaben, darunter
/// die nächsten Termine. Jede Kachel führt in ihren Bereich.
struct UebersichtAnsicht: View {
    let kalender: KalenderModell
    let freigaben: FreigabenModell?
    let aufgaben: AufgabenModell?
    let ich: Ich
    let gehe: (Bereich) -> Void
    @Environment(AppZustand.self) private var zustand
    @Environment(\.praxis) private var praxis

    var body: some View {
        VStack(alignment: .leading, spacing: 24) {
            Seitenkopf(bereich: .uebersicht, untertitel: "\(Zeit.langesDatum(Date())). Guten Tag, \(ich.anzeigename).") {
                if kalender.laedt { ProgressView().controlSize(.small) }
            }
            FehlerText(kalender.fehler)
            ScrollView {
                VStack(alignment: .leading, spacing: 28) {
                    kacheln
                    naechste
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
        .padding(28)
        .task {
            // Immer heute zeigen, auch wenn im Kalender gerade ein anderer Tag offen war
            kalender.blaettern(0)
            while !Task.isCancelled {
                await kalender.laden()
                await zustand.warteAufAenderung(sonst: .seconds(30))
            }
        }
    }

    private var alleTermine: [TagesplanEintrag] {
        kalender.plan.values.flatMap { $0 }
            .sorted { (Zeit.lies($0.beginn) ?? .distantPast) < (Zeit.lies($1.beginn) ?? .distantPast) }
    }

    private var kacheln: some View {
        let termine = alleTermine
        let erledigt = termine.filter { t in t.behandlung.map { Behandlungsstatus(roh: $0.status) != .angelegt } ?? false }.count
        let z = freigaben?.zaehler
        return LazyVGrid(columns: [GridItem(.adaptive(minimum: 200), spacing: 16)], spacing: 16) {
            Kachel(titel: "Termine heute", wert: "\(termine.count)",
                   zusatz: termine.isEmpty ? "Keine im Kalender" : "\(erledigt) davon aufgenommen",
                   symbol: Bereich.kalender.symbol) { gehe(.kalender) }
            if let z {
                Kachel(titel: "Offene Einträge", wert: "\(z.offen)",
                       zusatz: z.rueckfrage > 0 ? "\(z.rueckfrage) mit Rückfrage" : "Keine Rückfragen offen",
                       symbol: Bereich.freigaben.symbol, hervorheben: z.rueckfrage > 0) { gehe(.freigaben) }
                Kachel(titel: "Heute freigegeben", wert: "\(z.heute)", zusatz: "Einträge",
                       symbol: "checkmark.circle") { gehe(.freigaben) }
            }
            if let aufgaben {
                Kachel(titel: "Offene Aufgaben", wert: "\(aufgaben.offen.count)",
                       zusatz: "\(aufgaben.offen.filter { $0.art == "termin" }.count) davon Termine",
                       symbol: Bereich.aufgaben.symbol) { gehe(.aufgaben) }
            }
        }
    }

    @ViewBuilder private var naechste: some View {
        let grenze = Date().addingTimeInterval(-30 * 60)
        let kommend = alleTermine.filter { (Zeit.lies($0.ende) ?? .distantFuture) >= grenze }
        VStack(alignment: .leading, spacing: 0) {
            Text("Als Nächstes").font(.headline).padding(.bottom, 10)
            if kommend.isEmpty {
                Text(alleTermine.isEmpty ? "Heute stehen keine Termine im Kalender." : "Für heute ist alles vorbei.")
                    .foregroundStyle(Farbe.textGedaempft)
            }
            ForEach(kommend.prefix(8)) { t in
                HStack(spacing: 14) {
                    Text(Zeit.lies(t.beginn).map(Zeit.uhrzeit) ?? "")
                        .monospacedDigit()
                        .frame(width: 48, alignment: .leading)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(t.patient?.name ?? "Ohne Patient:in").fontWeight(.medium)
                        Text([t.titel, praxis.raumname(kalender.stamm.raum(t.raumId ?? "")), t.behandlerKuerzel]
                            .compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "))
                            .font(.callout).foregroundStyle(Farbe.textGedaempft)
                    }
                    Spacer()
                    if let b = t.behandlung {
                        StatusBadge(status: Behandlungsstatus(roh: b.status))
                    } else if t.patient?.einwilligung == nil {
                        StatusBadge("Keine Einwilligung", art: .offen)
                    }
                }
                .padding(.vertical, 10)
                Divider().overlay(Farbe.linieFein)
            }
        }
        .padding(20)
        .frame(maxWidth: 720, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
    }
}

/// Große Zahl mit Titel; ein Klick öffnet den Bereich.
private struct Kachel: View {
    let titel: String
    let wert: String
    let zusatz: String
    let symbol: String
    var hervorheben = false
    let aktion: () -> Void
    @Environment(\.praxis) private var praxis

    var body: some View {
        Button(action: aktion) {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Image(systemName: symbol).foregroundStyle(praxis.farben.basis)
                    Text(titel).foregroundStyle(Farbe.textGedaempft)
                    Spacer()
                    Image(systemName: "chevron.right").font(.caption).foregroundStyle(Farbe.textBlass)
                }
                Text(wert).font(.system(size: 30, weight: .semibold)).monospacedDigit()
                Text(zusatz)
                    .font(.callout)
                    .foregroundStyle(hervorheben ? praxis.farben.basis : Farbe.textGedaempft)
            }
            .padding(16)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}
