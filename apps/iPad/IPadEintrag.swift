import ChairsideKern
import ChairsideUI
import SwiftUI
import UIKit

/// Prüfen und Freigeben am iPad (Stil „Apple-Standard“): Rückfragen oben mit großen Antwortknöpfen (≥ 64 pt),
/// dann die Felder mit Zitat, unten eine Hauptaktion (≥ 96 pt). Freigabe am iPad immer mit PIN (Plan 8.5).
struct IPadEintragAnsicht: View {
    let eintrag: EintragModell
    @State private var nachhoeren = Nachhoeren()
    @State private var bearbeitet: BearbeitbaresFeld?
    @State private var pinOffen = false
    @State private var kopiert = false

    var body: some View {
        List {
            Section {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text(eintrag.kontext.patientName).font(.largeTitle.weight(.bold))
                        Spacer()
                        if let b = eintrag.behandlung {
                            StatusBadge(status: b.zustand, offeneRueckfragen: eintrag.offeneRueckfragen.count, gross: true)
                        }
                    }
                    Text(kopfzeile).foregroundStyle(.secondary)
                }
                .listRowBackground(Color.clear)
                .listRowInsets(EdgeInsets())
            }
            hinweise
            if !eintrag.offeneRueckfragen.isEmpty {
                Section("Rückfragen") {
                    ForEach(eintrag.offeneRueckfragen) { r in
                        IPadRueckfrage(rueckfrage: r, eintrag: eintrag, nachhoeren: nachhoeren)
                    }
                }
            }
            if let e = eintrag.entwurf {
                felder(e)
                leistungen(e)
            }
            if !eintrag.beantworteteRueckfragen.isEmpty {
                Section("Beantwortete Rückfragen") {
                    ForEach(eintrag.beantworteteRueckfragen) { r in
                        LabeledContent(r.frage, value: r.antwortText)
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .safeAreaInset(edge: .bottom) { fuss }
        .navigationBarTitleDisplayMode(.inline)
        .sheet(item: $bearbeitet) { feld in
            IPadTextBearbeiten(feld: feld) { neu in Task { await eintrag.bearbeiten(feld, neuerText: neu) } }
        }
        .sheet(isPresented: $pinOffen) {
            IPadPINFreigabe(name: eintrag.kontext.patientName) { pin in
                await eintrag.freigeben(pin: pin)
                return eintrag.fehler
            }
        }
        .onDisappear { nachhoeren.stopp() }
        .refreshable { await eintrag.laden() }
    }

    private var kopfzeile: String {
        let b = eintrag.behandlung
        return [b.flatMap { Zeit.lies($0.statusSeit) }.map(Zeit.uhrzeit), b.flatMap { Zeit.minuten(ms: $0.dauerMs) },
                eintrag.kontext.raumName, eintrag.kontext.behandlerName]
            .compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
    }

    @ViewBuilder private var hinweise: some View {
        let b = eintrag.behandlung
        if b == nil || b?.zustand.inArbeit == true || b?.zustand == .aufnahme || eintrag.fehler != nil || b?.asrFehler != nil
            || (eintrag.entwurf?.hinweis ?? b?.hinweis) != nil {
            Section {
                if b == nil || b?.zustand.inArbeit == true || b?.zustand == .aufnahme {
                    HStack(spacing: 12) {
                        ProgressView()
                        Text("Der Entwurf wird erstellt. Das dauert meist unter einer Minute.")
                    }
                    .frame(minHeight: 64)
                }
                if let asr = b?.asrFehler {
                    Text("Spracherkennung hängt (\(asr)). Der Server versucht es weiter.")
                }
                if let h = eintrag.entwurf?.hinweis ?? b?.hinweis { Text(h) }
                FehlerText(eintrag.fehler ?? nachhoeren.fehler)
            }
        }
    }

    private func felder(_ e: Entwurf) -> some View {
        let zeilen = e.inhalt.anzeige
        let titel = zeilen.reduce(into: [String]()) { if !$0.contains($1.titel) { $0.append($1.titel) } }
        return ForEach(titel, id: \.self) { t in
            Section(t) {
                ForEach(zeilen.filter { $0.titel == t }) { z in
                    feldZeile(z)
                }
            }
        }
    }

    private func feldZeile(_ z: AnzeigeZeile) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(z.text).font(.body)
                Spacer(minLength: 12)
                if let f = z.feld, eintrag.darfBearbeiten {
                    Button("Bearbeiten") { bearbeitet = f }
                        .buttonStyle(.borderless)
                        .frame(minHeight: 44)
                }
            }
            if let a = z.zahnAnnahme {
                ZahnAnnahmeHinweis(annahme: a, eintrag: eintrag, gross: true)
            }
            ForEach(Array(z.belege.enumerated()), id: \.offset) { _, b in
                HStack(spacing: 10) {
                    Text("„\(b.zitat)“").italic().foregroundStyle(.secondary)
                    if eintrag.nachhoerenMoeglich {
                        NachhoerKnopf(abschnitt: b.abschnitt, nachhoeren: nachhoeren, eintrag: eintrag, groesse: .title2)
                            .frame(minWidth: 44, minHeight: 44)
                    }
                }
                .font(.callout)
            }
        }
        .padding(.vertical, 4)
    }

    private func leistungen(_ e: Entwurf) -> some View {
        Section("Leistungen") {
            if e.leistungen.isEmpty { Text("Keine").foregroundStyle(.secondary) }
            ForEach(e.leistungen) { l in
                HStack {
                    Text([l.position, l.anzahl > 1 ? "\(l.anzahl)×" : nil, l.zahnFdi].compactMap { $0 }.joined(separator: " · "))
                        .monospacedDigit()
                        .strikethrough(l.gestrichen)
                        .foregroundStyle(l.gestrichen ? .secondary : .primary)
                    if l.regelId != nil { StatusBadge("nach Regel", art: .neutral) }
                    Spacer()
                    if eintrag.darfBearbeiten {
                        Button(l.gestrichen ? "Wieder aufnehmen" : "Streichen") {
                            Task { await eintrag.leistungUmschalten(l) }
                        }
                        .buttonStyle(.borderless)
                        .disabled(eintrag.aktionLaeuft)
                    }
                }
                .frame(minHeight: 52)
            }
        }
    }

    // MARK: Fuß mit Hauptaktion

    @ViewBuilder private var fuss: some View {
        VStack(spacing: 10) {
            switch eintrag.zustand {
            case .rueckfragen?:
                Text(eintrag.offeneRueckfragen.count == 1 ? "Freigabe möglich, sobald die Rückfrage beantwortet ist."
                    : "Freigabe möglich, sobald alle Rückfragen beantwortet sind.")
                    .foregroundStyle(.secondary)
                hauptknopf("Mit PIN freigeben", symbol: "lock", aktiv: false) {}
            case .bereit? where eintrag.istEigene:
                hauptknopf("Mit PIN freigeben", symbol: "lock", aktiv: eintrag.darfFreigeben && !eintrag.aktionLaeuft) {
                    pinOffen = true
                }
            case .bereit?:
                Text("Nur \(eintrag.kontext.behandlerName.ifEmpty("die behandelnde Ärztin / der behandelnde Arzt")) kann freigeben.")
                    .foregroundStyle(.secondary)
            case .freigegeben?, .uebergabe?, .uebergabeFehler?:
                Text("Freigegeben. Der Kartei-Text wird am Mac in die Ordinationssoftware eingefügt.")
                    .foregroundStyle(.secondary)
                Button {
                    UIPasteboard.general.string = eintrag.karteiText
                    kopiert = true
                } label: {
                    Label(kopiert ? "Kopiert" : "Kartei-Text kopieren", systemImage: kopiert ? "checkmark" : "doc.on.doc")
                        .frame(maxWidth: .infinity, minHeight: 56)
                }
                .buttonStyle(.bordered)
            case .uebertragen?, .abgeschlossen?:
                Text("Übergeben. Das Audio ist gelöscht.").foregroundStyle(.secondary)
            default:
                EmptyView()
            }
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 12)
        .background(.bar)
    }

    private func hauptknopf(_ titel: String, symbol: String, aktiv: Bool, aktion: @escaping () -> Void) -> some View {
        Button(action: aktion) {
            HStack(spacing: 12) {
                if eintrag.aktionLaeuft { ProgressView().tint(.white) } else { Image(systemName: symbol) }
                Text(titel)
            }
            .font(.title2.weight(.semibold))
            .frame(maxWidth: .infinity, minHeight: 96)
        }
        .buttonStyle(.borderedProminent)
        .buttonBorderShape(.roundedRectangle(radius: Radius.ipadKnopf))
        .disabled(!aktiv)
    }
}

