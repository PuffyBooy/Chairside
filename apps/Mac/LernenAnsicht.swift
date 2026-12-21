import ChairsideKern
import ChairsideUI
import Foundation
import Observation
import SwiftUI

/// „Lernen“: Wörter, die die Spracherkennung kennen soll (Fachbegriffe, Namen, Dialekt).
/// Chairside schlägt Wörter vor, die Ärzt:innen in mindestens drei Einträgen von Hand ausgebessert haben.
/// Ein Wort wirkt erst, wenn eine Ärztin oder ein Arzt es übernimmt (Lernen nur mit Zustimmung).
@MainActor
@Observable
final class LernenModell {
    let api: ApiClient

    private(set) var bausteine: [Lernbaustein] = []
    private(set) var laedt = false
    private(set) var arbeitet: Set<String> = []
    var neuesWort = ""
    var fehler: String?
    var meldung: String?

    init(api: ApiClient) {
        self.api = api
    }

    var vorschlaege: [Lernbaustein] { bausteine.filter { $0.status == "vorgeschlagen" } }
    var aktiv: [Lernbaustein] {
        bausteine.filter { $0.status == "aktiv" }.sorted { $0.wort.localizedCaseInsensitiveCompare($1.wort) == .orderedAscending }
    }
    var abgelehnt: [Lernbaustein] { bausteine.filter { $0.status == "abgelehnt" } }

    func laden() async {
        laedt = true
        defer { laedt = false }
        do {
            bausteine = try await api.lernbausteine()
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    func anlegen() async {
        let wort = neuesWort.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !wort.isEmpty else { return }
        await tun("neu") {
            _ = try await self.api.lernbausteinAnlegen(wort: wort)
            self.neuesWort = ""
            self.meldung = "„\(wort)“ wirkt ab der nächsten Aufnahme."
        }
    }

    func entscheiden(_ b: Lernbaustein, _ aktion: String) async {
        await tun(b.id) {
            _ = try await self.api.lernbausteinEntscheiden(b.id, aktion: aktion)
            switch aktion {
            case "uebernehmen": self.meldung = "„\(b.wort)“ übernommen. Wirkt ab der nächsten Aufnahme."
            case "entfernen": self.meldung = "„\(b.wort)“ entfernt."
            default: self.meldung = nil
            }
        }
    }

    private func tun(_ id: String, _ arbeit: () async throws -> Void) async {
        arbeitet.insert(id)
        defer { arbeitet.remove(id) }
        do {
            try await arbeit()
            fehler = nil
        } catch {
            fehler = error.localizedDescription
            meldung = nil
        }
        await laden()
    }
}

struct LernenAnsicht: View {
    @Bindable var modell: LernenModell
    @Environment(\.praxis) private var praxis

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Seitenkopf(bereich: .lernen,
                       untertitel: "Wörter für die Spracherkennung. Neue wirken erst, wenn eine Ärztin oder ein Arzt zustimmt.") {
                if modell.laedt { ProgressView().controlSize(.small) }
            }
            FehlerText(modell.fehler)
            if let m = modell.meldung {
                Label(m, systemImage: "checkmark.circle").foregroundStyle(praxis.farben.basis)
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 28) {
                    vorschlaege
                    eintragen
                    aktiv
                }
                .frame(maxWidth: 760, alignment: .leading)
            }
        }
        .padding(28)
        .task { await modell.laden() }
    }

    private var vorschlaege: some View {
        abschnitt("Vorschläge", erklaerung: "Diese Wörter wurden in mindestens drei Einträgen von Hand ausgebessert.") {
            if modell.vorschlaege.isEmpty {
                Text("Gerade keine. Vorschläge entstehen, wenn dasselbe Wort öfter von Hand eingefügt wird.")
                    .foregroundStyle(Farbe.textGedaempft)
            }
            ForEach(modell.vorschlaege) { b in
                zeile(b) {
                    Button("Ablehnen") { Task { await modell.entscheiden(b, "ablehnen") } }
                        .buttonStyle(SekundaerKnopfStil())
                    Button("Übernehmen") { Task { await modell.entscheiden(b, "uebernehmen") } }
                        .buttonStyle(PrimaerKnopfStil())
                }
            }
        }
    }

    private var eintragen: some View {
        abschnitt("Wort eintragen", erklaerung: "Zum Beispiel ein Materialname oder ein Begriff, den die Erkennung immer falsch schreibt. Wirkt sofort.") {
            HStack(spacing: 10) {
                TextField("Wort", text: $modell.neuesWort)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 280)
                    .onSubmit { Task { await modell.anlegen() } }
                Button("Eintragen") { Task { await modell.anlegen() } }
                    .buttonStyle(PrimaerKnopfStil())
                    .disabled(modell.neuesWort.trimmingCharacters(in: .whitespaces).count < 2 || modell.arbeitet.contains("neu"))
            }
        }
    }

    private var aktiv: some View {
        abschnitt("Aktive Wörter (\(modell.aktiv.count))",
                  erklaerung: "Gelten für alle Aufnahmen dieser Praxis. Jeder Eintrag merkt sich, welcher Stand galt.") {
            if modell.aktiv.isEmpty {
                Text("Noch keine.").foregroundStyle(Farbe.textGedaempft)
            }
            ForEach(modell.aktiv) { b in
                zeile(b) {
                    Button("Entfernen") { Task { await modell.entscheiden(b, "entfernen") } }
                        .buttonStyle(SekundaerKnopfStil())
                }
            }
        }
    }

    private func zeile<Knoepfe: View>(_ b: Lernbaustein, @ViewBuilder knoepfe: () -> Knoepfe) -> some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(b.wort).fontWeight(.medium)
                    Text(herkunft(b)).font(.callout).foregroundStyle(Farbe.textGedaempft)
                }
                Spacer()
                if modell.arbeitet.contains(b.id) { ProgressView().controlSize(.small) }
                knoepfe().disabled(modell.arbeitet.contains(b.id))
            }
            .padding(.vertical, 10)
            Divider().overlay(Farbe.linieFein)
        }
    }

    private func herkunft(_ b: Lernbaustein) -> String {
        var t = b.korrekturen.map { "Aus \($0) Korrekturen" } ?? "Von Hand eingetragen"
        if b.status == "aktiv", let d = Zeit.lies(b.entschiedenAm) { t += " · aktiv seit \(Zeit.datum(d))" }
        return t
    }

    private func abschnitt<Inhalt: View>(_ titel: String, erklaerung: String, @ViewBuilder inhalt: () -> Inhalt) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(titel).font(.headline)
            Text(erklaerung).font(.callout).foregroundStyle(Farbe.textGedaempft)
            VStack(alignment: .leading, spacing: 0) { inhalt() }
                .padding(.top, 4)
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
    }
}
