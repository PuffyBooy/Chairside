import ChairsideKern
import ChairsideUI
import Foundation
import Observation

/// Daten und Aktionen für „Freigaben“: offene Einträge links, der gewählte Eintrag rechts.
///
/// Regeln (Server erzwingt sie, die App zeigt sie nur an):
/// - Nur die behandelnde Ärztin / der behandelnde Arzt beantwortet Rückfragen und gibt frei. Keine Vertretung.
/// - Assistenz sieht den Entwurf, aber kein Transkript, und kann nach der Freigabe kopieren und „eingefügt“ bestätigen.
@MainActor
@Observable
final class FreigabenModell {
    enum Filter: String, CaseIterable, Identifiable {
        case offen, rueckfrage, heuteFreigegeben
        var id: String { rawValue }
        var titel: String {
            switch self {
            case .offen: return "Offen"
            case .rueckfrage: return "Mit Rückfrage"
            case .heuteFreigegeben: return "Heute freigegeben"
            }
        }
    }

    struct Detail {
        var behandlung: Behandlung
        var entwurf: Entwurf?
        var rueckfragen: [Rueckfrage] = []
        var kartei: KarteiText?
    }

    let api: ApiClient
    let ich: Ich

    private(set) var behandlungen: [Behandlung] = []
    private(set) var patienten: [String: Patient] = [:]
    private(set) var raeume: [String: Raum] = [:]
    private(set) var benutzer: [String: Benutzer] = [:]
    private(set) var detail: Detail?
    private(set) var laedt = false
    private(set) var aktionLaeuft = false
    var filter: Filter = .offen
    var suche = ""
    var auswahl: String? {
        didSet { if oldValue != auswahl { Task { await detailLaden() } } }
    }

    var fehler: String?

    init(api: ApiClient, ich: Ich) {
        self.api = api
        self.ich = ich
    }

    // MARK: Ableitungen

    private func passt(_ b: Behandlung, _ f: Filter) -> Bool {
        let z = b.zustand
        switch f {
        case .offen: return z.inArbeit || z.aenderbar || z.wartetAufEinfuegen
        case .rueckfrage: return z == .rueckfragen
        case .heuteFreigegeben:
            return (z.erledigt || z.wartetAufEinfuegen) && Zeit.lies(b.statusSeit).map { Zeit.istHeute($0) } == true
        }
    }

    var gefiltert: [Behandlung] {
        let s = suche.trimmingCharacters(in: .whitespaces).lowercased()
        return behandlungen
            .filter { passt($0, filter) }
            .filter { s.isEmpty || name(fuer: $0).lowercased().contains(s) }
    }

    var zaehler: (offen: Int, rueckfrage: Int, heute: Int) {
        (behandlungen.filter { passt($0, .offen) }.count,
         behandlungen.filter { passt($0, .rueckfrage) }.count,
         behandlungen.filter { passt($0, .heuteFreigegeben) }.count)
    }

    func anzahl(_ f: Filter) -> Int {
        switch f {
        case .offen: return zaehler.offen
        case .rueckfrage: return zaehler.rueckfrage
        case .heuteFreigegeben: return zaehler.heute
        }
    }

    func name(fuer b: Behandlung) -> String { patienten[b.patientId]?.name ?? "…" }
    func raum(fuer b: Behandlung) -> Raum? { raeume[b.raumId] }
    func behandler(fuer b: Behandlung) -> String { benutzer[b.behandlerId]?.anzeigename ?? "" }

    /// Darf die angemeldete Person diesen Eintrag freigeben und Rückfragen beantworten?
    func istEigene(_ b: Behandlung) -> Bool { ich.istArzt && b.behandlerId == ich.benutzerId }

    var touchID: TouchIDSchluessel? {
        ich.geraetTyp == "mac" ? TouchIDSchluessel.laden(kuerzel: ich.kuerzel) : nil
    }

    // MARK: Laden