// MARK: - Rückfrage

/// Rückfrage am iPad: Frage, Zitat zum Anhören, Antwortknöpfe mindestens 64 pt hoch (Handschuhe).
private struct IPadRueckfrage: View {
    let rueckfrage: Rueckfrage
    let eintrag: EintragModell
    let nachhoeren: Nachhoeren
    @State private var freitext = ""
    @State private var freitextOffen = false

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Label(rueckfrage.frage, systemImage: "exclamationmark.circle.fill")
                .font(.title3.weight(.semibold))
                .foregroundStyle(BadgeArt.offen.schrift)
            ForEach(Array(rueckfrage.zitate.enumerated()), id: \.offset) { _, z in
                HStack(spacing: 10) {
                    Text("„\(z.zitat)“" + (z.zeit.map { " · bei \($0)" } ?? "")).italic().foregroundStyle(.secondary)
                    if eintrag.nachhoerenMoeglich {
                        NachhoerKnopf(abschnitt: z.abschnitt, nachhoeren: nachhoeren, eintrag: eintrag, groesse: .title2)
                            .frame(minWidth: 44, minHeight: 44)
                    }
                }
            }
            if eintrag.darfBearbeiten {
                antworten
            } else {
                Text("Nur \(eintrag.kontext.behandlerName.ifEmpty("die behandelnde Ärztin / der behandelnde Arzt")) kann antworten.")
                    .foregroundStyle(.secondary)
            }
        }
        .padding(.vertical, 8)
    }

    private var tastatur: UIKeyboardType {
        switch rueckfrage.typ {
        case "zahn_unklar": return .numberPad
        case "wert_unklar": return .decimalPad
        default: return .asciiCapable
        }
    }

    @ViewBuilder private var antworten: some View {
        let spalten = [GridItem(.adaptive(minimum: 150), spacing: 12)]
        LazyVGrid(columns: spalten, alignment: .leading, spacing: 12) {
            ForEach(rueckfrage.knoepfe, id: \.self) { k in
                knopf(rueckfrage.knopfTitel(k), prominent: true) { await eintrag.beantworten(rueckfrage, art: .vorschlag, wert: k) }
            }
            if rueckfrage.erlaubtFreitext {
                knopf(rueckfrage.freitextBeschriftung) { freitextOffen.toggle() }
            } else {
                knopf(rueckfrage.bestaetigenTitel, prominent: rueckfrage.knoepfe.isEmpty) { await eintrag.beantworten(rueckfrage, art: .bestaetigt) }
            }
            knopf("Nicht dokumentieren") { await eintrag.beantworten(rueckfrage, art: .nichtDokumentieren) }
        }
        .disabled(eintrag.aktionLaeuft)
        if freitextOffen {
            HStack(spacing: 12) {
                TextField(rueckfrage.freitextPlatzhalter, text: $freitext)
                    .textFieldStyle(.roundedBorder)
                    .font(.title3)
                    .keyboardType(tastatur)
                    .autocorrectionDisabled()
                    .textInputAutocapitalization(.characters)
                    .onSubmit(senden)
                knopf("Übernehmen", prominent: true) { senden() }
                    .frame(maxWidth: 200)
                    .disabled(freitext.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }
    }

    @ViewBuilder
    private func knopf(_ titel: String, prominent: Bool = false, aktion: @escaping @MainActor () async -> Void) -> some View {
        let b = Button { Task { await aktion() } } label: {
            Text(titel).font(.title3.weight(.medium)).frame(maxWidth: .infinity, minHeight: 64)
        }
        .buttonBorderShape(.roundedRectangle(radius: 12))
        if prominent {
            b.buttonStyle(.borderedProminent)
        } else {
            b.buttonStyle(.bordered)
        }
    }

    private func senden() {
        let wert = freitext.trimmingCharacters(in: .whitespaces)
        guard !wert.isEmpty else { return }
        Task { await eintrag.beantworten(rueckfrage, art: .freitext, wert: wert) }
    }
}

// MARK: - Text bearbeiten

private struct IPadTextBearbeiten: View {
    let feld: BearbeitbaresFeld
    let speichern: (String) -> Void
    @State private var text = ""
    @Environment(\.dismiss) private var schliessen

    var body: some View {
        NavigationStack {
            Form {
                if !feld.belege.isEmpty {
                    Section("Gesagt") {
                        ForEach(Array(feld.belege.enumerated()), id: \.offset) { _, b in
                            Text("„\(b.zitat)“").italic().foregroundStyle(.secondary)
                        }
                    }
                }
                Section("Text") {
                    TextEditor(text: $text).font(.title3).frame(minHeight: 160)
                }
            }
            .navigationTitle(feld.titel)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Abbrechen") { schliessen() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Speichern") {
                        speichern(text)
                        schliessen()
                    }
                    .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
        }
        .onAppear { text = feld.text }
    }
}

