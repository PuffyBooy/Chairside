import ChairsideKern
import ChairsideUI
import Observation
import SwiftUI

/// Verwaltung (nur Admin): Räume, Geräte koppeln, Personen. Ersetzt die Befehle `kopplungscode` und Co.
@MainActor
@Observable
final class VerwaltungModell {
    let api: ApiClient
    let stamm: Stammdaten
    /// Adresse, unter der dieser Mac den Server erreicht (für den Simulator auf demselben Mac)
    let eigeneAdresse: String?

    private(set) var geraete: [Geraet] = []
    private(set) var arbeitet = false
    var fehler: String?
    var meldung: String?

    init(api: ApiClient, stamm: Stammdaten, eigeneAdresse: String?) {
        self.api = api
        self.stamm = stamm
        self.eigeneAdresse = eigeneAdresse
    }

    func laden() async {
        do {
            try await stamm.laden()
            geraete = try await api.geraete()
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    /// Führt eine Änderung aus, lädt danach neu. Gibt `true` zurück, wenn es geklappt hat.
    @discardableResult
    func tun(_ erfolg: String? = nil, _ arbeit: () async throws -> Void) async -> Bool {
        arbeitet = true
        defer { arbeitet = false }
        do {
            try await arbeit()
            fehler = nil
            meldung = erfolg
            await laden()
            return true
        } catch {
            fehler = error.localizedDescription
            meldung = nil
            return false
        }
    }
}

/// Kopf mit Fehler- oder Erfolgszeile, für beide Verwaltungsseiten.
private struct Rueckmeldung: View {
    let modell: VerwaltungModell

    var body: some View {
        if let f = modell.fehler {
            FehlerText(f)
        } else if let m = modell.meldung {
            Label(m, systemImage: "checkmark.circle").foregroundStyle(BadgeArt.erledigt.vordergrund)
        }
    }
}

private func karte<Inhalt: View>(_ titel: String, @ViewBuilder inhalt: () -> Inhalt) -> some View {
    VStack(alignment: .leading, spacing: 12) {
        Text(titel).font(.headline)
        inhalt()
    }
    .padding(20)
    .frame(maxWidth: .infinity, alignment: .leading)
    .background(RoundedRectangle(cornerRadius: Radius.karte).fill(Farbe.flaeche))
    .overlay(RoundedRectangle(cornerRadius: Radius.karte).strokeBorder(Farbe.linie))
}

// MARK: - Räume & Geräte

struct RaeumeGeraeteAnsicht: View {
    let modell: VerwaltungModell
    @Environment(\.praxis) private var praxis
    @State private var neuerRaum = ""
    @State private var koppeln = false
    @State private var widerrufen: Geraet?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Seitenkopf(bereich: .raeume, untertitel: "Behandlungsräume anlegen und iPads oder Macs mit dem Server koppeln.") {
                    Button {
                        modell.meldung = nil
                        koppeln = true
                    } label: {
                        Label("Gerät koppeln", systemImage: "qrcode")
                    }
                    .buttonStyle(PrimaerKnopfStil())
                }
                Rueckmeldung(modell: modell)

                karte("Räume") {
                    ForEach(modell.stamm.raeume) { r in
                        HStack {
                            Text(praxis.raumname(r))
                            Spacer()
                            Text(geraetText(r)).foregroundStyle(Farbe.textGedaempft)
                        }
                        Divider().overlay(Farbe.linieFein)
                    }
                    HStack {
                        TextField("Neuer Raum", text: $neuerRaum, prompt: Text("z. B. Raum 2"))
                            .textFieldStyle(.roundedBorder)
                            .frame(width: 240)
                            .onSubmit(raumAnlegen)
                        Button("Anlegen", action: raumAnlegen)
                            .buttonStyle(SekundaerKnopfStil())
                            .disabled(neuerRaum.trimmingCharacters(in: .whitespaces).isEmpty || modell.arbeitet)
                    }
                }

                karte("Geräte") {
                    if modell.geraete.isEmpty {
                        Text("Noch keine.").foregroundStyle(Farbe.textGedaempft)
                    }
                    ForEach(modell.geraete) { g in
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(g.name).font(.body.weight(.medium))
                                Text(([g.typText] + (g.raumId.map { [praxis.raumname(modell.stamm.raum($0))] } ?? []))
                                    .joined(separator: " · "))
                                    .font(.callout)
                                    .foregroundStyle(Farbe.textGedaempft)
                            }
                            Spacer()
                            if g.widerrufen {
                                StatusBadge("Widerrufen", art: .neutral)
                            } else {
                                if let z = Zeit.lies(g.zuletztGesehen) {
                                    Text("zuletzt \(Zeit.kurz(z))").font(.callout).foregroundStyle(Farbe.textGedaempft)
                                }
                                Button("Widerrufen …") { widerrufen = g }
                                    .buttonStyle(SekundaerKnopfStil())
                            }
                        }
                        Divider().overlay(Farbe.linieFein)
                    }
                }
            }
            .padding(28)
        }
        .task { await modell.laden() }
        .sheet(isPresented: $koppeln) {
            KoppelnAnsicht(modell: modell)
                .environment(\.praxis, praxis)
                .preferredColorScheme(.light)
        }
        .confirmationDialog("Gerät widerrufen?", isPresented: Binding(get: { widerrufen != nil }, set: { if !$0 { widerrufen = nil } }),
                            presenting: widerrufen) { g in
            Button("\(g.name) widerrufen", role: .destructive) {
                Task { await modell.tun("\(g.name) ist widerrufen.") { try await modell.api.geraetWiderrufen(g.id) } }
            }
        } message: { _ in
            Text("Das Gerät kann sich danach nicht mehr anmelden. Zum Weiterverwenden neu koppeln.")
        }
    }

    private func geraetText(_ r: Raum) -> String {
        let im = modell.geraete.filter { $0.raumId == r.id && !$0.widerrufen }
        return im.isEmpty ? "kein Gerät" : im.map(\.typText).joined(separator: ", ")
    }

    private func raumAnlegen() {
        let name = neuerRaum.trimmingCharacters(in: .whitespaces)
        guard !name.isEmpty else { return }
        Task {
            if await modell.tun("\(name) angelegt.", { _ = try await modell.api.raumAnlegen(name: name) }) {
                neuerRaum = ""
            }
        }
    }
}

