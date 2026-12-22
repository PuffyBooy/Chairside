import ChairsideKern
import SwiftUI

/// Status-Badge: Pille mit Hintergrund, Wort und feinem Rand in der Statusfarbe.
/// „Nie-nur-Farbe“: immer mit Wort; Aufnahme zusätzlich mit Punkt.
public struct StatusBadge: View {
    let text: String
    let art: BadgeArt
    var gross = false

    public init(_ text: String, art: BadgeArt, gross: Bool = false) {
        self.text = text
        self.art = art
        self.gross = gross
    }

    public init(status: Behandlungsstatus, offeneRueckfragen: Int = 0, gross: Bool = false) {
        let b = status.badge(offeneRueckfragen: offeneRueckfragen)
        self.init(b.text, art: b.art, gross: gross)
    }

    public var body: some View {
        HStack(spacing: 5) {
            if art == .aufnahme {
                Circle().fill(art.vordergrund).frame(width: 6, height: 6)
            }
            Text(text)
                .font(gross ? .callout.weight(.medium) : .caption.weight(.medium))
                .monospacedDigit()
        }
        .foregroundStyle(art.vordergrund)
        .padding(.horizontal, gross ? 12 : 9)
        .padding(.vertical, gross ? 5 : 3)
        .background(Capsule().fill(art.hintergrund))
        .overlay(Capsule().strokeBorder(art.vordergrund.opacity(0.18), lineWidth: 1))
        .fixedSize()
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Status: \(text)")
    }
}

/// Runder Avatar mit Initialen.
public struct Avatar: View {
    let name: String
    let groesse: CGFloat
    var stil: Stil = .akzent

    public enum Stil { case akzent, grau }

    @Environment(\.praxis) private var praxis

    public init(_ name: String, groesse: CGFloat = 32, stil: Stil = .akzent) {
        self.name = name
        self.groesse = groesse
        self.stil = stil
    }

    public var body: some View {
        Text(Initialen.ausPersonenname(name))
            .font(.system(size: groesse * 0.38, weight: .semibold))
            .foregroundStyle(stil == .akzent ? praxis.farben.dunkel : .white)
            .frame(width: groesse, height: groesse)
            .background(Circle().fill(stil == .akzent ? praxis.farben.weich : Color(hex: "#A1A6AF")))
            .accessibilityHidden(true)
    }
}

/// Logo der Praxis. Ohne Logo: Kachel in Akzentfarbe mit Initialen.
public struct PraxisLogo: View {
    let groesse: CGFloat
    @Environment(\.praxis) private var praxis

    public init(groesse: CGFloat = 36) { self.groesse = groesse }

    public var body: some View {
        Text(praxis.initialen)
            .font(.system(size: groesse * (praxis.initialen.count > 1 ? 0.36 : 0.44), weight: .bold))
            .foregroundStyle(.white)
            .frame(width: groesse, height: groesse)
            .background(RoundedRectangle(cornerRadius: groesse * 0.22, style: .continuous).fill(praxis.farben.basis))
            .accessibilityLabel("Logo \(praxis.name)")
    }
}

/// Punkte für die PIN-Eingabe (wie am Sperrbildschirm).
public struct PINPunkte: View {
    let anzahl: Int
    let laenge: Int
    /// Zählt falsche Eingaben: Jede Erhöhung schüttelt die Punkte kurz.
    let fehlversuche: Int
    @Environment(\.accessibilityReduceMotion) private var wenigBewegung

    public init(anzahl: Int, laenge: Int, fehlversuche: Int = 0) {
        self.anzahl = anzahl
        self.laenge = laenge
        self.fehlversuche = fehlversuche
    }

    public var body: some View {
        HStack(spacing: 18) {
            ForEach(0 ..< laenge, id: \.self) { i in
                Circle()
                    .strokeBorder(Farbe.text, lineWidth: 1.2)
                    .background(Circle().fill(i < anzahl ? Farbe.text : .clear))
                    .frame(width: 14, height: 14)
            }
        }
        .modifier(Schuetteln(animatableData: CGFloat(fehlversuche)))
        .animation(wenigBewegung ? nil : .linear(duration: 0.4), value: fehlversuche)
        .accessibilityElement()
        .accessibilityLabel("\(anzahl) von \(laenge) Ziffern eingegeben")
    }
}

/// Runde Zifferntasten wie am iPad-Sperrbildschirm. Mindestens 64 pt (Handschuhe).
public struct Zifferntasten: View {
    let groesse: CGFloat
    let eingabe: @MainActor (String) -> Void
    let loeschen: @MainActor () -> Void

