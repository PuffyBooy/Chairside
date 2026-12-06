import ChairsideKern
import ChairsideUI
import SwiftUI

/// Mac-App für Zentrale und Raum-Mac. Stil „Klar“ (DESIGN.md).
@main
struct ChairsideMacApp: App {
    @State private var zustand = AppZustand()

    var body: some Scene {
        WindowGroup("Chairside") {
            Wurzel()
                .environment(zustand)
                .environment(\.praxis, zustand.praxis)
                .tint(zustand.praxis.farben.basis)
                .frame(minWidth: 1100, minHeight: 700)
        }
        .windowStyle(.hiddenTitleBar)
        .defaultSize(width: 1400, height: 880)
        .commands {
            CommandGroup(replacing: .newItem) {}
        }
    }
}

private struct Wurzel: View {
    @Environment(AppZustand.self) private var zustand

    var body: some View {
        ZStack {
            Farbe.hintergrund.ignoresSafeArea()
            switch zustand.phase {
            case .koppeln:
                KopplungsAnsicht()
                    .background(RoundedRectangle(cornerRadius: Radius.inhalt).fill(Farbe.flaeche))
                    .overlay(RoundedRectangle(cornerRadius: Radius.inhalt).strokeBorder(Farbe.linie))
            case .anmelden:
                MacAnmeldung(zustand: zustand)
            case .angemeldet:
                MacRahmen()
            }
        }
        .foregroundStyle(Farbe.text)
        .sheet(isPresented: Binding(get: { zustand.touchIDAngebot && zustand.phase == .angemeldet },
                                    set: { if !$0 { zustand.touchIDAngebotSchliessen() } })) {
            TouchIDAngebot()
                .environment(zustand)
                .environment(\.praxis, zustand.praxis)
        }
    }
}