/// Gerät koppeln: Art und Raum wählen, Code erzeugen, als QR-Code oder Text weitergeben.
private struct KoppelnAnsicht: View {
    let modell: VerwaltungModell
    @Environment(\.dismiss) private var schliessen
    @Environment(\.praxis) private var praxis

    enum Art: String, CaseIterable, Identifiable {
        case ipad, macRaum, macZentrale
        var id: String { rawValue }
        var titel: String {
            switch self {
            case .ipad: return "iPad im Behandlungsraum"
            case .macRaum: return "iMac im Behandlungsraum"
            case .macZentrale: return "Mac in der Zentrale"
            }
        }
    }

    @State private var art: Art = .ipad
    @State private var raum = ""
    @State private var name = ""
    @State private var code: Kopplungscode?
    @State private var kopiert: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Gerät koppeln").font(.title2.weight(.semibold))
            if let code { ergebnis(code) } else { auswahl }
            Rueckmeldung(modell: modell)
            HStack {
                Spacer()
                Button(code == nil ? "Abbrechen" : "Fertig") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
                if code == nil {
                    Button("Code erzeugen") { Task { await erzeugen() } }
                        .buttonStyle(PrimaerKnopfStil())
                        .keyboardShortcut(.defaultAction)
                        .disabled(modell.arbeitet || (art != .macZentrale && raum.isEmpty))
                }
            }
        }
        .padding(24)
        .frame(width: 560)
        .onAppear {
            raum = modell.stamm.raeume.first?.id ?? ""
            modell.fehler = nil
        }
    }

    private var auswahl: some View {
        Form {
            Picker("Gerät", selection: $art) {
                ForEach(Art.allCases) { a in Text(a.titel).tag(a) }
            }
            .pickerStyle(.radioGroup)
            if art != .macZentrale {
                Picker("Raum", selection: $raum) {
                    ForEach(modell.stamm.raeume) { r in Text(praxis.raumname(r)).tag(r.id) }
                }
                Text("Ein Raum hat entweder ein iPad oder einen iMac, nicht beides.")
                    .font(.footnote)
                    .foregroundStyle(Farbe.textGedaempft)
            }
            TextField("Name", text: $name, prompt: Text(vorschlag))
        }
        .formStyle(.grouped)
    }

    private var vorschlag: String {
        let r = praxis.raumname(modell.stamm.raum(raum))
        switch art {
        case .ipad: return "iPad \(r)"
        case .macRaum: return "iMac \(r)"
        case .macZentrale: return "Mac Zentrale"
        }
    }

    private func ergebnis(_ c: Kopplungscode) -> some View {
        let lan = c.json()
        let lokal = modell.eigeneAdresse.flatMap { a in a == c.qr.server ? nil : c.json(server: a) }
        return VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top, spacing: 20) {
                QRCodeBild(text: lan, groesse: 200)
                VStack(alignment: .leading, spacing: 8) {
                    Text("Code").font(.callout).foregroundStyle(Farbe.textGedaempft)
                    Text(c.code).font(.system(size: 26, weight: .semibold, design: .monospaced)).textSelection(.enabled)
                    if let ab = Zeit.lies(c.laeuftAb) {
                        Text("Gilt bis \(Zeit.uhrzeit(ab)), nur einmal.").foregroundStyle(Farbe.textGedaempft)
                    }
                    Text("Am Gerät ins Feld „Server-Adresse“ einfügen, dann „Koppeln“. Fingerabdruck und Code stecken im Text.")
                        .font(.callout)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            kopierKnopf("Kopplungstext kopieren", text: lan,
                        hinweis: "Für ein echtes Gerät im Praxis-WLAN (\(c.qr.server ?? "Server")).")
            if let lokal {
                kopierKnopf("Für den Simulator auf diesem Mac kopieren", text: lokal,
                            hinweis: "Mit der Adresse, unter der dieser Mac den Server erreicht (\(modell.eigeneAdresse ?? "")). Der iPad-Simulator teilt die Zwischenablage mit dem Mac.")
            }
        }
    }

    private func kopierKnopf(_ titel: String, text: String, hinweis: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Button {
                inZwischenablage(text)
                kopiert = text
            } label: {
                Label(kopiert == text ? "Kopiert" : titel, systemImage: kopiert == text ? "checkmark" : "doc.on.doc")
            }
            .buttonStyle(SekundaerKnopfStil())
            Text(hinweis).font(.footnote).foregroundStyle(Farbe.textGedaempft).fixedSize(horizontal: false, vertical: true)
        }
    }

    private func erzeugen() async {
        let n = name.trimmingCharacters(in: .whitespaces)
        let typ = art == .ipad ? "ipad" : "mac"
        let r: String? = art == .macZentrale ? nil : raum
        do {
            code = try await modell.api.kopplungscode(typ: typ, name: n.isEmpty ? vorschlag : n, raum: r)
            modell.fehler = nil
            await modell.laden()
        } catch {
            modell.fehler = error.localizedDescription
        }
        modell.meldung = nil
    }
}

