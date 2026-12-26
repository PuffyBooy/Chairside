import ChairsideKern
import ChairsideUI
import SwiftUI

/// Tag als Zeitraster: Räume als Spalten, Termine so hoch wie sie dauern, rote Jetzt-Linie
/// (Mockup design/gewaehlt/mac-Kalender.png).
struct KalenderRaster: View {
    let modell: KalenderModell
    let oeffnen: (TagesplanEintrag) -> Void
    @Environment(\.praxis) private var praxis

    /// Höhe einer Minute: ein Termin mit 30 min hat Platz für Name und Art. In der Urologie sind die Termine
    /// kurz (10 min), darum mehr Höhe, sonst überdecken sich die Karten.
    private var proMinute: CGFloat { modell.stamm.fach == .urologie ? 3 : 1.8 }
    private let zeitspalte: CGFloat = 60

    var body: some View {
        let raster = modell.raster
        ScrollViewReader { leser in
            ScrollView {
                LazyVStack(spacing: 0, pinnedViews: .sectionHeaders) {
                    Section {
                        flaeche(raster).padding(.vertical, 10)
                    } header: {
                        kopf
                    }
                }
            }
            .task(id: modell.planTag) {
                // Zu „jetzt“ oder zum ersten Termin springen, einmal pro Tag
                guard modell.geladen, let stunde = startStunde(raster) else { return }
                leser.scrollTo(stunde, anchor: .top)
            }
        }
        .background(Farbe.flaeche)
        .clipShape(RoundedRectangle(cornerRadius: Radius.karte))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
    }

    private func startStunde(_ raster: Tagesraster) -> Int? {
        let erste = modell.stamm.raeume.flatMap { modell.termine(raum: $0.id) }
            .compactMap(Tagesraster.block).map(\.von).min()
        let minute = modell.istHeute ? Zeit.minuteDesTages(Date()) - 60 : erste
        return minute.map { max(raster.vonStunde, min(raster.bisStunde - 1, $0 / 60)) }
    }

    private var kopf: some View {
        VStack(spacing: 0) {
            HStack(spacing: 0) {
                Color.clear.frame(width: zeitspalte, height: 1)
                ForEach(modell.stamm.raeume) { r in
                    HStack(spacing: 6) {
                        Text(praxis.raumname(r)).font(.headline)
                        if modell.geladen {
                            let n = modell.termine(raum: r.id).count
                            Text("· " + (n == 0 ? "keine Termine" : n == 1 ? "1 Termin" : "\(n) Termine"))
                                .foregroundStyle(Farbe.textGedaempft)
                        }
                        Spacer(minLength: 0)
                    }
                    .lineLimit(1)
                    .padding(.horizontal, 14)
                    .frame(maxWidth: .infinity)
                }
            }
            .frame(height: 44)
            Divider()
        }
        .background(Farbe.flaeche)
    }

    private func flaeche(_ raster: Tagesraster) -> some View {
        ZStack(alignment: .topLeading) {
            stunden(raster)
            HStack(spacing: 0) {
                Color.clear.frame(width: zeitspalte)
                ForEach(modell.stamm.raeume) { r in spalte(r, raster) }
            }
            if modell.istHeute { jetztLinie(raster) }
        }
        .frame(height: hoehe(raster))
        .padding(.trailing, 6)
    }

    private func hoehe(_ raster: Tagesraster) -> CGFloat {
        CGFloat((raster.bisStunde - raster.vonStunde) * 60) * proMinute
    }

    private func y(_ minute: Int, _ raster: Tagesraster) -> CGFloat {
        CGFloat(minute - raster.vonStunde * 60) * proMinute
    }

    /// Stundenlinien mit Uhrzeit; jede Stunde ist ein Sprungziel zum Scrollen
    private func stunden(_ raster: Tagesraster) -> some View {
        VStack(spacing: 0) {
            ForEach(raster.vonStunde ..< raster.bisStunde, id: \.self) { h in
                HStack(alignment: .top, spacing: 0) {
                    Text(String(format: "%02d:00", h))
                        .font(.callout)
                        .monospacedDigit()
                        .foregroundStyle(Farbe.textGedaempft)
                        .padding(.top, 4)
                        .padding(.leading, 14)
                        .frame(width: zeitspalte, alignment: .leading)
                    VStack(spacing: 0) {
                        Rectangle().fill(Farbe.linie).frame(height: 1)
                        Spacer(minLength: 0)
                        Rectangle().fill(Farbe.linieFein).frame(height: 1)
                        Spacer(minLength: 0)
                    }
                }
                .frame(height: 60 * proMinute, alignment: .top)
                .id(h)
            }
        }
        .accessibilityHidden(true)
    }

    private func spalte(_ r: Raum, _ raster: Tagesraster) -> some View {
        let termine = modell.termine(raum: r.id)
        let nachId = Dictionary(termine.map { ($0.terminId, $0) }, uniquingKeysWith: { a, _ in a })
        let bloecke = Tagesraster.verteilt(termine.compactMap(Tagesraster.block))
        return GeometryReader { g in
            ForEach(bloecke, id: \.id) { b in
                if let t = nachId[b.id] {
                    let breite = g.size.width / CGFloat(b.spuren)
                    let h = max(CGFloat(b.bis - b.von) * proMinute - 4, 24)
                    karte(t, hoehe: h)
                        .frame(width: max(breite - 8, 20), height: h)
                        .offset(x: breite * CGFloat(b.spur) + 4, y: y(b.von, raster) + 2)
                }
            }
        }
        .frame(maxWidth: .infinity)
    }

    private func karte(_ t: TagesplanEintrag, hoehe: CGFloat) -> some View {
        let badge = KalenderModell.badge(t)
        let name = t.patient?.name ?? "Unbekannt"
        let zeit = [t.beginn, t.ende].compactMap { Zeit.lies($0).map(Zeit.uhrzeit) }.joined(separator: "–")
        let details = [zeit, t.titel, t.behandlerKuerzel].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
        return Button {
            oeffnen(t)
        } label: {
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 8) {
                    Text(name).font(.body.weight(.semibold)).lineLimit(1)
                    Spacer(minLength: 0)
                    StatusBadge(badge.text, art: badge.art)
                }
                if hoehe >= 48 {
                    Text(details).font(.callout).monospacedDigit().foregroundStyle(Farbe.textGedaempft).lineLimit(1)
                }
            }
            .padding(.horizontal, 10)
            .padding(.vertical, hoehe >= 48 ? 6 : 1)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
        .buttonStyle(KartenStil())
        .disabled(modell.arbeitet.contains(t.terminId))
        .help("\(name)\n\(details)")
        .accessibilityLabel("\(name), \(details), \(badge.text)")
    }

    private func jetztLinie(_ raster: Tagesraster) -> some View {
        TimelineView(.everyMinute) { zeit in
            let minute = Zeit.minuteDesTages(zeit.date)
            if minute >= raster.vonStunde * 60, minute < raster.bisStunde * 60 {
                Rectangle()
                    .fill(Farbe.aufnahmeRot)
                    .frame(height: 2)
                    .padding(.leading, zeitspalte)
                    .offset(y: y(minute, raster) - 1)
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}
