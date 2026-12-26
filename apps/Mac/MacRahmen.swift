import ChairsideKern
import ChairsideUI
import SwiftUI

/// Bereiche der Seitenleiste (DESIGN.md, Layout Mac).
enum Bereich: String, CaseIterable, Identifiable {
    case raum
    case uebersicht, kalender, patienten, freigaben, aufgaben
    case eintraege, leistungen, lernen
    case raeume, personen, einstellungen

    var id: String { rawValue }

    var titel: String {
        switch self {
        case .raum: return "Behandlungsraum"
        case .uebersicht: return "Übersicht"
        case .kalender: return "Kalender"
        case .patienten: return "Patient:innen"
        case .freigaben: return "Freigaben"
        case .aufgaben: return "Aufgaben"
        case .eintraege: return "Einträge"
        case .leistungen: return "Leistungen"
        case .lernen: return "Lernen"
        case .raeume: return "Räume & Geräte"
        case .personen: return "Personen"
        case .einstellungen: return "Einstellungen"
        }
    }

    var symbol: String {
        switch self {
        case .raum: return "mic.circle"
        case .uebersicht: return "house"
        case .kalender: return "calendar"
        case .patienten: return "person.2"
        case .freigaben: return "checkmark.seal"
        case .aufgaben: return "checklist"
        case .eintraege: return "doc.text"
        case .leistungen: return "list.bullet.rectangle"
        case .lernen: return "book.closed"
        case .raeume: return "ipad.and.iphone"
        case .personen: return "person.crop.circle"
        case .einstellungen: return "gearshape"
        }
    }

    struct Gruppe: Identifiable {
        let titel: String
        let bereiche: [Bereich]
        var id: String { titel }
    }

    /// Am Raum-Mac (beim Koppeln einem Raum zugeordnet) steht der Behandlungsraum oben.
    /// Admin sieht keine Inhalte, nur die Verwaltung; wer nicht Admin ist, sieht die Verwaltung nicht.
    static func gruppen(raumMac: Bool, ich: Ich?) -> [Gruppe] {
        let admin = ich?.istAdmin == true
        let system = Gruppe(titel: "System", bereiche: admin ? [.raeume, .personen, .einstellungen] : [.einstellungen])
        guard ich?.siehtPatienten == true else { return [system] }
        let raum: [Bereich] = raumMac && ich?.darfBehandeln == true ? [.raum] : []
        // Einträge: wer behandelt; Leistungen: Ärzt:innen und Verwaltung; Lernen: nur Ärzt:innen (Zustimmung)
        var doku: [Bereich] = []
        if ich?.darfBehandeln == true { doku.append(.eintraege) }
        if ich?.istArzt == true || ich?.rollen.contains("verwaltung") == true { doku.append(.leistungen) }
        if ich?.istArzt == true { doku.append(.lernen) }
        let alltag = Gruppe(titel: "Praxisalltag", bereiche: raum + [.uebersicht, .kalender, .patienten, .freigaben, .aufgaben])
        return doku.isEmpty ? [alltag, system] : [alltag, Gruppe(titel: "Dokumentation", bereiche: doku), system]
    }
}

/// Seitenleiste links, Inhaltsfläche rechts (weiß, 14 pt Radius, auf Grau).
struct MacRahmen: View {
    @Environment(AppZustand.self) private var zustand
    @State private var bereich: Bereich = .freigaben
    @State private var freigaben: FreigabenModell?
    @State private var raum: RaumModell?
    @State private var aufgaben: AufgabenModell?
    @State private var kalender: KalenderModell?
    @State private var patienten: PatientenModell?
    @State private var verwaltung: VerwaltungModell?
    @State private var stamm: Stammdaten?
    @State private var uebersicht: KalenderModell?
    @State private var eintraege: EintraegeModell?
    @State private var leistungen: LeistungenModell?
    @State private var lernen: LernenModell?

