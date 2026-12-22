import ChairsideKern
import ChairsideUI
import Foundation
import Observation
import SwiftUI

/// Aufgaben für die Assistenz (Zentrale). Sie entstehen bei der Freigabe aus dem Eintrag:
/// „Kostenvoranschlag machen“, „Abdruck ins Labor“, „in drei Wochen Kontrolle“ (mit Terminvorschlag).
/// Die Liste zeigt keine Zitate und kein Transkript.
@MainActor
@Observable
final class AufgabenModell {
    let api: ApiClient

    private(set) var offen: [Aufgabe] = []
    private(set) var erledigt: [Aufgabe] = []
    private(set) var laedt = false
    private(set) var arbeitet: Set<String> = []
    var zeigeErledigte = false
    var fehler: String?

    init(api: ApiClient) {
        self.api = api
    }

    var liste: [Aufgabe] { zeigeErledigte ? erledigt : offen }

    struct Gruppe: Identifiable {
        let art: String
        let aufgaben: [Aufgabe]
        var id: String { art }
    }

    /// Aufgaben nach Art, in fester Reihenfolge (Termine zuerst).
    var gruppen: [Gruppe] {
        let reihenfolge = ["termin", "kostenvoranschlag", "labor", "rezept", "ueberweisung", "rueckruf", "sonstiges"]
        let nachArt = Dictionary(grouping: liste, by: \.art)
        return reihenfolge.compactMap { art in nachArt[art].map { Gruppe(art: art, aufgaben: $0) } }
    }

    func laden() async {
        laedt = true
        defer { laedt = false }
        do {
            let neu = try await api.aufgaben()
            let fertig = zeigeErledigte ? try await api.aufgaben(erledigt: true) : erledigt
            withAnimation(Bewegung.mittel) {
                offen = neu
                erledigt = fertig
            }
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    func umschalten(_ a: Aufgabe) async {
        arbeitet.insert(a.id)
        defer { arbeitet.remove(a.id) }
        do {
            _ = try await api.aufgabeSetzen(a.id, erledigt: !a.erledigt)
            await laden()
        } catch {
            fehler = error.localizedDescription
        }
    }
}
