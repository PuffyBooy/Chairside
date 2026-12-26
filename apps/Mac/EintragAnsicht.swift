import AppKit
import ChairsideKern
import ChairsideUI
import SwiftUI

/// Ein Eintrag zum Prüfen: Rückfragen oben, Felder mit Zitat, unten die Freigabe.
/// Wird in „Freigaben“ (Zentrale) und am Raum-Mac direkt nach der Aufnahme verwendet.
struct EintragAnsicht: View {
    let eintrag: EintragModell
    @State private var nachhoeren = Nachhoeren()
    @State private var pinFreigabe = false
    @State private var kopiert = false
    @State private var briefKopiert = false
    @State private var bearbeitet: BearbeitbaresFeld?
    @State private var golden = false
    @State private var goldenOrdner: String?
    @Environment(\.testmodus) private var testmodus

    var body: some View {
        VStack(spacing: 0) {
            kopf
            Divider()
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    hinweise
                    FehlerText(eintrag.fehler ?? nachhoeren.fehler)
                    ForEach(eintrag.offeneRueckfragen) { r in
                        RueckfrageBlock(rueckfrage: r, eintrag: eintrag, nachhoeren: nachhoeren)
                            .transition(.opacity)
                    }
                    if let e = eintrag.entwurf {
                        felder(e)
                    }
                    if let z = eintrag.zustand, z.wartetAufEinfuegen || z.erledigt, eintrag.kartei != nil {
                        textVorschau("Kartei-Text", eintrag.karteiText)
                        if let brief = eintrag.arztbrief { textVorschau("Arztbrief (Entwurf)", brief) }
                    }
                    if !eintrag.beantworteteRueckfragen.isEmpty {
                        DisclosureGroup("Beantwortete Rückfragen (\(eintrag.beantworteteRueckfragen.count))") {
                            VStack(alignment: .leading, spacing: 8) {
                                ForEach(eintrag.beantworteteRueckfragen) { r in
                                    HStack(alignment: .firstTextBaseline) {
                                        Text(r.frage)
                                        Spacer()
                                        Text(r.antwortText).foregroundStyle(Farbe.textGedaempft)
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
            fuss
        }
        .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
        .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
        .clipShape(RoundedRectangle(cornerRadius: Radius.karte))
        .sheet(isPresented: $golden) {
            GoldenBlatt(eintrag: eintrag) { goldenOrdner = $0 }
        }
        .sheet(isPresented: $pinFreigabe) {
            PINFreigabe(name: eintrag.kontext.patientName) { pin in
                Task { await eintrag.freigeben(pin: pin) }
            }
        }
        .sheet(item: $bearbeitet) { feld in
            TextBearbeiten(feld: feld) { neu in
                Task { await eintrag.bearbeiten(feld, neuerText: neu) }
            }
        }
        .onChange(of: eintrag.id) { _, _ in
            kopiert = false
            briefKopiert = false
            nachhoeren.stopp()
        }
        .onDisappear { nachhoeren.stopp() }
    }

    // MARK: Kopf

    private var kopf: some View {
        let b = eintrag.behandlung
        let zeit = b.flatMap { Zeit.lies($0.statusSeit) }.map { "\(Zeit.datum($0)), \(Zeit.uhrzeit($0))" }
        let zeile = [zeit, b.flatMap { Zeit.minuten(ms: $0.dauerMs) }, eintrag.kontext.raumName, eintrag.kontext.behandlerName]
            .compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
        return HStack(alignment: .center) {
            VStack(alignment: .leading, spacing: 4) {
                Text(eintrag.kontext.patientName).font(.title3.weight(.semibold))
                Text(zeile).foregroundStyle(Farbe.textGedaempft)
            }
            Spacer()
            if let b {
                StatusBadge(status: b.zustand, offeneRueckfragen: b.offeneRueckfragen, gross: true)
            }
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 18)
    }

    @ViewBuilder private var hinweise: some View {
        if let b = eintrag.behandlung {
            if b.zustand.inArbeit || b.zustand == .aufnahme {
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
            if let h = eintrag.entwurf?.hinweis ?? b.hinweis {
                infoBlock(h, art: .info)
            }
            if eintrag.entwurf == nil, b.zustand.aenderbar, eintrag.fehler == nil {
                LadeAnzeige(true).frame(maxWidth: .infinity)
            }
        } else {
            ProgressView().frame(maxWidth: .infinity)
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

    private func felder(_ e: Entwurf) -> some View {
        let zeilen = e.inhalt.anzeige
        let titel = zeilen.reduce(into: [String]()) { if !$0.contains($1.titel) { $0.append($1.titel) } }
        return VStack(alignment: .leading, spacing: 0) {
            ForEach(titel, id: \.self) { t in
                feldReihe(t) {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(zeilen.filter { $0.titel == t }) { z in
                            VStack(alignment: .leading, spacing: 3) {
                                HStack(alignment: .firstTextBaseline) {
                                    Text(z.text)
                                    Spacer(minLength: 8)
                                    if let f = z.feld, eintrag.darfBearbeiten {
                                        Button("Bearbeiten") { bearbeitet = f }
                                            .buttonStyle(.link)
                                            .disabled(eintrag.aktionLaeuft)
                                    }
                                }
                                if let a = z.zahnAnnahme {
                                    ZahnAnnahmeHinweis(annahme: a, eintrag: eintrag)
                                }
                                ForEach(Array(z.belege.enumerated()), id: \.offset) { _, beleg in
                                    zitatZeile(beleg.zitat, zeit: nil, abschnitt: beleg.abschnitt)
                                }
                            }
                        }
                    }
                }
            }
            feldReihe("Leistungen") { leistungen(e) }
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
            if eintrag.nachhoerenMoeglich {
                NachhoerKnopf(abschnitt: abschnitt, nachhoeren: nachhoeren, eintrag: eintrag)
            }
        }
        .font(.callout)
    }

    private func leistungen(_ e: Entwurf) -> some View {
        VStack(alignment: .leading, spacing: 6) {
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
                    if eintrag.darfBearbeiten {
                        Button(l.gestrichen ? "Wieder aufnehmen" : "Streichen") {
                            Task { await eintrag.leistungUmschalten(l) }
                        }
                        .buttonStyle(.link)
                        .disabled(eintrag.aktionLaeuft)
                    }
                }
            }
        }
    }

    private func textVorschau(_ titel: String, _ text: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(titel).font(.headline)
            Text(text)
                .font(.callout.monospaced())
                .textSelection(.enabled)
                .padding(12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(RoundedRectangle(cornerRadius: Radius.steuerelement).fill(Farbe.tabellenkopf))
                .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).strokeBorder(Farbe.linie))
        }
    }

    // MARK: Fuß

    private var behandlerText: String {
        eintrag.kontext.behandlerName.ifEmpty("die behandelnde Ärztin / der behandelnde Arzt")
    }

    @ViewBuilder private var fuss: some View {
        HStack(spacing: 12) {
            switch eintrag.zustand {
            case .rueckfragen?:
                Text(eintrag.offeneRueckfragen.count == 1 ? "Freigabe möglich, sobald die Rückfrage beantwortet ist."
                    : "Freigabe möglich, sobald alle Rückfragen beantwortet sind.")
                    .foregroundStyle(Farbe.textGedaempft)
                Spacer()
                freigabeKnopf(aktiv: false)
            case .bereit? where eintrag.istEigene:
                Text("Alles beantwortet. Mit der Freigabe unterschreibst du diesen Stand.").foregroundStyle(Farbe.textGedaempft)
                Spacer()
                if eintrag.touchID != nil {
                    Button("Mit PIN") { pinFreigabe = true }.buttonStyle(SekundaerKnopfStil())
                }
                freigabeKnopf(aktiv: eintrag.darfFreigeben && !eintrag.aktionLaeuft)
            case .bereit?:
                Text("Nur \(behandlerText) kann freigeben.").foregroundStyle(Farbe.textGedaempft)
                Spacer()
            case .freigegeben?, .uebergabe?, .uebergabeFehler?:
                Text(kopiert ? "Kopiert. In die Ordinationssoftware einfügen, dann bestätigen."
                    : "Freigegeben. Jetzt den Kartei-Text in die Ordinationssoftware einfügen.")
                    .foregroundStyle(Farbe.textGedaempft)
                Spacer()
                if testmodus && eintrag.istEigene && eintrag.behandlung?.audioGeloescht == false {
                    Button {
                        golden = true
                    } label: {
                        Label(goldenOrdner == nil ? "Ins Golden Set" : "Im Golden Set", systemImage: "tray.and.arrow.down")
                    }
                    .buttonStyle(SekundaerKnopfStil())
                    .help("Nur im Testmodus: Aufnahme und Eintrag als Rollenspiel fürs Golden Set ablegen. Vor „Eingefügt“, danach ist das Audio weg.")
                }
                arztbriefKnopf
                Button {
                    kopieren(eintrag.karteiText)
                    kopiert = true
                } label: {
                    Label(kopiert ? "Kopiert" : "Kartei-Text kopieren", systemImage: kopiert ? "checkmark" : "doc.on.doc")
                }
                .buttonStyle(SekundaerKnopfStil())
                .keyboardShortcut("c", modifiers: [.command, .shift])
                Button("Eingefügt") { Task { await eintrag.eingefuegtBestaetigen() } }
                    .buttonStyle(PrimaerKnopfStil())
                    .disabled(eintrag.aktionLaeuft)
                    .help("Bestätigt die Übergabe. Danach wird das Audio gelöscht.")
            case .uebertragen?, .abgeschlossen?:
                Text("Übergeben. Das Audio ist gelöscht.").foregroundStyle(Farbe.textGedaempft)
                Spacer()
                arztbriefKnopf
            default:
                Text("Noch nicht bereit zur Freigabe.").foregroundStyle(Farbe.textGedaempft)
                Spacer()
            }
            LadeAnzeige(eintrag.aktionLaeuft)
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 16)
        .background(Farbe.tabellenkopf)
    }

    private func freigabeKnopf(aktiv: Bool) -> some View {
        let touch = eintrag.touchID != nil
        return Button {
            if touch {
                Task { await eintrag.freigeben() }
            } else {
                pinFreigabe = true
            }
        } label: {
            Label(touch ? "Mit Touch ID freigeben" : "Mit PIN freigeben", systemImage: touch ? "touchid" : "lock")
        }
        .buttonStyle(PrimaerKnopfStil())
        .disabled(!aktiv)
        .keyboardShortcut(.return, modifiers: [.command])
    }

    private func kopieren(_ text: String) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
        kopiert = false
        briefKopiert = false
    }

    /// Nur, wenn das Fach einen Arztbrief kennt (Urologie).
    @ViewBuilder private var arztbriefKnopf: some View {
        if let brief = eintrag.arztbrief {
            Button {
                kopieren(brief)
                briefKopiert = true
            } label: {
                Label(briefKopiert ? "Kopiert" : "Arztbrief kopieren", systemImage: briefKopiert ? "checkmark" : "envelope")
            }
            .buttonStyle(SekundaerKnopfStil())
        }
    }
}

// MARK: - Rückfrage

/// Kernkomponente (DESIGN.md): gelber Block mit Frage, wörtlichem Zitat mit Zeitstempel und Antwortknöpfen.
/// Konkrete Antworten zuerst, dann „Anderer Zahn“, „Nicht dokumentieren“.
private struct RueckfrageBlock: View {
    let rueckfrage: Rueckfrage
    let eintrag: EintragModell
    let nachhoeren: Nachhoeren

    @State private var freitext = ""
    @State private var freitextOffen = false
    @FocusState private var freitextFokus: Bool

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
                    if eintrag.nachhoerenMoeglich {
                        NachhoerKnopf(abschnitt: z.abschnitt, nachhoeren: nachhoeren, eintrag: eintrag)
                    }
                }
                .foregroundStyle(art.vordergrund.opacity(0.9))
            }

