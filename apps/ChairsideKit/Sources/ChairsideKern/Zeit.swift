import Foundation

/// Zeiten vom Server: ISO 8601 in UTC mit Millisekunden („2026-12-06T09:58:00.000Z“).
/// Angezeigt wird immer in Wiener Zeit.
public enum Zeit {
    public static let wien = TimeZone(identifier: "Europe/Vienna")!

    public static func lies(_ text: String?) -> Date? {
        guard let text else { return nil }
        let mit = ISO8601DateFormatter()
        mit.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let d = mit.date(from: text) { return d }
        let ohne = ISO8601DateFormatter()
        ohne.formatOptions = [.withInternetDateTime]
        return ohne.date(from: text)
    }

    static var kalender: Calendar {
        var k = Calendar(identifier: .gregorian)
        k.timeZone = wien
        k.locale = Locale(identifier: "de_AT")
        return k
    }

    /// „09:30“
    public static func uhrzeit(_ d: Date) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "de_AT")
        f.timeZone = wien
        f.dateFormat = "HH:mm"
        return f.string(from: d)
    }

    /// „06.12.2026“
    public static func datum(_ d: Date) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "de_AT")
        f.timeZone = wien
        f.dateFormat = "dd.MM.yyyy"
        return f.string(from: d)
    }

    /// „09:30“ für heute, „gestern“, sonst „04.12.“
    public static func kurz(_ d: Date, jetzt: Date = Date()) -> String {
        let k = kalender
        if k.isDate(d, inSameDayAs: jetzt) { return uhrzeit(d) }
        if let gestern = k.date(byAdding: .day, value: -1, to: jetzt), k.isDate(d, inSameDayAs: gestern) { return "gestern" }
        let f = DateFormatter()
        f.locale = Locale(identifier: "de_AT")
        f.timeZone = wien
        f.dateFormat = "dd.MM."
        return f.string(from: d)
    }

    /// Reines Datum vom Server („2027-01-25“) → „25.01.2027“. Unbekanntes Format bleibt unverändert.
    public static func tag(_ isoTag: String) -> String {
        let teile = isoTag.split(separator: "-")
        guard teile.count == 3 else { return isoTag }
        return "\(teile[2]).\(teile[1]).\(teile[0])"
    }

    /// Terminvorschlag: „25.01.2027“ oder „01.02.–08.02.2027“.
    public static func zeitraum(von: String?, bis: String?) -> String? {
        guard let von else { return nil }
        guard let bis, bis != von else { return tag(von) }
        let v = tag(von), b = tag(bis)
        if von.prefix(4) == bis.prefix(4) { return "\(v.dropLast(4))–\(b)" }
        return "\(v)–\(b)"
    }

    public static func istHeute(_ d: Date, jetzt: Date = Date()) -> Bool {
        kalender.isDate(d, inSameDayAs: jetzt)
    }

    /// Dauer in ganzen Minuten: „28 Min.“
    public static func minuten(ms: Int?) -> String? {
        guard let ms, ms > 0 else { return nil }
        return "\(max(1, Int((Double(ms) / 60_000).rounded()))) Min."
    }
}