    /// Lädt die Liste. Wird alle paar Sekunden aufgerufen, solange die Ansicht offen ist.
    func laden() async {
        laedt = true
        defer { laedt = false }
        do {
            if raeume.isEmpty {
                raeume = Dictionary(uniqueKeysWithValues: try await api.raeume().map { ($0.id, $0) })
            }
            if benutzer.isEmpty {
                benutzer = Dictionary(uniqueKeysWithValues: try await api.benutzer().map { ($0.id, $0) })
            }
            let neu = try await api.behandlungen(behandler: ich.istArzt ? ich.benutzerId : nil)
            for pid in Set(neu.map(\.patientId)) where patienten[pid] == nil {
                if let p = try? await api.patient(pid) { patienten[pid] = p }
            }
            behandlungen = neu
            fehler = nil
            if auswahl == nil || !gefiltert.contains(where: { $0.id == auswahl }) {
                auswahl = gefiltert.first?.id
            } else if let d = detail, let aktuell = neu.first(where: { $0.id == d.behandlung.id }),
                      aktuell.version != d.behandlung.version {
                await detailLaden()
            }
        } catch {
            fehler = error.localizedDescription
        }
    }

    func detailLaden() async {
        guard let id = auswahl else {
            detail = nil
            return
        }
        do {
            let b = try await api.behandlung(id)
            var d = Detail(behandlung: b)
            if !b.inhalteGeloescht, !b.zustand.inArbeit, b.zustand != .aufnahme, b.zustand != .angelegt, b.zustand != .abgebrochen {
                d.entwurf = try? await api.entwurf(id)
                d.rueckfragen = (try? await api.rueckfragen(id)) ?? []
                if b.zustand.wartetAufEinfuegen || b.zustand.erledigt {
                    d.kartei = try? await api.karteiText(id)
                }
            }
            guard auswahl == id else { return }
            detail = d
            fehler = nil
        } catch {
            fehler = error.localizedDescription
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
            await detailLaden()
        } catch {
            fehler = error.localizedDescription
        }
    }

    func beantworten(_ r: Rueckfrage, art: AntwortArt, wert: String? = nil) async {
        guard let d = detail else { return }
        await aktion {
            let e = try await api.beantworten(behandlung: d.behandlung.id, rueckfrage: r.id, art: art, wert: wert)
            detail?.rueckfragen = e.rueckfragen
            detail?.behandlung = e.status
            detail?.entwurf = try? await api.entwurf(d.behandlung.id)
            ersetze(e.status)
        }
    }

    func leistungUmschalten(_ l: Leistung) async {
        guard let d = detail else { return }
        await aktion {
            detail?.entwurf = try await api.leistungSetzen(behandlung: d.behandlung.id, leistung: l.id,
                                                          status: l.gestrichen ? "vorgeschlagen" : "gestrichen")
        }
    }

    /// Freigabe mit Touch ID (wenn eingerichtet) oder PIN. Der Server prüft Hash, Version und Signatur.
    func freigeben(pin: String? = nil) async {
        guard let d = detail else { return }
        await aktion {
            let c = try await api.freigabeChallenge(d.behandlung.id)
            let ergebnis: FreigabeErgebnis
            if let pin {
                ergebnis = try await api.freigebenPIN(d.behandlung.id, challenge: c, pin: pin)
            } else if let touchID {
                ergebnis = try await api.freigebenTouchID(d.behandlung.id, challenge: c,
                                                          schluessel: touchID.mitGrund("Eintrag für \(name(fuer: d.behandlung)) freigeben"))
            } else {
                throw ApiFehler(status: 0, code: "pin_noetig", titel: "Bitte PIN eingeben.")
            }
            ersetze(ergebnis.status)
            await detailLaden()
        }
    }

    /// Nach dem Einfügen in die Ordinationssoftware. Der Server löscht danach sofort das Audio.
    func eingefuegtBestaetigen() async {
        guard let d = detail else { return }
        await aktion {
            let b = try await api.uebergabeBestaetigen(d.behandlung.id)
            ersetze(b)
            await detailLaden()
        }
    }

    /// Darf die angemeldete Person nachhören? Nur Ärzt:innen, solange das Audio noch da ist.
    var nachhoerenMoeglich: Bool { ich.istArzt && detail?.behandlung.audioGeloescht == false }

    func audio(abschnitt: String) async throws -> Data {
        guard let d = detail else { throw ApiFehler(status: 0, code: "keine_auswahl", titel: "Kein Eintrag gewählt") }
        return try await api.abschnittAudio(behandlung: d.behandlung.id, abschnitt: abschnitt)
    }

    private func ersetze(_ b: Behandlung) {
        if let i = behandlungen.firstIndex(where: { $0.id == b.id }) { behandlungen[i] = b }
    }
}
