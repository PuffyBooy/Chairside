import Foundation

/// Rechnet Termine eines Tages in ein Zeitraster um (Kalender am Mac): Minuten seit Mitternacht in Wiener Zeit,
/// sichtbare Stunden, und nebeneinander liegende Spuren, wenn sich Termine im selben Raum überschneiden.
public struct Tagesraster: Equatable, Sendable {
    public struct Block: Equatable, Sendable {
        public let id: String
        public let von: Int
        public let bis: Int
        /// Spur 0 … `spuren` − 1 (nebeneinander bei Überschneidung)
        public var spur = 0
        public var spuren = 1

        public init(id: String, von: Int, bis: Int, spur: Int = 0, spuren: Int = 1) {
            self.id = id
            self.von = von
            self.bis = bis
            self.spur = spur
            self.spuren = spuren
        }
    }

    /// Erste und letzte sichtbare Stunde (0 … 24)
    public let vonStunde: Int
    public let bisStunde: Int

    /// Mindestens 8 bis 18 Uhr; früher oder später nur, wenn dort Termine liegen.
    public init(bloecke: [Block]) {
        vonStunde = min(8, (bloecke.map(\.von).min() ?? 480) / 60)
        bisStunde = min(24, max(18, ((bloecke.map(\.bis).max() ?? 1080) + 59) / 60))
    }

    /// Termin → Block. Endet er am nächsten Tag, reicht er bis Mitternacht. `nil` bei unlesbarer Zeit.
    public static func block(_ t: TagesplanEintrag) -> Block? {
        guard let b = Zeit.lies(t.beginn), let e = Zeit.lies(t.ende) else { return nil }
        let von = Zeit.minuteDesTages(b)
        let bis = Zeit.minuteDesTages(e)
        return Block(id: t.terminId, von: von, bis: bis > von ? bis : (e > b ? 24 * 60 : von + 5))
    }

    /// Verteilt überschneidende Blöcke auf Spuren. Blöcke, die sich nur berühren, stehen untereinander.
    public static func verteilt(_ bloecke: [Block]) -> [Block] {
        var ergebnis: [Block] = []
        var gruppe: [Block] = []
        var enden: [Int] = []
        func abschliessen() {
            ergebnis += gruppe.map { Block(id: $0.id, von: $0.von, bis: $0.bis, spur: $0.spur, spuren: enden.count) }
            gruppe = []
            enden = []
        }
        for var b in bloecke.sorted(by: { ($0.von, $0.bis, $0.id) < ($1.von, $1.bis, $1.id) }) {
            if let letztes = enden.max(), letztes <= b.von { abschliessen() }
            if let frei = enden.firstIndex(where: { $0 <= b.von }) {
                b.spur = frei
                enden[frei] = b.bis
            } else {
                b.spur = enden.count
                enden.append(b.bis)
            }
            gruppe.append(b)
        }
        abschliessen()
        return ergebnis
    }
}

/// Nächster oder voriger Eintrag einer Liste (Pfeiltasten). Bleibt am Rand stehen.
public enum Nachbar {
    public static func id(in ids: [String], von: String?, schritt: Int) -> String? {
        guard !ids.isEmpty else { return nil }
        guard let von, let i = ids.firstIndex(of: von) else { return schritt > 0 ? ids.first : ids.last }
        return ids[max(0, min(ids.count - 1, i + schritt))]
    }
}
