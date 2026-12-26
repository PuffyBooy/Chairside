import ChairsideKern
import Foundation
import Observation
import SwiftUI

/// Ein Eintrag (eine Behandlung) zum Prüfen und Freigeben. Gleich für Mac und iPad.
///
/// Regeln (der Server erzwingt sie, die App zeigt sie nur an):
/// - Nur die behandelnde Ärztin / der behandelnde Arzt beantwortet Rückfragen, bearbeitet und gibt frei. Keine Vertretung.
/// - Assistenz sieht den Entwurf, aber kein Transkript, und kann nach der Freigabe kopieren und „eingefügt“ bestätigen.
@MainActor
@Observable
public final class EintragModell: Identifiable {
    /// Namen für die Anzeige; kommen von der Liste bzw. vom Tagesplan.
    public struct Kontext: Equatable, Sendable {
        public var patientName: String
        public var raumName: String
        public var behandlerName: String

        public init(patientName: String, raumName: String, behandlerName: String) {
            self.patientName = patientName
            self.raumName = raumName
            self.behandlerName = behandlerName
        }
    }

    public let id: String
    public let api: ApiClient
    public let ich: Ich
    public var kontext: Kontext

    public private(set) var behandlung: Behandlung?
    public private(set) var entwurf: Entwurf?
    public private(set) var rueckfragen: [Rueckfrage] = []
    public private(set) var kartei: KarteiText?
    /// Briefentwurf an die Zuweiser:in, nach der Freigabe (nur Urologie)
    public private(set) var arztbrief: String?
    public private(set) var aktionLaeuft = false
    public var fehler: String?

    /// `vorab`: schon bekannter Stand aus der Liste, damit Kopf und Status sofort stehen.
    public init(id: String, api: ApiClient, ich: Ich, kontext: Kontext, vorab: Behandlung? = nil) {
        self.id = id
        self.api = api
        self.ich = ich
        self.kontext = kontext
        behandlung = vorab
    }

    // MARK: Ableitungen

    public var zustand: Behandlungsstatus? { behandlung?.zustand }
    public var offeneRueckfragen: [Rueckfrage] { rueckfragen.filter { !$0.beantwortet } }
    public var beantworteteRueckfragen: [Rueckfrage] { rueckfragen.filter(\.beantwortet) }

    /// Eigene Behandlung der angemeldeten Ärztin / des Arztes?
    public var istEigene: Bool {
        guard let behandlung else { return false }
        return ich.istArzt && behandlung.behandlerId == ich.benutzerId
    }

    /// Rückfragen beantworten, Text ändern, Leistungen streichen.
    public var darfBearbeiten: Bool { istEigene && zustand?.aenderbar == true }

    public var darfFreigeben: Bool { istEigene && zustand == .bereit && offeneRueckfragen.isEmpty }

    public var nachhoerenMoeglich: Bool { ich.istArzt && behandlung?.audioGeloescht == false }

    /// Touch-ID-Schlüssel (nur Mac). Am iPad wird mit PIN freigegeben (Plan 8.5).
    public var touchID: TouchIDSchluessel? {
        ich.geraetTyp == "mac" ? TouchIDSchluessel.laden(kuerzel: ich.kuerzel) : nil
    }

    /// Kartei-Text zum Kopieren (nach der Freigabe ohne Entwurfs-Hinweis).
    public var karteiText: String { kartei?.text ?? entwurf?.karteiText ?? "" }

    // MARK: Laden