    var body: some View {
        HStack(spacing: 0) {
            Seitenleiste(bereich: $bereich, offeneFreigaben: freigaben?.zaehler.offen ?? 0,
                         offeneAufgaben: aufgaben?.offen.count ?? 0)
                .frame(width: 252)
            ZStack(alignment: .topLeading) {
                inhalt.id(bereich).transition(.einblenden)
            }
                .animation(Bewegung.mittel, value: bereich)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                .background(RoundedRectangle(cornerRadius: Radius.inhalt).fill(Farbe.flaeche))
                .overlay(RoundedRectangle(cornerRadius: Radius.inhalt).strokeBorder(Farbe.linie))
                .padding(.vertical, 12)
                .padding(.trailing, 12)
        }
        .focusedSceneValue(\.bereichWahl, $bereich)
        .focusedSceneValue(\.bereiche, bereiche)
        .environment(\.testmodus, stamm?.testmodus ?? false)
        .environment(\.fach, stamm?.fach ?? .zahnmedizin)
        .onChange(of: zustand.ich) { _, neu in
            if let neu { raum?.ich = neu }
        }
        .task {
            guard let api = zustand.api, let ich = zustand.ich else { return }
            let stamm = Stammdaten(api: api)
            self.stamm = stamm
            if ich.siehtPatienten {
                kalender = KalenderModell(api: api, ich: ich, stamm: stamm)
                patienten = PatientenModell(api: api, ich: ich, stamm: stamm)
                uebersicht = KalenderModell(api: api, ich: ich, stamm: stamm)
                bereich = .uebersicht
            }
            if ich.darfBehandeln { eintraege = EintraegeModell(api: api, ich: ich, stamm: stamm) }
            if ich.istArzt || ich.rollen.contains("verwaltung") { leistungen = LeistungenModell(api: api) }
            if ich.istArzt { lernen = LernenModell(api: api) }
            // Testmodus-Knöpfe (Beispielgespräch, Golden Set) brauchen den Stand vom Server
            Task { try? await stamm.laden() }
            if ich.istAdmin {
                verwaltung = VerwaltungModell(api: api, stamm: stamm, eigeneAdresse: zustand.kopplung?.server)
                // Admin sieht keine Behandlungen: gleich in die Verwaltung
                if !ich.siehtPatienten { bereich = .raeume }
            }
            // Raum-Mac: eigener Ablauf für den Behandlungsraum (Tagesplan, Aufnahme, Prüfen)
            if ich.darfBehandeln, let raumId = zustand.kopplung?.raumId {
                raum = RaumModell(api: api, ich: ich, raumId: raumId, praxis: zustand.praxis)
                bereich = .raum
            }
        }
        .task {
            // Liste aktuell halten (Zähler in der Seitenleiste): bei jedem Ereignis vom Server, sonst
            // als Sicherheitsnetz jede Minute (ohne WebSocket alle 5 s).
            guard let api = zustand.api, let ich = zustand.ich, ich.siehtPatienten else { return }
            let modell = FreigabenModell(api: api, ich: ich)
            modell.praxis = zustand.praxis
            freigaben = modell
            while !Task.isCancelled {
                await modell.laden()
                await zustand.warteAufAenderung(sonst: .seconds(5))
            }
        }
        .task {
            // Aufgaben (Zähler in der Seitenleiste); Admin sieht keine Inhalte
            guard let api = zustand.api, let ich = zustand.ich, ich.siehtAufgaben else { return }
            let modell = AufgabenModell(api: api)
            aufgaben = modell
            while !Task.isCancelled {
                await modell.laden()
                await zustand.warteAufAenderung(sonst: .seconds(10))
            }
        }
    }

    private var bereiche: [Bereich] {
        Bereich.gruppen(raumMac: zustand.kopplung?.raumId != nil, ich: zustand.ich).flatMap(\.bereiche)
    }

