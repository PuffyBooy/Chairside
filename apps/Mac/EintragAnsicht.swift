import AppKit
import AVFoundation
import ChairsideKern
import ChairsideUI
import SwiftUI

/// Rechte Seite von „Freigaben“: Rückfragen oben, Felder mit Zitat, unten die Freigabe.
struct EintragAnsicht: View {
    @Bindable var modell: FreigabenModell
    @Environment(\.praxis) private var praxis
    @State private var nachhoeren = Nachhoeren()
    @State private var pinFreigabe = false
    @State private var kopiert = false

    private var d: FreigabenModell.Detail? { modell.detail }

    var body: some View {
        if let d {
            VStack(spacing: 0) {
                kopf(d)
                Divider()
                ScrollView {
                    VStack(alignment: .leading, spacing: 16) {
                        hinweise(d)
                        ForEach(d.rueckfragen.filter { !$0.beantwortet }) { r in
                            RueckfrageBlock(rueckfrage: r, darfAntworten: modell.istEigene(d.behandlung) && d.behandlung.zustand.aenderbar,
                                            behandler: modell.behandler(fuer: d.behandlung), modell: modell, nachhoeren: nachhoeren)
                        }
                        if let e = d.entwurf {
                            felder(e, behandlung: d.behandlung)
                        }
                        if d.behandlung.zustand.wartetAufEinfuegen || d.behandlung.zustand.erledigt, let k = d.kartei {
                            karteiVorschau(k)
                        }
                        let beantwortet = d.rueckfragen.filter(\.beantwortet)
                        if !beantwortet.isEmpty {
                            DisclosureGroup("Beantwortete Rückfragen (\(beantwortet.count))") {
                                VStack(alignment: .leading, spacing: 8) {
                                    ForEach(beantwortet) { r in
                                        HStack(alignment: .firstTextBaseline) {
                                            Text(r.frage)
                                            Spacer()
                                            Text(antwortText(r)).foregroundStyle(Farbe.textGedaempft)
                                        }
                                        .font(.callout)
                                    }
                                }
                                .padding(.top, 8)
                            }
                            .foregroundStyle(Farbe.textGedaempft)
                        }
                    }
                    .padding(24)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                Divider()
                fuss(d)
            }
            .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
            .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
            .clipShape(RoundedRectangle(cornerRadius: Radius.karte))
            .sheet(isPresented: $pinFreigabe) {
                PINFreigabe(name: modell.name(fuer: d.behandlung)) { pin in
                    Task { await modell.freigeben(pin: pin) }
                }
            }
            .onChange(of: d.behandlung.id) { _, _ in
                kopiert = false
                nachhoeren.stopp()
            }
        }
    }

    // MARK: Kopf

    private func kopf(_ d: FreigabenModell.Detail) -> some View {
        let b = d.behandlung
        let zeit = Zeit.lies(b.statusSeit).map { "\(Zeit.datum($0)), \(Zeit.uhrzeit($0))" }
        let zeile = [zeit, Zeit.minuten(ms: b.dauerMs), praxis.raumname(modell.raum(fuer: b)), modell.behandler(fuer: b)]
            .compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
        return HStack(alignment: .center) {
            VStack(alignment: .leading, spacing: 4) {
                Text(modell.name(fuer: b)).font(.title3.weight(.semibold))
                Text(zeile).foregroundStyle(Farbe.textGedaempft)
            }
            Spacer()
            StatusBadge(status: b.zustand, offeneRueckfragen: b.offeneRueckfragen, gross: true)
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 18)
    }

    @ViewBuilder private func hinweise(_ d: FreigabenModell.Detail) -> some View {
        let b = d.behandlung
        if b.zustand.inArbeit {
            HStack(spacing: 10) {
                ProgressView().controlSize(.small)
                Text("Der Entwurf wird erstellt. Das dauert meist unter einer Minute.")
            }
            .foregroundStyle(Farbe.textGedaempft)
        }
        if let asr = b.asrFehler {
            infoBlock("Spracherkennung hängt (\(asr)). Der Server versucht es weiter.", art: .offen)
        }
        if b.inhalteGeloescht {
            infoBlock("Die Inhalte dieser Behandlung sind gelöscht (Löschfrist).", art: .neutral)
        }
        if let h = d.entwurf?.hinweis ?? b.hinweis {
            infoBlock(h, art: .info)
        }
    }

    private func infoBlock(_ text: String, art: BadgeArt) -> some View {
        Text(text)
            .foregroundStyle(art.vordergrund)
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(art.hintergrund))
    }

