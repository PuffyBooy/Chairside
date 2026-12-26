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
    /// Fachversion des Servers (Zahnmedizin oder Urologie)
    private(set) var fach = Fach.zahnmedizin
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
        let system = try? await api.systemKurz()
        testmodus = system?.testmodus ?? false
        if let system { fach = system.fachversion }
        geladen = true
    }
}

private struct TestmodusSchluessel: EnvironmentKey {
    static let defaultValue = false
}

private struct FachSchluessel: EnvironmentKey {
    static let defaultValue = Fach.zahnmedizin
}

extension EnvironmentValues {
    /// Fachversion des Servers, z. B. für Rollennamen
    var fach: Fach {
        get { self[FachSchluessel.self] }
        set { self[FachSchluessel.self] = newValue }
    }

    /// Server läuft im Testmodus: Knöpfe wie „Beispielgespräch“ und „Ins Golden Set“ zeigen
    var testmodus: Bool {
        get { self[TestmodusSchluessel.self] }
        set { self[TestmodusSchluessel.self] = newValue }
    }
}
