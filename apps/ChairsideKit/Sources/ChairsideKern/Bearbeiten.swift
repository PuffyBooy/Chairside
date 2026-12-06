import Foundation

/// Ein Textfeld des Entwurfs, das die Ärztin / der Arzt direkt ändern kann (`PATCH …/entwurf`, JSON-Patch).
/// Bewusst nur Text: Zähne und Flächen laufen über Rückfragen, damit die Regeln greifen.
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
        func zahn(_ fdi: String?, _ fl: [String]) -> String { [fdi ?? "?", fl.joined()].filter { !$0.isEmpty }.joined(separator: " ") }
        var f: [BearbeitbaresFeld] = []
        if let k = kurzfassung { f.append(.init(pfad: "/kurzfassung/text", titel: "Kurzfassung", text: k.text, belege: k.belege)) }
        if let a = anlass { f.append(.init(pfad: "/anlass/text", titel: "Anlass", text: a.text, belege: a.belege)) }
        for (i, a) in anamneseAenderungen.enumerated() {
            f.append(.init(pfad: "/anamnese_aenderungen/\(i)/text", titel: "Anamnese", text: a.text, belege: a.belege))
        }
        for (i, b) in befunde.enumerated() {
            f.append(.init(pfad: "/befunde/\(i)/beschreibung", titel: "Befund \(zahn(b.zahnFdi, b.flaechen))", text: b.beschreibung, belege: b.belege))
        }
        for (i, t) in therapie.enumerated() {
            f.append(.init(pfad: "/therapie/\(i)/beschreibung", titel: "Therapie \(zahn(t.zahnFdi, t.flaechen))", text: t.beschreibung, belege: t.belege))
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