    // MARK: Felder

    private struct Zeile: Identifiable {
        let id = UUID()
        let text: String
        let belege: [Beleg]
    }

    private func zahn(_ fdi: String?, _ flaechen: [String]) -> String {
        [fdi ?? "Zahn ?", flaechen.joined()].filter { !$0.isEmpty }.joined(separator: " ")
    }

    private func felder(_ e: Entwurf, behandlung: Behandlung) -> some View {
        let i = e.inhalt
        var reihen: [(String, [Zeile])] = []
        if let a = i.anlass { reihen.append(("Anlass", [Zeile(text: a.text, belege: a.belege)])) }
        if !i.anamneseAenderungen.isEmpty {
            reihen.append(("Anamnese", i.anamneseAenderungen.map { Zeile(text: $0.text, belege: $0.belege) }))
        }
        if !i.befunde.isEmpty {
            reihen.append(("Befund", i.befunde.map { Zeile(text: "\(zahn($0.zahnFdi, $0.flaechen)) · \($0.beschreibung)", belege: $0.belege) }))
        }
        if !i.therapie.isEmpty {
            reihen.append(("Therapie", i.therapie.map { t in
                var teile = ["\(zahn(t.zahnFdi, t.flaechen)) \(t.beschreibung)"]
                if let m = t.material { teile.append(m) }
                if let an = t.anaesthesie {
                    teile.append((["Anästhesie"] + [an.art, an.praeparat, an.menge].compactMap { $0 }).joined(separator: " "))
                }
                return Zeile(text: teile.joined(separator: " · "), belege: t.belege)
            }))
        }
        if !i.aufklaerung.isEmpty {
            reihen.append(("Aufklärung", i.aufklaerung.map { a in
                Zeile(text: "\(a.thema): \(a.inhalt)" + (a.patientReaktion.map { ", \($0)" } ?? ""), belege: a.belege)
            }))
        }
        if let f = i.folgetermin {
            reihen.append(("Folgetermin", [Zeile(text: [f.wann, f.zweck].compactMap { $0 }.joined(separator: " · "), belege: f.belege)]))
        }

        return VStack(alignment: .leading, spacing: 0) {
            ForEach(Array(reihen.enumerated()), id: \.offset) { _, reihe in
                feldReihe(reihe.0) {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(reihe.1) { z in
                            VStack(alignment: .leading, spacing: 3) {
                                Text(z.text)
                                ForEach(Array(z.belege.enumerated()), id: \.offset) { _, beleg in
                                    zitatZeile(beleg.zitat, zeit: nil, abschnitt: beleg.abschnitt)
                                }
                            }
                        }
                    }
                }
            }
            feldReihe("Leistungen") { leistungen(e, behandlung: behandlung) }
        }
    }

    private func feldReihe<Inhalt: View>(_ titel: String, @ViewBuilder inhalt: () -> Inhalt) -> some View {
        VStack(spacing: 0) {
            HStack(alignment: .firstTextBaseline, spacing: 16) {
                Text(titel).foregroundStyle(Farbe.textGedaempft).frame(width: 130, alignment: .leading)
                inhalt().frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(.vertical, 12)
            Divider().overlay(Farbe.linieFein)
        }
    }

    private func zitatZeile(_ zitat: String, zeit: String?, abschnitt: String) -> some View {
        HStack(spacing: 6) {
            Text("„\(zitat)“" + (zeit.map { " · bei \($0)" } ?? ""))
                .italic()
                .foregroundStyle(Farbe.textGedaempft)
            if modell.nachhoerenMoeglich {
                NachhoerKnopf(abschnitt: abschnitt, nachhoeren: nachhoeren, modell: modell)
            }
        }
        .font(.callout)
    }

    private func leistungen(_ e: Entwurf, behandlung: Behandlung) -> some View {
        let darf = modell.istEigene(behandlung) && behandlung.zustand.aenderbar
        return VStack(alignment: .leading, spacing: 6) {
            if e.leistungen.isEmpty {
                Text("Keine").foregroundStyle(Farbe.textGedaempft)
            }
            ForEach(e.leistungen) { l in
                HStack(spacing: 8) {
                    Text([l.position, l.anzahl > 1 ? "\(l.anzahl)×" : nil, l.zahnFdi].compactMap { $0 }.joined(separator: " · "))
                        .monospacedDigit()
                        .strikethrough(l.gestrichen)
                        .foregroundStyle(l.gestrichen ? Farbe.textBlass : Farbe.text)
                    if l.regelId != nil { StatusBadge("nach Regel", art: .neutral) }
                    Spacer()
                    if darf {
                        Button(l.gestrichen ? "Wieder aufnehmen" : "Streichen") {
                            Task { await modell.leistungUmschalten(l) }
                        }
                        .buttonStyle(.link)
                        .disabled(modell.aktionLaeuft)
                    }
                }
            }
        }
    }

    private func karteiVorschau(_ k: KarteiText) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Kartei-Text").font(.headline)
            Text(k.text)
                .font(.callout.monospaced())
                .textSelection(.enabled)
                .padding(12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(Farbe.tabellenkopf))
                .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).strokeBorder(Farbe.linie))
        }
    }

    private func antwortText(_ r: Rueckfrage) -> String {
        switch r.antwortArt {
        case "nicht_dokumentieren": return "Nicht dokumentiert"
        case "bestaetigt": return "Bestätigt"
        default: return r.antwort ?? "Beantwortet"
        }
    }

    // MARK: Fuß

    @ViewBuilder private func fuss(_ d: FreigabenModell.Detail) -> some View {
        let b = d.behandlung
        let eigene = modell.istEigene(b)
        HStack(spacing: 12) {
            switch b.zustand {
            case .rueckfragen:
                Text(b.offeneRueckfragen == 1 ? "Freigabe möglich, sobald die Rückfrage beantwortet ist."
                    : "Freigabe möglich, sobald alle Rückfragen beantwortet sind.")
                    .foregroundStyle(Farbe.textGedaempft)
                Spacer()
                freigabeKnopf(aktiv: false)
            case .bereit where eigene:
                Text("Alles beantwortet. Mit der Freigabe unterschreibst du diesen Stand.").foregroundStyle(Farbe.textGedaempft)
                Spacer()
                if modell.touchID != nil {
                    Button("Mit PIN") { pinFreigabe = true }.buttonStyle(SekundaerKnopfStil())
                }
                freigabeKnopf(aktiv: !modell.aktionLaeuft)
            case .bereit:
                Text("Nur \(modell.behandler(fuer: b).ifEmpty("die behandelnde Ärztin / der behandelnde Arzt")) kann freigeben.")
                    .foregroundStyle(Farbe.textGedaempft)
                Spacer()
            case .freigegeben, .uebergabe, .uebergabeFehler:
                Text(kopiert ? "Kopiert. In die Ordinationssoftware einfügen, dann bestätigen."
                    : "Freigegeben. Jetzt den Kartei-Text in die Ordinationssoftware einfügen.")
                    .foregroundStyle(Farbe.textGedaempft)
                Spacer()
                Button {
                    kopieren(d.kartei?.text ?? d.entwurf?.karteiText ?? "")
                } label: {
                    Label(kopiert ? "Kopiert" : "Kartei-Text kopieren", systemImage: kopiert ? "checkmark" : "doc.on.doc")
                }
                .buttonStyle(SekundaerKnopfStil())
                .keyboardShortcut("c", modifiers: [.command, .shift])
                Button("Eingefügt") { Task { await modell.eingefuegtBestaetigen() } }
                    .buttonStyle(PrimaerKnopfStil())
                    .disabled(modell.aktionLaeuft)
                    .help("Bestätigt die Übergabe. Danach wird das Audio gelöscht.")
            case .uebertragen, .abgeschlossen:
                Text("Übergeben. Das Audio ist gelöscht.").foregroundStyle(Farbe.textGedaempft)
                Spacer()
            default:
                Text("Noch nicht bereit zur Freigabe.").foregroundStyle(Farbe.textGedaempft)
                Spacer()
            }
            if modell.aktionLaeuft { ProgressView().controlSize(.small) }
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 16)
        .background(Farbe.tabellenkopf)
    }

    private func freigabeKnopf(aktiv: Bool) -> some View {
        Button {
            if modell.touchID != nil {
                Task { await modell.freigeben() }
            } else {
                pinFreigabe = true
            }
        } label: {
            Label(modell.touchID != nil ? "Mit Touch ID freigeben" : "Mit PIN freigeben",
                  systemImage: modell.touchID != nil ? "touchid" : "lock")
        }
        .buttonStyle(PrimaerKnopfStil())
        .disabled(!aktiv)
        .keyboardShortcut(.return, modifiers: [.command])
    }

    private func kopieren(_ text: String) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
        kopiert = true
    }
}

