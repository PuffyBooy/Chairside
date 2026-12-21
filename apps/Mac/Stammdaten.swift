import ChairsideKern
import Foundation
import Observation
import SwiftUI

/// Räume, Personen und ob der Server im Testmodus läuft. Geteilt von Kalender, Patient:innen und Verwaltung.
@MainActor
@Observable
final class Stammdaten {
    let api: ApiClient

    private(set) var raeume: [Raum] = []
    private(set) var benutzer: [Benutzer] = []
    /// Server läuft als `chairside server testmodus`
    private(set) var testmodus = false
    private(set) var geladen = false

    init(api: ApiClient) {
        self.api = api
    }

    /// Wer als Behandler:in für Termine in Frage kommt (aktive Ärzt:innen).
    var behandler: [Benutzer] { benutzer.filter { $0.istArzt && $0.aktiv } }

    func raum(_ id: String) -> Raum? { raeume.first { $0.id == id } }
    func person(_ id: String) -> Benutzer? { benutzer.first { $0.id == id } }

    func laden() async throws {
        raeume = try await api.raeume()
        benutzer = try await api.benutzer()
        testmodus = (try? await api.systemKurz())?.testmodus ?? false
        geladen = true
    }
}

private struct TestmodusSchluessel: EnvironmentKey {
    static let defaultValue = false
}

extension EnvironmentValues {
    /// Server läuft im Testmodus: Knöpfe wie „Beispielgespräch“ und „Ins Golden Set“ zeigen
    var testmodus: Bool {
        get { self[TestmodusSchluessel.self] }
        set { self[TestmodusSchluessel.self] = newValue }
    }
}
