import ChairsideKern
import SwiftUI

// Farben und Maße aus DESIGN.md. Was hier fest steht, ist in keiner Praxis änderbar;
// nur die Akzentfarbe kommt aus der `PraxisDarstellung`.

public extension Color {
    init(_ rgb: RGB) {
        self.init(.sRGB, red: rgb.r, green: rgb.g, blue: rgb.b, opacity: 1)
    }

    /// Nur für feste Werte aus DESIGN.md.
    init(hex: String) {
        self.init(RGB(hex: hex) ?? .schwarz)
    }
}

/// Feste Farben (DESIGN.md, „Farben“).
public enum Farbe {
    #if os(iOS)
    // iPad: Systemfarben, damit der Dunkelmodus stimmt (DESIGN.md, „Neutral“)
    public static let hintergrund = Color(uiColor: .systemGroupedBackground)
    public static let flaeche = Color(uiColor: .secondarySystemGroupedBackground)
    public static let linie = Color(uiColor: .separator)
    public static let linieFein = Color(uiColor: .separator)
    public static let linieStark = Color(uiColor: .opaqueSeparator)
    public static let text = Color(uiColor: .label)
    public static let textGedaempft = Color(uiColor: .secondaryLabel)
    public static let textBlass = Color(uiColor: .tertiaryLabel)
    public static let tabellenkopf = Color(uiColor: .secondarySystemBackground)
    public static let taste = Color(uiColor: .systemGray5)
    public static let tasteGedrueckt = Color(uiColor: .systemGray3)
    #else
    // Mac „Klar“
    public static let hintergrund = Color(hex: "#F3F4F2")
    public static let flaeche = Color.white
    public static let linie = Color(hex: "#E5E7E3")
    public static let linieFein = Color(hex: "#EEF0EC")
    /// Rand einer Karte unter der Maus
    public static let linieStark = Color(hex: "#CDD1CB")
    public static let text = Color(hex: "#1C2320")
    public static let textGedaempft = Color(hex: "#66706A")
    public static let textBlass = Color(hex: "#8C948F")
    public static let tabellenkopf = Color(hex: "#F7F8F6")
    public static let taste = Color(hex: "#E3E3E8")
    public static let tasteGedrueckt = Color(hex: "#C7C7CC")
    #endif

    // Volles Rot nur für „Beenden“ und die Jetzt-Linie
    public static let aufnahmeRot = Color(hex: "#B42D25")
}

/// Statusfarben: fest, überall gleich (DESIGN.md, „Status“).
public extension BadgeArt {
    var hintergrund: Color {
        switch self {
        case .erledigt: return Color(hex: "#E7F3EA")
        case .offen: return Color(hex: "#FFF2D6")
        case .aufnahme: return Color(hex: "#FCE9E7")
        case .neutral: return Color(hex: "#F0F1EF")
        case .info: return Color(hex: "#EAF0FA")
        }
    }

    var vordergrund: Color {
        switch self {
        case .erledigt: return Color(hex: "#276236")
        case .offen: return Color(hex: "#7A4D00")
        case .aufnahme: return Color(hex: "#B42D25")
        case .neutral: return Color(hex: "#4D5650")
        case .info: return Color(hex: "#2D4F8C")
        }
    }
}

public extension BadgeArt {
    /// Statusfarbe für Text direkt auf dem Hintergrund (ohne Pille). Am iPad im Dunkelmodus heller.
    var schrift: Color {
        #if os(iOS)
        let hell = UIColor(vordergrund)
        let dunkel: UIColor
        switch self {
        case .erledigt: dunkel = UIColor(Color(hex: "#8FD3A0"))
        case .offen: dunkel = UIColor(Color(hex: "#F2C46D"))
        case .aufnahme: dunkel = UIColor(Color(hex: "#FF9A92"))
        case .neutral: dunkel = .secondaryLabel
        case .info: dunkel = UIColor(Color(hex: "#A9C4F5"))
        }
        return Color(uiColor: UIColor { $0.userInterfaceStyle == .dark ? dunkel : hell })
        #else
        return vordergrund
        #endif
    }
}

public enum Radius {
    public static let badge: CGFloat = 12
    public static let steuerelement: CGFloat = 8
    public static let karte: CGFloat = 12
    public static let inhalt: CGFloat = 14
    public static let ipadKnopf: CGFloat = 16
}

// MARK: - Praxis im Environment

private struct PraxisSchluessel: EnvironmentKey {
    static let defaultValue = PraxisDarstellung.standard
}

public extension EnvironmentValues {
    var praxis: PraxisDarstellung {
        get { self[PraxisSchluessel.self] }
        set { self[PraxisSchluessel.self] = newValue }
    }
}

/// Akzentfarben der aktuellen Praxis als SwiftUI-Farben.
public struct AkzentFarben {
    public let basis: Color
    public let dunkel: Color
    public let toenung: Color
    public let weich: Color

    public init(_ a: Akzent) {
        basis = Color(a.basis)
        dunkel = Color(a.dunkel)
        toenung = Color(a.toenung)
        weich = Color(a.weich)
    }
}

public extension PraxisDarstellung {
    var farben: AkzentFarben { AkzentFarben(akzent) }

    func raumname(_ raum: Raum?) -> String {
        guard let raum else { return "Raum ?" }
        return raumnamen[raum.id] ?? raum.name
    }
}
