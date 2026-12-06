import Foundation

/// Die fünf festen Statusarten aus DESIGN.md („Status-ist-Bedeutung“). Gleich auf Mac und iPad.
public enum BadgeArt: String, Sendable, CaseIterable {
    /// Freigegeben / Gut (grün)
    case erledigt
    /// Rückfrage / In Freigabe / Einwilligung fehlt (gelb): braucht eine Handlung
    case offen
    /// Nur laufende Aufnahme (rot, mit Punkt)
    case aufnahme
    /// Geplant / Bereit (grau)
    case neutral
    /// Als Nächstes (blau)
    case info
}

/// Zustände einer Behandlung am Server (server/chairside/zustand.py).
public enum Behandlungsstatus: Equatable, Sendable {
    case angelegt, aufnahme, nachlauf, extraktion, pruefung, rueckfragen, bereit
    case freigegeben, uebergabe, uebergabeFehler, uebertragen, abgeschlossen, abgebrochen
    case unbekannt(String)

    public init(roh: String) {
        switch roh {
        case "angelegt": self = .angelegt
        case "aufnahme": self = .aufnahme
        case "nachlauf": self = .nachlauf
        case "extraktion": self = .extraktion
        case "pruefung": self = .pruefung
        case "rueckfragen": self = .rueckfragen
        case "bereit": self = .bereit
        case "freigegeben": self = .freigegeben
        case "uebergabe": self = .uebergabe
        case "uebergabe_fehler": self = .uebergabeFehler
        case "uebertragen": self = .uebertragen
        case "abgeschlossen": self = .abgeschlossen
        case "abgebrochen": self = .abgebrochen
        default: self = .unbekannt(roh)
        }
    }

    /// Der Server arbeitet noch (Transkript, Entwurf, Prüfung).
    public var inArbeit: Bool { [.nachlauf, .extraktion, .pruefung].contains(self) }

    /// Freigegeben, aber noch nicht in die Ordinationssoftware eingefügt.
    public var wartetAufEinfuegen: Bool { self == .uebergabe || self == .uebergabeFehler || self == .freigegeben }

    /// Fertig übergeben.
    public var erledigt: Bool { self == .uebertragen || self == .abgeschlossen }

    /// Entwurf, Rückfragen und Leistungen sind noch änderbar.
    public var aenderbar: Bool { self == .rueckfragen || self == .bereit }

    /// Badge mit Wort und Statusart. Rückfragen mit Anzahl.
    public func badge(offeneRueckfragen: Int = 0) -> (text: String, art: BadgeArt) {
        switch self {
        case .angelegt: return ("Angelegt", .neutral)
        case .aufnahme: return ("Aufnahme", .aufnahme)
        case .nachlauf, .extraktion, .pruefung: return ("In Arbeit", .neutral)
        case .rueckfragen:
            let n = max(offeneRueckfragen, 1)
            return (n == 1 ? "1 Rückfrage" : "\(n) Rückfragen", .offen)
        case .bereit: return ("Bereit", .neutral)
        case .freigegeben, .uebergabe: return ("Einfügen offen", .offen)
        case .uebergabeFehler: return ("Übergabe prüfen", .offen)
        case .uebertragen, .abgeschlossen: return ("Freigegeben", .erledigt)
        case .abgebrochen: return ("Abgebrochen", .neutral)
        case let .unbekannt(roh): return (roh, .neutral)
        }
    }
}
