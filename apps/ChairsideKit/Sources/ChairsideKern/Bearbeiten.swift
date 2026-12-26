import Foundation

/// Ein Textfeld des Entwurfs, das die Ärztin / der Arzt direkt ändern kann (`PATCH …/entwurf`, JSON-Patch).
/// Bewusst nur Text: Zähne und Flächen laufen über Rückfragen (oder `ZahnAnnahme`), damit die Regeln greifen.
public struct BearbeitbaresFeld: Identifiable, Hashable, Sendable {
    /// JSON-Pointer, z. B. `/befunde/0/beschreibung`
    public let pfad: String
    /// Überschrift, z. B. „Befund 36 MO“
    public let titel: String
    public let text: String
    public let belege: [Beleg]

    public var id: String { pfad }

    /// JSON-Patch, der den Text ersetzt.
    public func patch(neuerText: String) -> [[String: String]] {
        [["op": "replace", "path": pfad, "value": neuerText]]
    }
}

public extension Eintrag {
    /// Alle Textfelder in der Reihenfolge des Eintrags.
    var bearbeitbareFelder: [BearbeitbaresFeld] {
        func titel(_ name: String, _ ort: String) -> String { ort.isEmpty ? name : "\(name) \(ort)" }
        var f: [BearbeitbaresFeld] = []
        if let k = kurzfassung { f.append(.init(pfad: "/kurzfassung/text", titel: "Kurzfassung", text: k.text, belege: k.belege)) }
        if let a = anlass { f.append(.init(pfad: "/anlass/text", titel: "Anlass", text: a.text, belege: a.belege)) }
        for (i, a) in anamneseAenderungen.enumerated() {
            f.append(.init(pfad: "/anamnese_aenderungen/\(i)/text", titel: a.anamneseTitel, text: a.text, belege: a.belege))
        }
        for (i, b) in befunde.enumerated() {
            f.append(.init(pfad: "/befunde/\(i)/beschreibung", titel: titel("Befund", b.ort(ohneZahn: "?")), text: b.beschreibung, belege: b.belege))
            for (j, m) in b.messwerte.enumerated() {
                f.append(.init(pfad: "/befunde/\(i)/messwerte/\(j)/wert", titel: m.name, text: m.wert, belege: b.belege))
            }
        }
        for (i, d) in diagnosen.enumerated() {
            f.append(.init(pfad: "/diagnosen/\(i)/text", titel: "Diagnose", text: d.text, belege: d.belege))
        }
        for (i, t) in therapie.enumerated() {
            f.append(.init(pfad: "/therapie/\(i)/beschreibung", titel: titel("Therapie", t.ort(fach, ohneZahn: "?")), text: t.beschreibung, belege: t.belege))
        }
        for (i, a) in aufklaerung.enumerated() {
            f.append(.init(pfad: "/aufklaerung/\(i)/inhalt", titel: "Aufklärung \(a.thema)", text: a.inhalt, belege: a.belege))
            for (liste, punkte, name) in [("risiken", a.risiken, "Risiko"), ("alternativen", a.alternativen, "Alternative"),
                                          ("kosten", a.kosten, "Kosten")] {
                for (j, p) in punkte.enumerated() {
                    f.append(.init(pfad: "/aufklaerung/\(i)/\(liste)/\(j)/text", titel: "\(name) (\(a.thema))", text: p.text, belege: p.belege))
                }
            }
            for (j, q) in a.fragen.enumerated() {
                f.append(.init(pfad: "/aufklaerung/\(i)/fragen/\(j)/antwort", titel: "Antwort auf „\(q.frage)“",
                               text: q.antwort ?? "", belege: q.belege))
            }
        }
        if let ft = folgetermin { f.append(.init(pfad: "/folgetermin/wann", titel: "Folgetermin", text: ft.wann, belege: ft.belege)) }
        for (i, a) in aufgaben.enumerated() {
            f.append(.init(pfad: "/aufgaben/\(i)/text", titel: "Aufgabe \(Aufgabe.artText(a.art))", text: a.text, belege: a.belege))
        }
        return f
    }
}

/// Ein Zahn, den die Prüfung aus dem Gespräch davor übernommen hat, weil er im Satz selbst nicht gesagt
/// wurde ("Beim Fünfer …" nach "Sechser unten links" → 35). Keine Rückfrage, die Freigabe geht trotzdem;
/// die App zeigt ihn farbig mit „Passt“ und „Ändern“. Die Leistungen rechnet der Server nach jeder Änderung neu.
public struct ZahnAnnahme: Identifiable, Hashable, Sendable {
    /// JSON-Pointer des Befunds bzw. der Therapie, z. B. `/befunde/1`
    public let pfad: String
    public let zahn: String

    public init(pfad: String, zahn: String) {
        self.pfad = pfad
        self.zahn = zahn
    }

    public var id: String { pfad }

    /// Markierung entfernen, Zahn bleibt.
    public func patchBestaetigen() -> [[String: String]] {
        [["op": "remove", "path": "\(pfad)/zahn_angenommen"]]
    }

    /// Anderen Zahn setzen, Markierung entfernen.
    public func patch(neuerZahn: String) -> [[String: String]] {
        [["op": "replace", "path": "\(pfad)/zahn_fdi", "value": neuerZahn],
         ["op": "remove", "path": "\(pfad)/zahn_angenommen"]]
    }

    /// FDI wie am Server: 11–48, Milchzähne 51–85.
    public static func gueltig(_ zahn: String) -> Bool {
        zahn.range(of: "^([1-4][1-8]|[5-8][1-5])$", options: .regularExpression) != nil
    }
}

public extension Eintrag {
    /// Alle angenommenen Zähne (für den Hinweis über dem Eintrag).
    var zahnAnnahmen: [ZahnAnnahme] {
        var a: [ZahnAnnahme] = []
        for (i, b) in befunde.enumerated() where b.zahnAngenommen == true {
            if let z = b.zahnFdi { a.append(.init(pfad: "/befunde/\(i)", zahn: z)) }
        }
        for (i, t) in therapie.enumerated() where t.zahnAngenommen == true {
            if let z = t.zahnFdi { a.append(.init(pfad: "/therapie/\(i)", zahn: z)) }
        }
        return a
    }
}
