import ChairsideKern
import SwiftUI

// Wie sich Chairside anfühlt: Reaktion auf Maus und Druck, kurze Übergänge, ruhiges Nachladen.
// Karten und Zeilen zum Anklicken nehmen diese Stile statt `.buttonStyle(.plain)`.

/// Dauer der Übergänge. Kurz und ohne Nachwippen (DESIGN.md, „Bewegung“).
public enum Bewegung {
    /// Hover, Auswahl, Druck
    public static let kurz = Animation.easeOut(duration: 0.12)
    /// Etwas erscheint oder verschwindet (Rückfrage beantwortet, Bereich gewechselt)
    public static let mittel = Animation.easeOut(duration: 0.2)
}

public extension AnyTransition {
    /// Neuer Inhalt blendet ein, alter ist sofort weg. So liegen nie zwei Texte übereinander.
    static var einblenden: AnyTransition { .asymmetric(insertion: .opacity, removal: .identity) }
}

/// Ladeanzeige mit festem Platz: verschiebt nichts und erscheint erst, wenn es wirklich dauert.
/// Das Nachladen im Hintergrund (bei jedem Ereignis vom Server) bleibt damit unsichtbar.
public struct LadeAnzeige: View {
    let laedt: Bool
    @State private var sichtbar = false

    public init(_ laedt: Bool) { self.laedt = laedt }

    public var body: some View {
        ZStack {
            if sichtbar { ProgressView().controlSize(.small).transition(.opacity) }
        }
        .frame(width: 20, height: 20)
        .task(id: laedt) {
            guard laedt else {
                withAnimation(Bewegung.kurz) { sichtbar = false }
                return
            }
            try? await Task.sleep(for: .milliseconds(500))
            guard !Task.isCancelled else { return }
            withAnimation(Bewegung.kurz) { sichtbar = true }
        }
    }
}

/// Anklickbare Karte: weiß mit Rand, Maus darüber = etwas dunkler, gewählt = Akzent.
public struct KartenStil: ButtonStyle {
    let gewaehlt: Bool

    public init(gewaehlt: Bool = false) { self.gewaehlt = gewaehlt }

    public func makeBody(configuration: Configuration) -> some View {
        Flaeche(configuration: configuration, gewaehlt: gewaehlt)
    }

    private struct Flaeche: View {
        let configuration: ButtonStyleConfiguration
        let gewaehlt: Bool
        @State private var maus = false
        @Environment(\.praxis) private var praxis
        @Environment(\.isEnabled) private var aktiv

        var body: some View {
            let form = RoundedRectangle(cornerRadius: Radius.karte)
            configuration.label
                .background(form.fill(fuellung))
                .overlay(form.strokeBorder(rand, lineWidth: gewaehlt ? 1.5 : 1))
                .opacity(aktiv ? 1 : 0.5)
                .contentShape(form)
                .onHover { maus = $0 }
                .animation(Bewegung.kurz, value: maus)
                .animation(Bewegung.kurz, value: gewaehlt)
                .animation(Bewegung.kurz, value: aktiv)
        }

        private var fuellung: Color {
            if configuration.isPressed { return gewaehlt ? praxis.farben.weich : Farbe.linieFein }
            if gewaehlt { return praxis.farben.toenung }
            return maus && aktiv ? Farbe.tabellenkopf : Farbe.flaeche
        }

        private var rand: Color {
            if gewaehlt { return praxis.farben.basis }
            return maus && aktiv ? Farbe.linieStark : Farbe.linie
        }
    }
}

/// Anklickbare Zeile in Tabelle oder Seitenleiste: ohne Rand, Maus darüber = Tönung.
public struct ZeilenStil: ButtonStyle {
    let radius: CGFloat
    let farbe: Color

    public init(radius: CGFloat = 0, farbe: Color = Farbe.tabellenkopf) {
        self.radius = radius
        self.farbe = farbe
    }

    public func makeBody(configuration: Configuration) -> some View {
        Flaeche(configuration: configuration, radius: radius, farbe: farbe)
    }

    private struct Flaeche: View {
        let configuration: ButtonStyleConfiguration
        let radius: CGFloat
        let farbe: Color
        @State private var maus = false
        @Environment(\.isEnabled) private var aktiv

        var body: some View {
            configuration.label
                .background(RoundedRectangle(cornerRadius: radius)
                    .fill(configuration.isPressed ? Farbe.linie : (maus && aktiv ? farbe : .clear)))
                .opacity(aktiv ? 1 : 0.5)
                .contentShape(Rectangle())
                .onHover { maus = $0 }
                .animation(Bewegung.kurz, value: maus)
        }
    }
}

/// Zifferntaste: leuchtet beim Antippen sofort auf und klingt aus (wie am Sperrbildschirm).
struct ZifferStil: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background(Circle().fill(configuration.isPressed ? Farbe.tasteGedrueckt : Farbe.taste))
            .contentShape(Circle())
            .animation(configuration.isPressed ? nil : .easeOut(duration: 0.25), value: configuration.isPressed)
    }
}

/// Kurzes seitliches Schütteln bei falscher PIN.
struct Schuetteln: GeometryEffect {
    var animatableData: CGFloat

    func effectValue(size: CGSize) -> ProjectionTransform {
        ProjectionTransform(CGAffineTransform(translationX: 9 * sin(animatableData * .pi * 6), y: 0))
    }
}

/// Liste mit Auswahl: Pfeiltasten hoch/runter wechseln den Eintrag, die Liste scrollt mit.
/// Die Zeilen brauchen als `id` denselben Wert wie `ids`.
public struct AuswahlListe<Inhalt: View>: View {
    let ids: [String]
    @Binding var auswahl: String?
    let abstand: CGFloat
    let inhalt: Inhalt
    @FocusState private var fokus: Bool

    public init(ids: [String], auswahl: Binding<String?>, abstand: CGFloat = 10, @ViewBuilder inhalt: () -> Inhalt) {
        self.ids = ids
        _auswahl = auswahl
        self.abstand = abstand
        self.inhalt = inhalt()
    }

    public var body: some View {
        ScrollViewReader { leser in
            let liste = ScrollView {
                LazyVStack(alignment: .leading, spacing: abstand) { inhalt }
            }
            #if os(macOS)
            liste
                .focusable()
                .focused($fokus)
                .focusEffectDisabled()
                .onMoveCommand { richtung in
                    switch richtung {
                    case .up: springen(-1, leser)
                    case .down: springen(1, leser)
                    default: break
                    }
                }
                .simultaneousGesture(TapGesture().onEnded { fokus = true })
            #else
            liste
            #endif
        }
    }

    private func springen(_ schritt: Int, _ leser: ScrollViewProxy) {
        guard let ziel = Nachbar.id(in: ids, von: auswahl, schritt: schritt) else { return }
        auswahl = ziel
        leser.scrollTo(ziel)
    }
}
