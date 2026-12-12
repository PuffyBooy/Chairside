import ChairsideKern
import SwiftUI

/// „Letztes Mal“: Kurzfassung der letzten freigegebenen Behandlung, beim nächsten Termin in 5 Sekunden lesbar.
/// Der Server liefert sie nur an Ärzt:innen und Assistenz.
public struct LetztesMal: View {
    let kurzfassung: LetzteKurzfassung
    var gross = false

    public init(_ kurzfassung: LetzteKurzfassung, gross: Bool = false) {
        self.kurzfassung = kurzfassung
        self.gross = gross
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Letztes Mal · \(Zeit.tag(kurzfassung.datum))" + (kurzfassung.behandlerKuerzel.map { " · \($0)" } ?? ""))
                .font(gross ? .callout.weight(.semibold) : .caption.weight(.semibold))
                .foregroundStyle(Farbe.textGedaempft)
            Text(kurzfassung.text)
                .font(gross ? .title3 : .body)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(gross ? 18 : 12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.tabellenkopf))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
        .accessibilityElement(children: .combine)
    }
}