    public func laden() async {
        do {
            let b = try await api.behandlung(id)
            behandlung = b
            let z = b.zustand
            if !b.inhalteGeloescht, !z.inArbeit, z != .aufnahme, z != .angelegt, z != .abgebrochen {
                entwurf = try? await api.entwurf(id)
                rueckfragen = (try? await api.rueckfragen(id)) ?? []
                if z.wartetAufEinfuegen || z.erledigt {
                    kartei = try? await api.karteiText(id)
                    if entwurf?.inhalt.fach == .urologie { arztbrief = try? await api.arztbrief(id).text }
                }
            }
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    /// Wartet, bis der Entwurf fertig ist (nach dem Stopp der Aufnahme), und lädt dann alles.
    public func warteAufEntwurf() async {
        while !Task.isCancelled {
            await laden()
            if let z = zustand, !z.inArbeit, z != .aufnahme, z != .angelegt { return }
            try? await Task.sleep(for: .seconds(2))
        }
    }

    // MARK: Aktionen

    private func aktion(_ tun: () async throws -> Void) async {
        aktionLaeuft = true
        defer { aktionLaeuft = false }
        do {
            try await tun()
            fehler = nil
        } catch SchluesselFehler.abgebrochen {
            // Touch ID abgebrochen: nichts passiert
        } catch let f as ApiFehler where f.code == "version_veraltet" {
            fehler = "Der Eintrag wurde inzwischen geändert. Bitte noch einmal prüfen."
            await laden()
        } catch {
            fehler = error.localizedDescription
        }
    }

    public func beantworten(_ r: Rueckfrage, art: AntwortArt, wert: String? = nil) async {
        await aktion {
            let e = try await api.beantworten(behandlung: id, rueckfrage: r.id, art: art, wert: wert)
            let neu = try? await api.entwurf(id)
            // Beantwortete Rückfrage ausblenden, der Rest rückt ruhig nach
            withAnimation(Bewegung.mittel) {
                rueckfragen = e.rueckfragen
                behandlung = e.status
                entwurf = neu
            }
        }
    }

    public func leistungUmschalten(_ l: Leistung) async {
        await aktion {
            entwurf = try await api.leistungSetzen(behandlung: id, leistung: l.id, status: l.gestrichen ? "vorgeschlagen" : "gestrichen")
        }
    }

    /// Text eines Feldes ändern. Schlägt fehl, wenn jemand anderes den Entwurf inzwischen geändert hat.
    public func bearbeiten(_ feld: BearbeitbaresFeld, neuerText: String) async {
        guard let version = entwurf?.version else { return }
        let text = neuerText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, text != feld.text else { return }
        await aktion {
            entwurf = try await api.entwurfAendern(id, version: version, patch: feld.patch(neuerText: text))
        }
    }

    /// Angenommenen Zahn bestätigen (Markierung weg, Zahn bleibt).
    public func zahnBestaetigen(_ a: ZahnAnnahme) async {
        guard let version = entwurf?.version else { return }
        await aktion { entwurf = try await api.entwurfAendern(id, version: version, patch: a.patchBestaetigen()) }
    }

    /// Angenommenen Zahn durch einen anderen ersetzen. Die Leistungen rechnet der Server neu.
    public func zahnAendern(_ a: ZahnAnnahme, neuerZahn: String) async {
        guard let version = entwurf?.version else { return }
        let z = neuerZahn.trimmingCharacters(in: .whitespacesAndNewlines)
        guard ZahnAnnahme.gueltig(z) else {
            fehler = "Zahn nach FDI angeben, z. B. 36"
            return
        }
        await aktion { entwurf = try await api.entwurfAendern(id, version: version, patch: a.patch(neuerZahn: z)) }
    }

    /// Freigabe mit PIN, sonst mit Touch ID (wenn eingerichtet). Der Server prüft Hash, Version und Signatur.
    public func freigeben(pin: String? = nil) async {
        await aktion {
            let c = try await api.freigabeChallenge(id)
            let ergebnis: FreigabeErgebnis
            if let pin {
                ergebnis = try await api.freigebenPIN(id, challenge: c, pin: pin)
            } else if let touchID {
                ergebnis = try await api.freigebenTouchID(id, challenge: c,
                                                          schluessel: touchID.mitGrund("Eintrag für \(kontext.patientName) freigeben"))
            } else {
                throw ApiFehler(status: 0, code: "pin_noetig", titel: "Bitte PIN eingeben.")
            }
            behandlung = ergebnis.status
            await laden()
        }
    }

    /// Nach dem Einfügen in die Ordinationssoftware. Der Server löscht danach sofort das Audio.
    public func eingefuegtBestaetigen() async {
        await aktion {
            behandlung = try await api.uebergabeBestaetigen(id)
            await laden()
        }
    }

    public func audio(abschnitt: String) async throws -> Data {
        try await api.abschnittAudio(behandlung: id, abschnitt: abschnitt)
    }
}

public extension Rueckfrage {
    /// Text für eine beantwortete Rückfrage.
    var antwortText: String {
        switch antwortArt {
        case "nicht_dokumentieren": return "Nicht dokumentiert"
        case "bestaetigt": return "Bestätigt"
        default: return antwort ?? "Beantwortet"
        }
    }
}

/// Zeilen für die Anzeige des Eintrags (Feldname, Text, Zitate). Gleich auf Mac und iPad.
public struct AnzeigeZeile: Identifiable, Hashable {
    public let id: String
    public let titel: String
    public let text: String
    public let belege: [Beleg]
    /// Pfad zum Bearbeiten, wenn das Feld ein Textfeld ist.
    public let feld: BearbeitbaresFeld?
    /// Zahn aus dem Zusammenhang angenommen: farbig zeigen, mit „Passt“ und „Ändern“.
    public var zahnAnnahme: ZahnAnnahme? = nil
}

public extension Eintrag {
    /// Alle Felder in der Reihenfolge des Mockups, mit Zusatzangaben (Material, Anästhesie).
    var anzeige: [AnzeigeZeile] {
        let felder = Dictionary(uniqueKeysWithValues: bearbeitbareFelder.map { ($0.pfad, $0) })
        func teile(_ t: [String?], _ trenner: String = " · ") -> String { t.compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: trenner) }
        let annahmen = Dictionary(uniqueKeysWithValues: zahnAnnahmen.map { ($0.pfad, $0) })
        func annahme(_ pfad: String) -> ZahnAnnahme? { annahmen[pfad] }
        var z: [AnzeigeZeile] = []
        if let k = kurzfassung {
            z.append(.init(id: "/kurzfassung/text", titel: "Kurzfassung", text: k.text, belege: k.belege, feld: felder["/kurzfassung/text"]))
        }
        if let a = anlass { z.append(.init(id: "/anlass/text", titel: "Anlass", text: a.text, belege: a.belege, feld: felder["/anlass/text"])) }
        for (i, a) in anamneseAenderungen.enumerated() {
            let p = "/anamnese_aenderungen/\(i)/text"
            z.append(.init(id: p, titel: "Anamnese", text: a.art == nil || a.art == "sonstiges" ? a.text : "\(a.anamneseTitel): \(a.text)",
                           belege: a.belege, feld: felder[p]))
        }
        for (i, b) in befunde.enumerated() {
            let p = "/befunde/\(i)/beschreibung"
            z.append(.init(id: p, titel: "Befund", text: teile([b.ort(ohneZahn: "Zahn ?"), b.beschreibung]), belege: b.belege, feld: felder[p],
                           zahnAnnahme: annahme("/befunde/\(i)")))
            // Messwerte einzeln, damit sich jede Zahl für sich ausbessern lässt (Zitat steht beim Befund darüber)
            for (j, m) in b.messwerte.enumerated() {
                let pp = "/befunde/\(i)/messwerte/\(j)/wert"
                z.append(.init(id: pp, titel: "Befund", text: m.text, belege: [], feld: felder[pp]))
            }
        }
        for (i, d) in diagnosen.enumerated() {
            let p = "/diagnosen/\(i)/text"
            z.append(.init(id: p, titel: "Diagnose", text: d.anzeigeText, belege: d.belege, feld: felder[p]))
        }
        for (i, t) in therapie.enumerated() {
            let p = "/therapie/\(i)/beschreibung"
            let anaesthesie = t.anaesthesie.map { teile(["Anästhesie", $0.art, $0.praeparat, $0.menge], " ") }
            let text = teile([teile([t.ort(fach, ohneZahn: "Zahn ?"), t.beschreibung], " "), t.material, anaesthesie, t.medikament?.text])
            z.append(.init(id: p, titel: "Therapie", text: text, belege: t.belege, feld: felder[p],
                           zahnAnnahme: annahme("/therapie/\(i)")))
        }
        for (i, a) in aufklaerung.enumerated() {
            let p = "/aufklaerung/\(i)/inhalt"
            z.append(.init(id: p, titel: "Aufklärung", text: "\(a.thema): \(a.inhalt)" + (a.patientReaktion.map { ", \($0)" } ?? ""),
                           belege: a.belege, feld: felder[p]))
            // Aufklärungsprotokoll: jeder Punkt mit eigenem Zitat
            for (liste, punkte, name) in [("risiken", a.risiken, "Risiko"), ("alternativen", a.alternativen, "Alternative"),
                                          ("kosten", a.kosten, "Kosten")] {
                for (j, punkt) in punkte.enumerated() {
                    let pp = "/aufklaerung/\(i)/\(liste)/\(j)/text"
                    z.append(.init(id: pp, titel: "Aufklärung", text: "\(name): \(punkt.text)", belege: punkt.belege, feld: felder[pp]))
                }
            }
            for (j, q) in a.fragen.enumerated() {
                let pp = "/aufklaerung/\(i)/fragen/\(j)/antwort"
                z.append(.init(id: pp, titel: "Aufklärung", text: "Frage: \(q.frage)" + (q.antwort.map { " – \($0)" } ?? ""),
                               belege: q.belege, feld: felder[pp]))
            }
            if let zu = a.zustimmung {
                z.append(.init(id: "/aufklaerung/\(i)/zustimmung", titel: "Aufklärung", text: "Entscheidung: \(zu.text)",
                               belege: zu.belege, feld: nil))
            }
        }
        if let f = folgetermin {
            z.append(.init(id: "/folgetermin/wann", titel: "Folgetermin", text: [f.wann, f.zweck].compactMap { $0 }.joined(separator: " · "),
                           belege: f.belege, feld: felder["/folgetermin/wann"]))
        }
        for (i, a) in aufgaben.enumerated() {
            let p = "/aufgaben/\(i)/text"
            z.append(.init(id: p, titel: "Aufgaben", text: "\(Aufgabe.artText(a.art)): \(a.text)" + (a.frist.map { " (\($0))" } ?? ""),
                           belege: a.belege, feld: felder[p]))
        }
        return z
    }
}