// MARK: - Personen

struct PersonenAnsicht: View {
    let modell: VerwaltungModell
    @Environment(AppZustand.self) private var zustand
    @State private var neuePerson = false
    @State private var pinFuer: Benutzer?
    @State private var deaktivieren: Benutzer?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Seitenkopf(bereich: .personen, untertitel: "Wer sich anmelden darf, mit Rolle und PIN.") {
                    Button {
                        modell.meldung = nil
                        neuePerson = true
                    } label: {
                        Label("Neue Person", systemImage: "plus")
                    }
                    .buttonStyle(PrimaerKnopfStil())
                }
                Rueckmeldung(modell: modell)
                karte("Personen") {
                    ForEach(modell.stamm.benutzer) { b in zeile(b) }
                }
            }
            .padding(28)
        }
        .task { await modell.laden() }
        .sheet(isPresented: $neuePerson) {
            NeuePersonAnsicht(modell: modell)
                .preferredColorScheme(.light)
        }
        .sheet(item: $pinFuer) { b in
            PinZuruecksetzenAnsicht(modell: modell, person: b)
                .preferredColorScheme(.light)
        }
        .confirmationDialog("Person deaktivieren?", isPresented: Binding(get: { deaktivieren != nil }, set: { if !$0 { deaktivieren = nil } }),
                            presenting: deaktivieren) { b in
            Button("\(b.anzeigename) deaktivieren", role: .destructive) {
                Task { await modell.tun("\(b.anzeigename) ist deaktiviert.") { try await modell.api.deaktivieren(benutzer: b.id) } }
            }
        } message: { _ in
            Text("Die Person wird sofort abgemeldet und kann sich nicht mehr anmelden. Ihre Einträge bleiben.")
        }
    }

    private func zeile(_ b: Benutzer) -> some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                Avatar(b.anzeigename, groesse: 32, stil: b.aktiv ? .akzent : .grau)
                VStack(alignment: .leading, spacing: 2) {
                    Text("\(b.anzeigename) (\(b.kuerzel))").font(.body.weight(.medium))
                    Text(b.rollenText(modell.stamm.fach)).font(.callout).foregroundStyle(Farbe.textGedaempft)
                }
                Spacer()
                if !b.aktiv {
                    StatusBadge("Deaktiviert", art: .neutral)
                } else {
                    if b.gesperrt == true {
                        StatusBadge("Gesperrt", art: .offen)
                        Button("Entsperren") {
                            Task { await modell.tun("\(b.kuerzel) ist entsperrt.") { try await modell.api.entsperren(benutzer: b.id) } }
                        }
                        .buttonStyle(SekundaerKnopfStil())
                    }
                    Menu("Mehr") {
                        Button("PIN zurücksetzen …") { pinFuer = b }
                        if b.id != zustand.ich?.benutzerId {
                            Button("Deaktivieren …", role: .destructive) { deaktivieren = b }
                        }
                    }
                    .menuStyle(.borderlessButton)
                    .fixedSize()
                }
            }
            .padding(.vertical, 10)
            Divider().overlay(Farbe.linieFein)
        }
        .disabled(modell.arbeitet)
    }
}

