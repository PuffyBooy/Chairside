import ChairsideKern
import SwiftUI

/// Pegel der beiden Sender (DJI Mic 2: Kanal links = Ärzt:in, rechts = Patient:in).
/// Mit Wort, nicht nur Farbe: „zu laut“, „kein Signal“, „beide Kanäle gleich“.
public struct PegelAnzeige: View {
    let links: Double
    let rechts: Double
    let uebersteuert: Bool
    let mono: Bool
    var hoehe: CGFloat = 14

    public init(links: Double, rechts: Double, uebersteuert: Bool, mono: Bool, hoehe: CGFloat = 14) {
        self.links = links
        self.rechts = rechts
        self.uebersteuert = uebersteuert
        self.mono = mono
        self.hoehe = hoehe
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            balken("Sender 1 · Ärzt:in", links)
            balken("Sender 2 · Patient:in", rechts)
            if uebersteuert {
                Label("Zu laut: Sender weiter weg vom Mund anstecken.", systemImage: "exclamationmark.triangle")
                    .foregroundStyle(BadgeArt.offen.vordergrund)
            } else if mono {
                Label("Beide Kanäle gleich: Ist der zweite Sender eingeschaltet?", systemImage: "exclamationmark.triangle")
                    .foregroundStyle(BadgeArt.offen.vordergrund)
            }
        }
    }

    private func balken(_ titel: String, _ db: Double) -> some View {
        // −60 dBFS … 0 dBFS auf 0 … 1
        let wert = max(0, min(1, (db + 60) / 60))
        let still = db < -55
        return VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(titel)
                Spacer()
                Text(still ? "kein Signal" : "\(Int(db.rounded())) dB").monospacedDigit().foregroundStyle(.secondary)
            }
            .font(.callout)
            GeometryReader { g in
                ZStack(alignment: .leading) {
                    Capsule().fill(Color.secondary.opacity(0.15))
                    Capsule()
                        .fill(db > -3 ? BadgeArt.aufnahme.vordergrund : BadgeArt.erledigt.vordergrund)
                        .frame(width: g.size.width * wert)
                        .animation(.linear(duration: 0.25), value: wert)
                }
            }
            .frame(height: hoehe)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("\(titel): \(still ? "kein Signal" : "\(Int(db.rounded())) Dezibel")")
    }
}

public enum Dauer {
    /// 754 s → „12:34“
    public static func text(_ sekunden: Double) -> String {
        let s = Int(sekunden)
        return String(format: "%d:%02d", s / 60, s % 60)
    }
}
