import ChairsideKern
import SwiftUI

/// Hinweis unter einem Befund / einer Therapie, deren Zahn aus dem Gespräch davor angenommen wurde.
/// Blau (`info`), nicht gelb: Es ist keine Rückfrage und blockiert die Freigabe nicht (Alex, 12.12.).
/// „Passt“ nimmt die Markierung weg, „Ändern“ setzt einen anderen Zahn.
public struct ZahnAnnahmeHinweis: View {
    let annahme: ZahnAnnahme
    let eintrag: EintragModell
    /// iPad: größere Knöpfe (Handschuhe)
    let gross: Bool

    @State private var aendern = false
    @State private var neuerZahn = ""

    public init(annahme: ZahnAnnahme, eintrag: EintragModell, gross: Bool = false) {
        self.annahme = annahme
        self.eintrag = eintrag
        self.gross = gross
    }

    public var body: some View {
        HStack(spacing: 10) {
            Text("Zahn \(annahme.zahn) angenommen, aus dem Gespräch davor")
                .font(gross ? .body : .callout)
                .foregroundStyle(BadgeArt.info.vordergrund)
            Spacer(minLength: 8)
            if eintrag.darfBearbeiten {
                knopf("Passt") { await eintrag.zahnBestaetigen(annahme) }
                knopf("Ändern") {
                    neuerZahn = ""
                    aendern = true
                }
            }
        }
        .padding(.horizontal, 10)
        .padding(.vertical, gross ? 6 : 4)
        .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(BadgeArt.info.hintergrund))
        .alert("Welcher Zahn?", isPresented: $aendern) {
            TextField("Zahn nach FDI, z. B. 36", text: $neuerZahn)
            Button("Übernehmen") { Task { await eintrag.zahnAendern(annahme, neuerZahn: neuerZahn) } }
            Button("Abbrechen", role: .cancel) {}
        } message: {
            Text("Angenommen war \(annahme.zahn). Die Leistungen werden neu berechnet.")
        }
    }

    private func knopf(_ titel: String, aktion: @escaping @MainActor () async -> Void) -> some View {
        Button(titel) { Task { await aktion() } }
            .buttonStyle(.borderless)
            .font((gross ? Font.body : Font.callout).weight(.semibold))
            .foregroundStyle(BadgeArt.info.vordergrund)
            .frame(minWidth: gross ? 64 : nil, minHeight: gross ? 44 : nil)
            .disabled(eintrag.aktionLaeuft)
    }
}
