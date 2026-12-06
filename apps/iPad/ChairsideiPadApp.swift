import ChairsideKern
import ChairsideUI
import SwiftUI

/// iPad-App für den Behandlungsraum. Stil „Apple-Standard“ (DESIGN.md), Praxisfarbe als `.tint`.
@main
struct ChairsideiPadApp: App {
    @State private var zustand = AppZustand()

    var body: some Scene {
        WindowGroup {
            Group {
                switch zustand.phase {
                case .koppeln:
                    ScrollView { KopplungsAnsicht().frame(maxWidth: .infinity) }
                        .background(Color(.systemGroupedBackground))
                case .anmelden:
                    IPadAnmeldung(zustand: zustand)
                case .angemeldet:
                    HeuteAnsicht()
                }
            }
            .environment(zustand)
            .environment(\.praxis, zustand.praxis)
            .tint(zustand.praxis.farben.basis)
        }
    }
}
