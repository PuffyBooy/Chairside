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

    /// Minuten seit Mitternacht in Wiener Zeit: 09:30 → 570
    public static func minuteDesTages(_ d: Date) -> Int {
        let t = kalender.dateComponents([.hour, .minute], from: d)
        return (t.hour ?? 0) * 60 + (t.minute ?? 0)
    }

    /// Dauer in ganzen Minuten: „28 Min.“
    public static func minuten(ms: Int?) -> String? {
        guard let ms, ms > 0 else { return nil }
        return "\(max(1, Int((Double(ms) / 60_000).rounded()))) Min."
    }

    /// Zeitpunkt für die API: ISO 8601 in UTC („2026-12-21T08:30:00Z“).
    public static func iso(_ d: Date) -> String {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f.string(from: d)
    }

    /// Kalendertag in Wiener Zeit für die API: „2026-12-21“.
    public static func isoTag(_ d: Date) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = wien
        f.dateFormat = "yyyy-MM-dd"
        return f.string(from: d)
    }

    /// „Montag, 21. Dezember 2026“
    public static func langesDatum(_ d: Date) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "de_AT")
        f.timeZone = wien
        f.dateFormat = "EEEE, d. MMMM yyyy"
        return f.string(from: d)
    }

    /// Anderer Tag (`tage` vor oder zurück), in Wiener Zeit gerechnet.
    public static func tag(_ d: Date, plus tage: Int) -> Date {
        kalender.date(byAdding: .day, value: tage, to: d) ?? d
    }

    /// Nächste volle Viertelstunde ab `d` (auf `d` selbst, wenn es schon passt).
    public static func naechsteViertelstunde(_ d: Date) -> Date {
        let k = kalender
        let minute = k.component(.minute, from: d)
        let rest = (15 - minute % 15) % 15
        // Wien hat volle Stunden Versatz zu UTC: auf die Minute abrunden geht über die Referenzzeit
        let ohneSekunden = Date(timeIntervalSinceReferenceDate: (d.timeIntervalSinceReferenceDate / 60).rounded(.down) * 60)
        return k.date(byAdding: .minute, value: rest, to: ohneSekunden) ?? d
    }
}