            if eintrag.darfBearbeiten {
                antworten
            } else {
                Text("Nur \(eintrag.kontext.behandlerName.ifEmpty("die behandelnde Ärztin / der behandelnde Arzt")) kann Rückfragen beantworten.")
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
                knopf(rueckfrage.knopfTitel(k)) { await eintrag.beantworten(rueckfrage, art: .vorschlag, wert: k) }
            }
            if rueckfrage.erlaubtFreitext {
                Button(rueckfrage.freitextBeschriftung) {
                    withAnimation(Bewegung.mittel) { freitextOffen.toggle() }
                }
                    .buttonStyle(SekundaerKnopfStil())
            } else {
                knopf(rueckfrage.bestaetigenTitel) { await eintrag.beantworten(rueckfrage, art: .bestaetigt) }
            }
            knopf("Nicht dokumentieren") { await eintrag.beantworten(rueckfrage, art: .nichtDokumentieren) }
        }
        .disabled(eintrag.aktionLaeuft)
        if freitextOffen {
            HStack(spacing: 8) {
                TextField(rueckfrage.freitextPlatzhalter, text: $freitext)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 220)
                    .focused($freitextFokus)
                    .onAppear { freitextFokus = true }
                    .onSubmit { senden() }
                Button("Übernehmen") { senden() }
                    .buttonStyle(PrimaerKnopfStil())
                    .disabled(freitext.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }
    }

    private func knopf(_ titel: String, aktion: @escaping @MainActor () async -> Void) -> some View {
        Button(titel) { Task { await aktion() } }
            .buttonStyle(SekundaerKnopfStil())
    }

    private func senden() {
        let wert = freitext.trimmingCharacters(in: .whitespaces)
        guard !wert.isEmpty else { return }
        Task { await eintrag.beantworten(rueckfrage, art: .freitext, wert: wert) }
    }
}