    @Environment(\.praxis) private var praxis

    public init(groesse: CGFloat = 78, eingabe: @escaping @MainActor (String) -> Void, loeschen: @escaping @MainActor () -> Void) {
        self.groesse = max(groesse, 64)
        self.eingabe = eingabe
        self.loeschen = loeschen
    }

    public var body: some View {
        Grid(horizontalSpacing: groesse * 0.32, verticalSpacing: groesse * 0.22) {
            ForEach([["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"]], id: \.self) { reihe in
                GridRow {
                    ForEach(reihe, id: \.self) { taste($0) }
                }
            }
            GridRow {
                Color.clear.frame(width: groesse, height: groesse)
                taste("0")
                Button("Löschen") { loeschen() }
                    .buttonStyle(.plain)
                    .font(.body)
                    .foregroundStyle(praxis.farben.basis)
                    .frame(width: groesse, height: groesse)
                    .contentShape(Rectangle())
            }
        }
    }

    private func taste(_ ziffer: String) -> some View {
        Button { eingabe(ziffer) } label: {
            Text(ziffer)
                .font(.system(size: groesse * 0.4, weight: .regular))
                .monospacedDigit()
                .foregroundStyle(Farbe.text)
                .frame(width: groesse, height: groesse)
        }
        .buttonStyle(ZifferStil())
        .accessibilityLabel(ziffer)
    }
}

/// Primärknopf am Mac: Akzent, weiße Schrift, 36 pt hoch. Rot nur für „Beenden“ der Aufnahme.
public struct PrimaerKnopfStil: ButtonStyle {
    let rot: Bool

    public init(rot: Bool = false) { self.rot = rot }

    public func makeBody(configuration: Configuration) -> some View {
        Flaeche(configuration: configuration, rot: rot)
    }

    private struct Flaeche: View {
        let configuration: ButtonStyleConfiguration
        let rot: Bool
        @State private var maus = false
        @Environment(\.praxis) private var praxis
        @Environment(\.isEnabled) private var aktiv

        var body: some View {
            configuration.label
                .font(.body.weight(.semibold))
                .foregroundStyle(.white)
                .padding(.horizontal, 16)
                .frame(minHeight: 36)
                .background(RoundedRectangle(cornerRadius: Radius.steuerelement)
                    .fill(rot ? Farbe.aufnahmeRot : praxis.farben.basis)
                    .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(.black.opacity(abdunkeln))))
                .opacity(aktiv ? 1 : 0.5)
                .contentShape(Rectangle())
                .onHover { maus = $0 }
                .animation(Bewegung.kurz, value: maus)
                .animation(Bewegung.mittel, value: aktiv)
        }

        private var abdunkeln: Double {
            guard aktiv else { return 0 }
            return configuration.isPressed ? 0.18 : (maus ? 0.08 : 0)
        }
    }
}

/// Sekundärknopf am Mac: weiß mit Rand.
public struct SekundaerKnopfStil: ButtonStyle {
    public init() {}

    public func makeBody(configuration: Configuration) -> some View {
        Flaeche(configuration: configuration)
    }

    private struct Flaeche: View {
        let configuration: ButtonStyleConfiguration
        @State private var maus = false
        @Environment(\.isEnabled) private var aktiv

        var body: some View {
            configuration.label
                .font(.body.weight(.medium))
                .foregroundStyle(Farbe.text)
                .padding(.horizontal, 14)
                .frame(minHeight: 36)
                .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(fuellung))
                .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement)
                    .strokeBorder(maus && aktiv ? Farbe.linieStark : Farbe.linie))
                .opacity(aktiv ? 1 : 0.5)
                .contentShape(Rectangle())
                .onHover { maus = $0 }
                .animation(Bewegung.kurz, value: maus)
                .animation(Bewegung.mittel, value: aktiv)
        }

        private var fuellung: Color {
            guard aktiv else { return Farbe.flaeche }
            return configuration.isPressed ? Farbe.linie : (maus ? Farbe.tabellenkopf : Farbe.flaeche)
        }
    }
}

/// Fehlerzeile unter Formularen. Leer = unsichtbar.
public struct FehlerText: View {
    let text: String?

    public init(_ text: String?) { self.text = text }

    public var body: some View {
        if let text, !text.isEmpty {
            Label(text, systemImage: "exclamationmark.circle")
                .font(.callout)
                .foregroundStyle(BadgeArt.aufnahme.schrift)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}
