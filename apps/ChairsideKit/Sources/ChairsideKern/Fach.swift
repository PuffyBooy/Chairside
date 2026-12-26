import Foundation

/// Fachversion des Servers (`GET /system/status`) bzw. eines Eintrags. Ein Server läuft immer in genau einem Fach.
public enum Fach: String, Codable, Sendable {
    case zahnmedizin
    case urologie

    /// Ältere Server und Entwürfe nennen kein Fach: dann Zahnmedizin.
    public init(roh: String?) { self = roh.flatMap(Fach.init(rawValue:)) ?? .zahnmedizin }

    public var arztTitel: String { self == .zahnmedizin ? "Zahnärzt:in" : "Ärzt:in" }

    /// Auswahl der Termindauer in Minuten
    public var termindauern: [Int] { self == .zahnmedizin ? [15, 20, 30, 45, 60, 90] : [10, 15, 20, 30, 45, 60] }
    public var standarddauer: Int { self == .zahnmedizin ? 30 : 10 }
}

// MARK: - Urologie: Felder (server/chairside/schemas/eintrag-urologie.schema.json)

public struct Messwert: Codable, Hashable, Sendable {
    public let name: String
    /// So wie gesagt, mit Komma („4,8“). Die App rechnet damit nicht.
    public let wert: String
    public let einheit: String?

    public var text: String { [name, wert, einheit].compactMap { $0 }.joined(separator: " ") }
}

public struct Medikament: Codable, Hashable, Sendable {
    public let name: String
    public let dosierung: String?
    public let dauer: String?
    /// `neu`, `weiter`, `geaendert`, `abgesetzt` oder null
    public let aktion: String?

    public var text: String {
        let a = [name, dosierung, dauer].compactMap { $0 }.joined(separator: " ")
        return aktion.map { "\(a) (\($0 == "geaendert" ? "geändert" : $0))" } ?? a
    }
}

/// Diagnose, die die Ärztin / der Arzt im Gespräch selbst ausgesprochen hat. Nie ein Vorschlag des Systems.
public struct Diagnose: Codable, Hashable, Sendable {
    public let text: String
    public let seite: String?
    /// `gesichert`, `verdacht`, `ausgeschlossen` oder `zustand_nach`
    public let sicherheit: String
    public let belege: [Beleg]

    /// Gleiche Formulierung wie im Kartei-Text (server/chairside/kartei.py)
    public var anzeigeText: String {
        let t: String
        switch sicherheit {
        case "verdacht": t = "Verdacht auf \(text)"
        case "ausgeschlossen": t = "\(text) ausgeschlossen"
        case "zustand_nach": t = "Zustand nach: \(text)"
        default: t = text
        }
        return [t, seite].compactMap { $0 }.joined(separator: " ")
    }

    /// Beschriftung der Antwortknöpfe bei `diagnose_unklar`
    public static func sicherheitText(_ s: String) -> String {
        switch s {
        case "gesichert": return "Gesichert"
        case "verdacht": return "Verdacht"
        case "ausgeschlossen": return "Ausgeschlossen"
        case "zustand_nach": return "Zustand nach"
        default: return s
        }
    }
}

enum Urologie {
    static func organ(_ o: String?) -> String? {
        switch o {
        case "niere": return "Niere"
        case "harnleiter": return "Harnleiter"
        case "blase": return "Blase"
        case "prostata": return "Prostata"
        case "harnroehre": return "Harnröhre"
        case "penis": return "Penis"
        case "hoden": return "Hoden"
        case "nebenhoden": return "Nebenhoden"
        default: return nil
        }
    }

    static func untersuchung(_ u: String?) -> String? {
        switch u {
        case "klinisch": return "klinisch"
        case "tastbefund": return "Tastbefund"
        case "ultraschall": return "Ultraschall"
        case "harnbefund": return "Harn"
        case "labor": return "Labor"
        case "harnflussmessung": return "Harnflussmessung"
        case "zystoskopie": return "Zystoskopie"
        case "bildgebung": return "Bildgebung"
        case "histologie": return "Histologie"
        default: return nil
        }
    }

    /// „Niere links“; leer, wenn nichts gesagt wurde
    static func ort(_ organ: String?, _ seite: String?) -> String {
        [Urologie.organ(organ), seite].compactMap { $0 }.joined(separator: " ")
    }
}

public extension Befund {
    /// Befund der Urologie (hat eine Untersuchung statt Zahn und Flächen)
    var istUrologie: Bool { untersuchung != nil }

    /// Worauf sich der Befund bezieht: „36 MO“ bzw. „Ultraschall Niere links“. Kann in der Urologie leer sein.
    func ort(ohneZahn: String) -> String {
        guard istUrologie else { return zahnText(zahnFdi, flaechen, ohneZahn: ohneZahn) }
        return [Urologie.untersuchung(untersuchung) ?? "", Urologie.ort(organ, seite)].filter { !$0.isEmpty }.joined(separator: " ")
    }
}

public extension Therapie {
    /// „36 MO“ bzw. „Blase“. `fach` entscheidet, ob ein fehlender Zahn gezeigt wird.
    func ort(_ fach: Fach, ohneZahn: String) -> String {
        fach == .urologie ? Urologie.ort(organ, seite) : zahnText(zahnFdi, flaechen, ohneZahn: ohneZahn)
    }
}

private func zahnText(_ fdi: String?, _ flaechen: [String], ohneZahn: String) -> String {
    [fdi ?? ohneZahn, flaechen.joined()].filter { !$0.isEmpty }.joined(separator: " ")
}
