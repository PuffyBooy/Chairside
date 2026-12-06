import Foundation

/// Eine Farbe als sRGB-Werte 0…1. Bewusst ohne SwiftUI, damit Ableitung und Prüfung testbar sind.
public struct RGB: Equatable, Hashable, Codable, Sendable {
    public var r: Double
    public var g: Double
    public var b: Double

    public init(r: Double, g: Double, b: Double) {
        self.r = r
        self.g = g
        self.b = b
    }

    /// Liest `#4E7D5B` oder `4E7D5B`.
    public init?(hex: String) {
        var s = hex.trimmingCharacters(in: .whitespaces)
        if s.hasPrefix("#") { s.removeFirst() }
        guard s.count == 6, let wert = UInt32(s, radix: 16) else { return nil }
        r = Double((wert >> 16) & 0xFF) / 255
        g = Double((wert >> 8) & 0xFF) / 255
        b = Double(wert & 0xFF) / 255
    }

    public var hex: String {
        func k(_ x: Double) -> Int { Int((min(max(x, 0), 1) * 255).rounded()) }
        return String(format: "#%02X%02X%02X", k(r), k(g), k(b))
    }

    /// Mischt mit einer anderen Farbe. `anteil` = Anteil der anderen Farbe (0…1).
    public func gemischt(mit andere: RGB, anteil: Double) -> RGB {
        RGB(r: r + (andere.r - r) * anteil, g: g + (andere.g - g) * anteil, b: b + (andere.b - b) * anteil)
    }

    public static let weiss = RGB(r: 1, g: 1, b: 1)
    public static let schwarz = RGB(r: 0, g: 0, b: 0)

    /// Relative Leuchtdichte nach WCAG 2.
    public var leuchtdichte: Double {
        func lin(_ c: Double) -> Double { c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4) }
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    }

    /// Kontrastverhältnis nach WCAG 2 (1…21).
    public func kontrast(zu andere: RGB) -> Double {
        let a = leuchtdichte, b = andere.leuchtdichte
        return (max(a, b) + 0.05) / (min(a, b) + 0.05)
    }

    /// Farbton in Grad (0…360) und Sättigung (0…1) im HSL-Modell.
    public var tonUndSaettigung: (ton: Double, saettigung: Double) {
        let maxi = max(r, g, b), mini = min(r, g, b), d = maxi - mini
        guard d > 0.0001 else { return (0, 0) }
        let l = (maxi + mini) / 2
        let s = d / (1 - abs(2 * l - 1))
        var h: Double
        if maxi == r {
            h = ((g - b) / d).truncatingRemainder(dividingBy: 6)
        } else if maxi == g {
            h = (b - r) / d + 2
        } else {
            h = (r - g) / d + 4
        }
        h *= 60
        if h < 0 { h += 360 }
        return (h, s)
    }
}

/// Die Akzentfarbe einer Praxis und die daraus abgeleiteten Stufen (DESIGN.md, „Theming pro Ordination“).
public struct Akzent: Equatable, Sendable {
    public let basis: RGB
    /// Rahmen, Hover
    public let dunkel: RGB
    /// Auswahl-Hintergrund
    public let toenung: RGB
    /// Avatare
    public let weich: RGB

    public init(_ basis: RGB) {
        self.basis = basis
        dunkel = basis.gemischt(mit: .schwarz, anteil: 0.15)
        toenung = basis.gemischt(mit: .weiss, anteil: 0.91)
        weich = basis.gemischt(mit: .weiss, anteil: 0.80)
    }

    public static let salbei = Akzent(RGB(hex: "#4E7D5B")!)

    public enum Problem: Equatable, Sendable {
        case kontrastZuGering(Double)
        case rotOderOrange
    }

    /// Prüft eine gewünschte Akzentfarbe. Leer = in Ordnung.
    /// Regeln: weiße Schrift mindestens 4,5 : 1; keine Rot- und Orangetöne (verwechselbar mit „Aufnahme“).
    public static func pruefe(_ farbe: RGB) -> [Problem] {
        var probleme: [Problem] = []
        let k = farbe.kontrast(zu: .weiss)
        if k < 4.5 { probleme.append(.kontrastZuGering(k)) }
        let (ton, saettigung) = farbe.tonUndSaettigung
        if saettigung > 0.3 && (ton < 45 || ton >= 335) { probleme.append(.rotOderOrange) }
        return probleme
    }
}

/// Aussehen einer Ordination. Kommt später vom Zentralserver (alle Geräte laden es beim Start);
/// bis es dafür einen Endpunkt gibt, wird es lokal in den Einstellungen gepflegt.
public struct PraxisDarstellung: Codable, Equatable, Sendable {
    public var name: String
    public var ort: String
    public var akzentHex: String
    /// Eigene Raumnamen nach Raum-ID. Ohne Eintrag gilt der Name vom Server.
    public var raumnamen: [String: String]

    public init(name: String, ort: String, akzentHex: String, raumnamen: [String: String] = [:]) {
        self.name = name
        self.ort = ort
        self.akzentHex = akzentHex
        self.raumnamen = raumnamen
    }

    public static let standard = PraxisDarstellung(name: "Ordination", ort: "", akzentHex: "#4E7D5B")

    public var akzent: Akzent {
        guard let rgb = RGB(hex: akzentHex), Akzent.pruefe(rgb).isEmpty else { return .salbei }
        return Akzent(rgb)
    }

    /// Initialen für die Logo-Kachel, wenn es kein Logo gibt: „Ordination Dr. Beispiel“ → „B“,
    /// „Zahnzentrum Musterstraße“ → „ZM“.
    public var initialen: String {
        Initialen.ausPraxisname(name)
    }
}

public enum Initialen {
    private static let fuellwoerter: Set<String> = ["ordination", "praxis", "dr.", "dr", "med.", "dent.", "univ.", "prof.", "und", "&"]

    public static func ausPraxisname(_ name: String) -> String {
        let woerter = name.split(separator: " ").map(String.init)
        let wichtig = woerter.filter { !fuellwoerter.contains($0.lowercased()) }
        let quelle = wichtig.isEmpty ? woerter : wichtig
        if quelle.count == 1, let wort = quelle.first {
            // „Zahnzentrum“ allein → „Z“; zusammengesetzte Namen mit Großbuchstaben → „ZM“
            let gross = wort.filter(\.isUppercase)
            return gross.isEmpty ? wort.prefix(1).uppercased() : String(gross.prefix(2))
        }
        return quelle.prefix(2).map { String($0.prefix(1)).uppercased() }.joined()
    }

    /// „Dr. Eva Beispiel“ → „EB“
    public static func ausPersonenname(_ name: String) -> String {
        let woerter = name.split(separator: " ").map(String.init)
            .filter { !$0.hasSuffix(".") }
        return woerter.prefix(2).compactMap { $0.first.map { String($0).uppercased() } }
            .joined()
            .ifEmpty("?")
    }
}

public extension String {
    /// Ersatztext, wenn leer.
    func ifEmpty(_ ersatz: String) -> String { isEmpty ? ersatz : self }
}