// MARK: - Rückfrage

/// Kernkomponente (DESIGN.md): gelber Block mit Frage, wörtlichem Zitat mit Zeitstempel und Antwortknöpfen.
/// Konkrete Antworten zuerst, dann „Anderer Zahn“, „Nicht dokumentieren“.
private struct RueckfrageBlock: View {
    let rueckfrage: Rueckfrage
    let darfAntworten: Bool
    let behandler: String
    let modell: FreigabenModell
    let nachhoeren: Nachhoeren

    @State private var freitext = ""
    @State private var freitextOffen = false

    private let art = BadgeArt.offen

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Label {
                Text("Rückfrage: \(rueckfrage.frage)").fontWeight(.semibold)
            } icon: {
                Image(systemName: "exclamationmark.circle")
            }
            .foregroundStyle(art.vordergrund)

            ForEach(Array(rueckfrage.zitate.enumerated()), id: \.offset) { _, z in
                HStack(spacing: 6) {
                    Text("„\(z.zitat)“" + (z.zeit.map { " · bei \($0)" } ?? ""))
                        .italic()
                    if modell.nachhoerenMoeglich {
                        NachhoerKnopf(abschnitt: z.abschnitt, nachhoeren: nachhoeren, modell: modell)
                    }
                }
                .foregroundStyle(art.vordergrund.opacity(0.9))
            }