// MARK: - Text bearbeiten

private struct TextBearbeiten: View {
    let feld: BearbeitbaresFeld
    let speichern: (String) -> Void
    @State private var text = ""
    @Environment(\.dismiss) private var schliessen

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("\(feld.titel) bearbeiten").font(.title3.weight(.semibold))
            ForEach(Array(feld.belege.enumerated()), id: \.offset) { _, b in
                Text("„\(b.zitat)“").italic().foregroundStyle(Farbe.textGedaempft)
            }
            TextEditor(text: $text)
                .font(.body)
                .frame(minHeight: 120)
                .padding(6)
                .overlay(RoundedRectangle(cornerRadius: Radius.steuerelement).strokeBorder(Farbe.linie))
            HStack {
                Spacer()
                Button("Abbrechen") { schliessen() }.buttonStyle(SekundaerKnopfStil())
                Button("Speichern") {
                    speichern(text)
                    schliessen()
                }
                .buttonStyle(PrimaerKnopfStil())
                .keyboardShortcut(.defaultAction)
                .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
        }
        .padding(24)
        .frame(width: 520)
        .onAppear { text = feld.text }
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

/// Testmodus: Rollenspiel-Aufnahme samt freigegebenem Eintrag als Golden-Set-Ordner ablegen
/// (`daten/golden-v1/rNN/`). Danach die Entwürfe `entwurf_referenz_*.txt` von Hand prüfen (eval/README.md).
private struct GoldenBlatt: View {
    let eintrag: EintragModell
    let fertig: (String) -> Void
    @Environment(\.dismiss) private var schliessen
    @State private var szenario = ""
    @State private var notizen = ""
    @State private var laeuft = false
    @State private var fehler: String?
    @State private var ergebnis: GoldenErgebnis?