private struct NeuePersonAnsicht: View {
    let modell: VerwaltungModell
    @Environment(\.dismiss) private var schliessen
    @State private var name = ""
    @State private var kuerzel = ""
    @State private var rolle = "arzt"
    @State private var auchAdmin = false
    @State private var pin = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Neue Person").font(.title2.weight(.semibold))
            Form {
                TextField("Name", text: $name, prompt: Text("z. B. Dr. Platzhalter C"))
                TextField("Kürzel", text: $kuerzel, prompt: Text("z. B. DR-C (zum Anmelden)"))
                Picker("Rolle", selection: $rolle) {
                    ForEach(Benutzer.alleRollen, id: \.self) { r in Text(Benutzer.rollenName(r, modell.stamm.fach)).tag(r) }
                }
                if rolle != "admin" {
                    Toggle("Darf zusätzlich verwalten (Admin)", isOn: $auchAdmin)
                }
                SecureField("PIN", text: $pin, prompt: Text("6 Ziffern"))
            }
            .formStyle(.grouped)
            Text("Nur Ärzt:innen geben Einträge frei. Admin sieht keine Inhalte von Behandlungen.")
                .font(.footnote)
                .foregroundStyle(Farbe.textGedaempft)
            Rueckmeldung(modell: modell)
            HStack {
                Spacer()
                Button("Abbrechen") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
                Button("Anlegen") { Task { await anlegen() } }
                    .buttonStyle(PrimaerKnopfStil())
                    .keyboardShortcut(.defaultAction)
                    .disabled(modell.arbeitet || name.trimmingCharacters(in: .whitespaces).isEmpty
                        || kuerzel.trimmingCharacters(in: .whitespaces).isEmpty || pin.isEmpty)
            }
        }
        .padding(24)
        .frame(width: 480)
        .onAppear { modell.fehler = nil }
    }

    private func anlegen() async {
        let k = kuerzel.trimmingCharacters(in: .whitespaces).uppercased()
        let rollen = rolle == "admin" || !auchAdmin ? [rolle] : [rolle, "admin"]
        let ok = await modell.tun("\(k) angelegt.") {
            try await modell.api.benutzerAnlegen(anzeigename: name.trimmingCharacters(in: .whitespaces), kuerzel: k,
                                                 rollen: rollen, pin: pin)
        }
        if ok { schliessen() }
    }
}

private struct PinZuruecksetzenAnsicht: View {
    let modell: VerwaltungModell
    let person: Benutzer
    @Environment(\.dismiss) private var schliessen
    @State private var pin = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Neue PIN für \(person.anzeigename)").font(.title2.weight(.semibold))
            Form {
                SecureField("Neue PIN", text: $pin, prompt: Text("6 Ziffern"))
            }
            .formStyle(.grouped)
            Text("Hebt auch eine Sperre nach falschen PINs auf. Touch ID bleibt eingerichtet.")
                .font(.footnote)
                .foregroundStyle(Farbe.textGedaempft)
            Rueckmeldung(modell: modell)
            HStack {
                Spacer()
                Button("Abbrechen") { schliessen() }
                    .buttonStyle(SekundaerKnopfStil())
                    .keyboardShortcut(.cancelAction)
                Button("Setzen") {
                    Task {
                        let ok = await modell.tun("PIN für \(person.kuerzel) gesetzt.") {
                            try await modell.api.pinZuruecksetzen(benutzer: person.id, pin: pin)
                        }
                        if ok { schliessen() }
                    }
                }
                .buttonStyle(PrimaerKnopfStil())
                .keyboardShortcut(.defaultAction)
                .disabled(pin.isEmpty || modell.arbeitet)
            }
        }
        .padding(24)
        .frame(width: 440)
        .onAppear { modell.fehler = nil }
    }
}