// MARK: - PIN

/// Freigabe mit PIN: Punkte und runde Zifferntasten wie bei der Anmeldung. Bei 6 Ziffern geht es los.
private struct IPadPINFreigabe: View {
    let name: String
    /// Gibt eine Fehlermeldung zurück oder `nil`, wenn freigegeben.
    let freigeben: @MainActor (String) async -> String?
    @State private var pin = ""
    @State private var laeuft = false
    @State private var fehlversuche = 0
    @State private var fehler: String?
    @Environment(\.dismiss) private var schliessen

    var body: some View {
        NavigationStack {
            VStack(spacing: 24) {
                Text("Mit deinem Code unterschreibst du genau diesen Stand des Eintrags für \(name).")
                    .font(.title3)
                    .multilineTextAlignment(.center)
                    .foregroundStyle(.secondary)
                PINPunkte(anzahl: pin.count, laenge: AnmeldeModell.pinLaenge, fehlversuche: fehlversuche)
                LadeAnzeige(laeuft)
                FehlerText(fehler)
                Zifferntasten(groesse: 84, eingabe: ziffer, loeschen: { if !pin.isEmpty { pin.removeLast() } })
                    .disabled(laeuft)
            }
            .padding(32)
            .navigationTitle("Freigeben")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Abbrechen") { schliessen() } }
            }
        }
    }

    private func ziffer(_ z: String) {
        guard pin.count < AnmeldeModell.pinLaenge else { return }
        pin += z
        guard pin.count == AnmeldeModell.pinLaenge else { return }
        laeuft = true
        Task {
            let f = await freigeben(pin)
            laeuft = false
            if let f {
                fehler = f
                fehlversuche += 1
                pin = ""
            } else {
                schliessen()
            }
        }
    }
}