            if darfAntworten {
                antworten
            } else {
                Text("Nur \(behandler.ifEmpty("die behandelnde Ärztin / der behandelnde Arzt")) kann Rückfragen beantworten.")
                    .font(.callout)
                    .foregroundStyle(art.vordergrund)
            }
        }
        .padding(18)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(art.hintergrund))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Color(hex: "#F0D9A8")))
    }

    @ViewBuilder private var antworten: some View {
        HStack(spacing: 8) {
            ForEach(rueckfrage.knoepfe, id: \.self) { k in
                knopf(k) { await modell.beantworten(rueckfrage, art: .vorschlag, wert: k) }
            }
            if rueckfrage.erlaubtFreitext {
                Button(rueckfrage.freitextBeschriftung) { freitextOffen.toggle() }
                    .buttonStyle(SekundaerKnopfStil())
            } else {
                knopf("Ja, stimmt so") { await modell.beantworten(rueckfrage, art: .bestaetigt) }
            }
            knopf("Nicht dokumentieren") { await modell.beantworten(rueckfrage, art: .nichtDokumentieren) }
        }
        .disabled(modell.aktionLaeuft)
        if freitextOffen {
            HStack(spacing: 8) {
                TextField(rueckfrage.typ == "zahn_unklar" ? "Zahn nach FDI, z. B. 36" : "Flächen, z. B. MOD", text: $freitext)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 220)
                    .onSubmit { senden() }
                Button("Übernehmen") { senden() }
                    .buttonStyle(PrimaerKnopfStil())
                    .disabled(freitext.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }
    }

    private func knopf(_ titel: String, aktion: @escaping () async -> Void) -> some View {
        Button(titel) { Task { await aktion() } }
            .buttonStyle(SekundaerKnopfStil())
    }

    private func senden() {
        let wert = freitext.trimmingCharacters(in: .whitespaces)
        guard !wert.isEmpty else { return }
        Task { await modell.beantworten(rueckfrage, art: .freitext, wert: wert) }
    }
}