    private var szenarioZahl: Int? { Int(szenario.trimmingCharacters(in: .whitespaces)) }
    private var szenarioOk: Bool { szenario.trimmingCharacters(in: .whitespaces).isEmpty || (szenarioZahl.map { (1...99).contains($0) } ?? false) }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Ins Golden Set").font(.title2.weight(.semibold))
            if let ergebnis {
                Label("Abgelegt als \(ergebnis.name)", systemImage: "checkmark.circle").font(.headline)
                Text(ergebnis.ordner).font(.callout.monospaced()).textSelection(.enabled)
                Text("Als Nächstes am Server-Mac in diesem Ordner die beiden Dateien entwurf_referenz_arzt.txt und entwurf_referenz_patient.txt Wort für Wort gegen die Aufnahme prüfen und als referenz_arzt.txt und referenz_patient.txt speichern. Danach kann „Eingefügt“ bestätigt werden.")
                    .foregroundStyle(Farbe.textGedaempft)
                    .fixedSize(horizontal: false, vertical: true)
                HStack {
                    Spacer()
                    Button("Fertig") { schliessen() }.buttonStyle(PrimaerKnopfStil()).keyboardShortcut(.defaultAction)
                }
            } else {
                Text("Legt Aufnahme, Transkript und den freigegebenen Eintrag als Rollenspiel ab. Nur mit gespielten Gesprächen, nie mit echten Patient:innen.")
                    .foregroundStyle(Farbe.textGedaempft)
                    .fixedSize(horizontal: false, vertical: true)
                Form {
                    TextField("Szenario-Nummer aus docs/m0-aufnahmetag.md (optional)", text: $szenario)
                    TextField("Notizen (z. B. wer gespielt hat, Störgeräusche)", text: $notizen, axis: .vertical)
                        .lineLimit(3...6)
                }
                .formStyle(.grouped)
                if !szenarioOk {
                    Text("Szenario: eine Zahl von 1 bis 99.").foregroundStyle(Farbe.aufnahmeRot)
                }
                FehlerText(fehler)
                HStack {
                    Spacer()
                    if laeuft { ProgressView().controlSize(.small) }
                    Button("Abbrechen") { schliessen() }.buttonStyle(SekundaerKnopfStil()).keyboardShortcut(.cancelAction)
                    Button("Ablegen", action: ablegen)
                        .buttonStyle(PrimaerKnopfStil())
                        .disabled(!szenarioOk || laeuft)
                        .keyboardShortcut(.defaultAction)
                }
            }
        }
        .padding(24)
        .frame(width: 520)
    }

    private func ablegen() {
        laeuft = true
        Task {
            defer { laeuft = false }
            do {
                let e = try await eintrag.api.insGoldenSet(eintrag.id, szenario: szenarioZahl,
                                                           notizen: notizen.trimmingCharacters(in: .whitespacesAndNewlines))
                ergebnis = e
                fertig(e.ordner)
                fehler = nil
            } catch {
                fehler = error.localizedDescription
            }
        }
    }
}