    @ViewBuilder private var inhalt: some View {
        switch bereich {
        case .freigaben:
            if let freigaben { FreigabenAnsicht(modell: freigaben) } else { ProgressView() }
        case .aufgaben:
            if let aufgaben { AufgabenAnsicht(modell: aufgaben) } else { Platzhalter(bereich: .aufgaben) }
        case .einstellungen:
            EinstellungenAnsicht()
        case .raum:
            if let raum { RaumAnsicht(raum: raum) } else { ProgressView() }
        case .kalender:
            if let kalender {
                KalenderAnsicht(modell: kalender, oeffneAkte: { pid in
                    patienten?.auswahl = pid
                    bereich = .patienten
                })
            } else { Platzhalter(bereich: .kalender) }
        case .patienten:
            if let patienten { PatientenAnsicht(modell: patienten) } else { Platzhalter(bereich: .patienten) }
        case .raeume:
            if let verwaltung { RaeumeGeraeteAnsicht(modell: verwaltung) } else { Platzhalter(bereich: .raeume) }
        case .personen:
            if let verwaltung { PersonenAnsicht(modell: verwaltung) } else { Platzhalter(bereich: .personen) }
        case .uebersicht:
            if let uebersicht, let ich = zustand.ich {
                UebersichtAnsicht(kalender: uebersicht, freigaben: freigaben, aufgaben: aufgaben, ich: ich,
                                  gehe: { bereich = $0 })
            } else { Platzhalter(bereich: .uebersicht) }
        case .eintraege:
            if let eintraege { EintraegeAnsicht(modell: eintraege) } else { Platzhalter(bereich: .eintraege) }
        case .leistungen:
            if let leistungen { LeistungenAnsicht(modell: leistungen) } else { Platzhalter(bereich: .leistungen) }
        case .lernen:
            if let lernen { LernenAnsicht(modell: lernen) } else { Platzhalter(bereich: .lernen) }
        }
    }
}

private struct Seitenleiste: View {
    @Binding var bereich: Bereich
    let offeneFreigaben: Int
    let offeneAufgaben: Int
    @Environment(AppZustand.self) private var zustand
    @Environment(\.praxis) private var praxis
    @Environment(\.fach) private var fach

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            // Praxis (später: Umschalter, wenn ein Server mehrere Ordinationen führt)
            HStack(spacing: 10) {
                PraxisLogo(groesse: 32)
                VStack(alignment: .leading, spacing: 1) {
                    Text(praxis.name).font(.callout.weight(.semibold)).lineLimit(2)
                    if !praxis.ort.isEmpty {
                        Text(praxis.ort).font(.caption).foregroundStyle(Farbe.textGedaempft)
                    }
                }
                Spacer(minLength: 0)
            }
            .padding(12)
            .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
            .padding(.top, 36)
            .padding(.bottom, 20)

            ScrollView {
                VStack(alignment: .leading, spacing: 2) {
                    ForEach(Bereich.gruppen(raumMac: zustand.kopplung?.raumId != nil, ich: zustand.ich)) { gruppe in
                        Text(gruppe.titel.uppercased())
                            .font(.system(size: 11.5, weight: .semibold))
                            .tracking(0.6)
                            .foregroundStyle(Farbe.textBlass)
                            .padding(.horizontal, 10)
                            .padding(.top, 14)
                            .padding(.bottom, 6)
                        ForEach(gruppe.bereiche) { b in eintrag(b) }
                    }
                }
            }

            Spacer(minLength: 0)
            Divider()
            angemeldet
                .padding(.vertical, 12)
        }
        .padding(.horizontal, 14)
    }

    private func zaehler(_ b: Bereich) -> Int? {
        switch b {
        case .freigaben: return offeneFreigaben
        case .aufgaben: return offeneAufgaben
        default: return nil
        }
    }

    private func eintrag(_ b: Bereich) -> some View {
        let aktiv = bereich == b
        return Button {
            bereich = b
        } label: {
            HStack(spacing: 10) {
                Image(systemName: b.symbol)
                    .frame(width: 20)
                    .foregroundStyle(aktiv ? praxis.farben.basis : Farbe.textGedaempft)
                Text(b.titel)
                    .font(.body.weight(aktiv ? .semibold : .regular))
                Spacer()
                if let n = zaehler(b), n > 0 {
                    Text("\(n)")
                        .font(.caption.weight(.semibold))
                        .monospacedDigit()
                        .foregroundStyle(.white)
                        .padding(.horizontal, 7)
                        .padding(.vertical, 2)
                        .background(Capsule().fill(praxis.farben.basis))
                }
            }
            .padding(.horizontal, 10)
            .frame(height: 36)
            .background(RoundedRectangle(cornerRadius: Radius.steuerelement)
                .fill(aktiv ? Farbe.flaeche : .clear)
                .shadow(color: .black.opacity(aktiv ? 0.05 : 0), radius: 2, y: 1))
        }
        .buttonStyle(ZeilenStil(radius: Radius.steuerelement, farbe: Farbe.linie.opacity(0.6)))
        .accessibilityAddTraits(aktiv ? .isSelected : [])
    }

    @ViewBuilder private var angemeldet: some View {
        if let ich = zustand.ich {
            Menu {
                Button("Abmelden") { Task { await zustand.abmelden() } }
            } label: {
                HStack(spacing: 10) {
                    Avatar(ich.anzeigename, groesse: 34)
                    VStack(alignment: .leading, spacing: 1) {
                        Text(ich.anzeigename).font(.callout.weight(.semibold))
                        Text(ich.rollenText(fach)).font(.caption).foregroundStyle(Farbe.textGedaempft)
                    }
                    Spacer()
                    Image(systemName: "chevron.up.chevron.down").font(.caption).foregroundStyle(Farbe.textBlass)
                }
                .contentShape(Rectangle())
            }
            .menuStyle(.borderlessButton)
            .menuIndicator(.hidden)
        }
    }
}