// MARK: - Nachhören

/// Spielt einen Abschnitt des Gesprächs ab (5 s davor, 2 s danach). Nur Ärzt:innen, steht im Audit.
@MainActor
@Observable
final class Nachhoeren {
    private(set) var spielt: String?
    private(set) var laedt: String?
    @ObservationIgnored private var spieler: AVAudioPlayer?
    var fehler: String?

    func umschalten(_ abschnitt: String, laden: () async throws -> Data) async {
        if spielt == abschnitt {
            stopp()
            return
        }
        stopp()
        laedt = abschnitt
        defer { laedt = nil }
        do {
            let daten = try await laden()
            let s = try AVAudioPlayer(data: daten)
            s.play()
            spieler = s
            spielt = abschnitt
            let dauer = s.duration
            Task { [weak self] in
                try? await Task.sleep(for: .seconds(dauer + 0.2))
                if self?.spielt == abschnitt { self?.stopp() }
            }
        } catch {
            fehler = error.localizedDescription
        }
    }

    func stopp() {
        spieler?.stop()
        spieler = nil
        spielt = nil
    }
}

private struct NachhoerKnopf: View {
    let abschnitt: String
    let nachhoeren: Nachhoeren
    let modell: FreigabenModell

    var body: some View {
        Button {
            Task { await nachhoeren.umschalten(abschnitt) { try await modell.audio(abschnitt: abschnitt) } }
        } label: {
            if nachhoeren.laedt == abschnitt {
                ProgressView().controlSize(.mini)
            } else {
                Image(systemName: nachhoeren.spielt == abschnitt ? "stop.circle" : "play.circle")
            }
        }
        .buttonStyle(.plain)
        .help("Diese Stelle anhören")
        .accessibilityLabel(nachhoeren.spielt == abschnitt ? "Anhören beenden" : "Diese Stelle anhören")
    }
}

// MARK: - PIN

private struct PINFreigabe: View {
    let name: String
    let freigeben: (String) -> Void
    @State private var pin = ""
    @Environment(\.dismiss) private var schliessen

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Eintrag für \(name) freigeben").font(.title3.weight(.semibold))
            Text("Mit deiner PIN unterschreibst du genau diesen Stand des Eintrags.")
                .foregroundStyle(Farbe.textGedaempft)
            SecureField("PIN", text: $pin)
                .textFieldStyle(.roundedBorder)
                .font(.title3.monospacedDigit())
                .onSubmit(senden)
            HStack {
                Spacer()
                Button("Abbrechen") { schliessen() }.buttonStyle(SekundaerKnopfStil())
                Button("Freigeben", action: senden)
                    .buttonStyle(PrimaerKnopfStil())
                    .keyboardShortcut(.defaultAction)
                    .disabled(pin.isEmpty)
            }
        }
        .padding(24)
        .frame(width: 420)
    }

    private func senden() {
        guard !pin.isEmpty else { return }
        freigeben(pin)
        schliessen()
    }
}