/// Kopf einer Seite: Brotkrumen, Titel mit Symbolkachel, Untertitel.
struct Seitenkopf<Aktionen: View>: View {
    let bereich: Bereich
    let untertitel: String
    var zusatz: String?
    @ViewBuilder var aktionen: Aktionen
    @Environment(\.praxis) private var praxis

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack(spacing: 8) {
                Image(systemName: "house").foregroundStyle(Farbe.textGedaempft)
                Text("/").foregroundStyle(Farbe.textBlass)
                Text(bereich.titel).foregroundStyle(zusatz == nil ? praxis.farben.basis : Farbe.textGedaempft)
                if let zusatz {
                    Text("/").foregroundStyle(Farbe.textBlass)
                    Text(zusatz).foregroundStyle(praxis.farben.basis)
                }
                Spacer()
                aktionen
            }
            .font(.callout)

            HStack(spacing: 14) {
                Image(systemName: bereich.symbol)
                    .font(.system(size: 20, weight: .medium))
                    .foregroundStyle(.white)
                    .frame(width: 46, height: 46)
                    .background(RoundedRectangle(cornerRadius: 10).fill(praxis.farben.basis))
                VStack(alignment: .leading, spacing: 3) {
                    Text(bereich.titel).font(.system(size: 24, weight: .semibold))
                    Text(untertitel).foregroundStyle(Farbe.textGedaempft)
                }
            }
        }
    }
}

private struct Platzhalter: View {
    let bereich: Bereich

    var body: some View {
        VStack(alignment: .leading, spacing: 24) {
            Seitenkopf(bereich: bereich, untertitel: "Für deine Rolle nicht freigeschaltet.") { EmptyView() }
            ContentUnavailableView(bereich.titel, systemImage: bereich.symbol,
                                   description: Text("Diesen Bereich sehen nur bestimmte Rollen."))
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .padding(28)
    }
}

// MARK: - Menü „Gehe zu“ (⌘1 … ⌘9)

private struct BereichWahlSchluessel: FocusedValueKey { typealias Value = Binding<Bereich> }
private struct BereicheSchluessel: FocusedValueKey { typealias Value = [Bereich] }

extension FocusedValues {
    var bereichWahl: Binding<Bereich>? {
        get { self[BereichWahlSchluessel.self] }
        set { self[BereichWahlSchluessel.self] = newValue }
    }

    var bereiche: [Bereich]? {
        get { self[BereicheSchluessel.self] }
        set { self[BereicheSchluessel.self] = newValue }
    }
}

/// Alle Bereiche der angemeldeten Person im Menü, in der Reihenfolge der Seitenleiste.
struct GeheZuBefehle: Commands {
    @FocusedValue(\.bereichWahl) private var wahl
    @FocusedValue(\.bereiche) private var bereiche

    var body: some Commands {
        CommandMenu("Gehe zu") {
            ForEach(Array((bereiche ?? []).prefix(9).enumerated()), id: \.element) { i, b in
                Button(b.titel) { wahl?.wrappedValue = b }
                    .keyboardShortcut(KeyEquivalent(Character("\(i + 1)")), modifiers: .command)
            }
        }
    }
}
