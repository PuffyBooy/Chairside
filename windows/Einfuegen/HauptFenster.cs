using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using Chairside.Kern;

namespace Chairside.Einfuegen
{
    internal sealed class HauptFenster : Form, IMessageFilter
    {
        private static readonly TimeSpan SperreNach = TimeSpan.FromMinutes(15);
        private const int TasteId = 1;

        private readonly string _pfad;
        private readonly bool _demo;
        private readonly Einstellungen _e;
        private readonly WindowsZiel _ziel = new WindowsZiel();
        private readonly Timer _takt = new Timer { Interval = 60_000 };
        private readonly Panel _inhalt = new Panel { Dock = DockStyle.Fill };
        private readonly Label _meldung = new Label
        {
            Dock = DockStyle.Bottom, Height = 52, Padding = new Padding(24, 0, 24, 0), TextAlign = ContentAlignment.MiddleLeft,
            Font = Stil.Schrift(), UseMnemonic = false, Visible = false,
        };

        private ApiClient? _api;
        private IServer? _server;
        private EinfuegeAblauf? _ablauf;
        private List<Uebergabe> _wartende = new List<Uebergabe>();
        private string _taste = "";
        private DateTime _zuletzt = DateTime.UtcNow;
        private bool _laedt, _fuellt;

        // Listenansicht
        private ListBox? _liste;
        private Label? _kopf, _anleitung;
        private TextBox? _text;
        private Button? _bereiten, _vonHand;

        public HauptFenster(string pfad, bool demo)
        {
            _pfad = pfad;
            _demo = demo;
            _e = demo ? new Einstellungen() : Einstellungen.Lade(pfad);
            Text = demo ? "Chairside Einfügehilfe (Probe ohne Server)" : "Chairside Einfügehilfe";
            Font = Stil.Schrift();
            BackColor = Color.White;
            ClientSize = new Size(900, 580);
            MinimumSize = new Size(820, 520);
            StartPosition = FormStartPosition.CenterScreen;
            ShowIcon = false;
            Controls.Add(_inhalt);
            Controls.Add(_meldung);
            Application.AddMessageFilter(this);
            _takt.Tick += async (_, __) => await Takt();
            _takt.Start();
        }

        // ── Fenster und Taste ────────────────────────────────────────────
        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            // Strg+Alt+Buchstabe wäre AltGr (z. B. €), deshalb eine F-Taste.
            if (Native.RegisterHotKey(Handle, TasteId, Native.MOD_CONTROL | Native.MOD_NOREPEAT, (uint)Keys.F9)) _taste = "Strg+F9";
            else if (Native.RegisterHotKey(Handle, TasteId, Native.MOD_CONTROL | Native.MOD_SHIFT | Native.MOD_NOREPEAT, (uint)Keys.F9))
                _taste = "Strg+Umschalt+F9";
        }

        protected override void OnHandleDestroyed(EventArgs e)
        {
            Native.UnregisterHotKey(Handle, TasteId);
            base.OnHandleDestroyed(e);
        }

        protected override void OnLoad(EventArgs e)
        {
            base.OnLoad(e);
            if (_demo) ZeigeListe(new ProbeServer(), "Probe");
            else if (_e.Gekoppelt) Verbinde();
            else ZeigeKoppeln();
            if (_taste.Length == 0) Melde("Strg+F9 ist von einem anderen Programm belegt. Bitte dort ändern und Chairside neu starten.", false);
        }

        protected override void WndProc(ref Message m)
        {
            base.WndProc(ref m);
            if (m.Msg == Native.WM_HOTKEY) TasteGedrueckt();
        }

        private async void TasteGedrueckt() => await Einfuegen();

        protected override async void OnActivated(EventArgs e)
        {
            base.OnActivated(e);
            if (_server != null) await Lade(true);
        }

        public bool PreFilterMessage(ref Message m)
        {
            // Tastendruck oder Mausklick in Chairside hält die Anmeldung wach, das Abfragen im Hintergrund nicht.
            if (m.Msg == 0x0100 || m.Msg == 0x0201) _zuletzt = DateTime.UtcNow;
            return false;
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (_ablauf != null && _ablauf.Unbestaetigt.Count > 0 && e.CloseReason == CloseReason.UserClosing)
                e.Cancel = !Rueckfragen.Frage("Trotzdem beenden?",
                    "Ein Eintrag steht schon in der Kartei, Chairside weiß es aber noch nicht. Nach dem Beenden erscheint er " +
                    "wieder als offen und könnte doppelt eingefügt werden.", "Beenden", "Offen lassen");
            base.OnFormClosing(e);
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            _ziel.LeereAblage();
            _api?.Dispose();
            base.OnFormClosed(e);
        }

        // ── Koppeln und Anmelden ─────────────────────────────────────────
        private void ZeigeKoppeln() => Zeige(new KoppelnAnsicht(async k =>
        {
            var schluessel = WindowsSchluessel.Erzeuge(out var ablage);
            using (var api = new ApiClient(k.Server, k.CaSha256, "", schluessel))
            {
                await api.Kopple(k.Code);
                _e.Server = k.Server;
                _e.CaSha256 = k.CaSha256;
                _e.GeraetId = api.GeraetId;
                _e.Schluessel = ablage;
                _e.Speichere(_pfad);
            }
            Verbinde();
        }));

        private void Verbinde()
        {
            try
            {
                _api?.Dispose();
                _api = new ApiClient(_e.Server, _e.CaSha256, _e.GeraetId, WindowsSchluessel.Oeffne(_e.Schluessel));
                ZeigeAnmelden();
            }
            catch (Exception e) when (Fehlertext.Bekannt(e))
            {
                ZeigeKoppeln();
                Melde(Fehlertext.Von(e), false);
            }
        }

        private void ZeigeAnmelden() => Zeige(new AnmeldeAnsicht(_api!, name => ZeigeListe(_api!, name), () =>
        {
            if (Rueckfragen.Frage("Neu verbinden?", "Dafür brauchen Sie einen neuen Kopplungstext vom Admin.", "Neu verbinden", "Abbrechen"))
                ZeigeKoppeln();
        }));

        private async Task Abmelden(string? grund = null)
        {
            _server = null;
            _ablauf?.Verwirf();
            _wartende.Clear();
            _liste = null;
            if (_api == null) return;
            ZeigeAnmelden();
            if (grund != null) Melde(grund, false);
            await _api.Abmelden();
        }

        // ── Liste ────────────────────────────────────────────────────────
        private async void ZeigeListe(IServer server, string name)
        {
            _server = server;
            _zuletzt = DateTime.UtcNow;
            // Der Ablauf überlebt das Abmelden, damit offene Bestätigungen nicht verloren gehen.
            if (_ablauf == null) _ablauf = new EinfuegeAblauf(server, _ziel, new Rueckfragen(), _e.Programm);
            _ablauf.Server = server;

            var abmelden = Stil.Knopf("Abmelden");
            abmelden.Visible = !_demo;
            abmelden.Click += async (_, __) => await Abmelden();
            var programm = Stil.Knopf("Programm neu wählen");
            programm.Click += (_, __) =>
            {
                _ablauf.Programm = "";
                MerkeProgramm();
                Melde("Beim nächsten Einfügen fragt Chairside wieder, welches Programm Ihre Ordinationssoftware ist.", true);
            };
            var leiste = Stil.Knopfreihe(programm, abmelden);
            leiste.Dock = DockStyle.Right;
            var oben = new Panel { Dock = DockStyle.Top, Height = 62, Padding = new Padding(24, 4, 16, 8) };
            var titel = Stil.Zeile("Bereit zum Einfügen", 15, true);
            titel.Location = new Point(24, 16);
            oben.Controls.Add(titel);
            oben.Controls.Add(leiste);

            _liste = new ListBox
            {
                Dock = DockStyle.Fill, DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = Font.Height * 2 + 20, BorderStyle = BorderStyle.None,
                BackColor = Stil.Hintergrund, IntegralHeight = false,
            };
            _liste.DrawItem += ZeichneZeile;
            _liste.SelectedIndexChanged += async (_, __) => { if (!_fuellt) await Waehle(); };
            var links = new Panel { Dock = DockStyle.Left, Width = 290, Padding = new Padding(8), BackColor = Stil.Hintergrund };
            links.Controls.Add(_liste);

            _kopf = Stil.Zeile("", 13, true);
            _kopf.AutoSize = false;
            _kopf.Dock = DockStyle.Top;
            _kopf.Height = 36;
            _text = new TextBox
            {
                Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, BackColor = Color.White,
                BorderStyle = BorderStyle.None, Font = Stil.Schrift(10.5f), TabStop = false,
            };
            _anleitung = Stil.Zeile("");
            _anleitung.AutoSize = false;
            _anleitung.Dock = DockStyle.Bottom;
            _anleitung.Height = 66;
            _anleitung.TextAlign = ContentAlignment.MiddleLeft;
            _anleitung.Padding = new Padding(8, 0, 8, 0);
            _bereiten = Stil.Knopf("Einfügen vorbereiten", true);
            _bereiten.Click += (_, __) => Bereite();
            _vonHand = Stil.Knopf("Steht schon in der Kartei …");
            _vonHand.Click += async (_, __) => await VonHand();
            var unten = Stil.Knopfreihe(_bereiten, _vonHand);
            unten.Dock = DockStyle.Bottom;
            unten.Padding = new Padding(0, 10, 0, 0);
            var rechts = new Panel { Dock = DockStyle.Fill, Padding = new Padding(24, 16, 24, 16), BackColor = Color.White };
            rechts.Controls.Add(_text);
            rechts.Controls.Add(_kopf);
            rechts.Controls.Add(_anleitung);
            rechts.Controls.Add(unten);

            var alles = new Panel { Dock = DockStyle.Fill };
            alles.Controls.Add(rechts);
            alles.Controls.Add(links);
            alles.Controls.Add(oben);
            Zeige(alles);
            Text = _demo ? Text : "Chairside Einfügehilfe – " + name;
            await Lade(false);
        }

        private void ZeichneZeile(object? sender, DrawItemEventArgs e)
        {
            if (e.Index < 0 || !(_liste!.Items[e.Index] is Uebergabe u)) return;
            var gewaehlt = (e.State & DrawItemState.Selected) != 0;
            using (var b = new SolidBrush(gewaehlt ? Stil.AkzentWeich : Stil.Hintergrund)) e.Graphics.FillRectangle(b, e.Bounds);
            var r = new Rectangle(e.Bounds.X + 12, e.Bounds.Y + 8, e.Bounds.Width - 20, Font.Height + 2);
            using (var fett = Stil.Schrift(10, true))
                TextRenderer.DrawText(e.Graphics, u.Name, fett, r, Stil.Text, TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            r.Y += Font.Height + 2;
            var stand = _ablauf!.Unbestaetigt.ContainsKey(u.BehandlungId)
                ? "Eingefügt, Bestätigung offen"
                : "Freigegeben " + (u.FreigegebenAm?.ToLocalTime().ToString("dd.MM., HH:mm") ?? "");
            TextRenderer.DrawText(e.Graphics, stand, Font, r, Stil.Gedaempft, TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
        }

        private async Task Lade(bool leise)
        {
            if (_laedt || _server == null || _liste == null) return;
            _laedt = true;
            try
            {
                if (_ablauf!.Unbestaetigt.Count > 0 && await _ablauf.BestaetigeOffene()) Melde("Bestätigung nachgeholt.", true);
                var neu = await _server.Wartende();
                if (_liste == null) return; // inzwischen abgemeldet
                var auswahl = (_liste.SelectedItem as Uebergabe)?.BehandlungId;
                if (neu.Select(u => u.BehandlungId).SequenceEqual(_wartende.Select(u => u.BehandlungId)) && _liste.Items.Count > 0) return;
                _wartende = neu;
                _fuellt = true; // ein neuer Eintrag in der Liste darf eine Vorbereitung nicht verwerfen
                _liste.Items.Clear();
                foreach (var u in neu) _liste.Items.Add(u);
                // Nichts von selbst auswählen: Um wen es geht, entscheidet ein Mensch.
                _liste.SelectedIndex = neu.FindIndex(u => u.BehandlungId == auswahl);
                _fuellt = false;
                if (_liste.SelectedIndex < 0) await Waehle();
            }
            catch (Exception e) when (Fehlertext.Bekannt(e))
            {
                await Fehler(e, leise);
            }
            finally
            {
                _laedt = false;
            }
        }

        private async Task Waehle()
        {
            var u = _liste?.SelectedItem as Uebergabe;
            if (_ablauf!.Vorbereitet?.BehandlungId != u?.BehandlungId) _ablauf.Verwirf();
            Beschrifte(u);
            _text!.Text = "";
            if (u == null || _server == null) return;
            try
            {
                var text = await _server.KarteiText(u.BehandlungId);
                if (_liste?.SelectedItem is Uebergabe j && j.BehandlungId == u.BehandlungId) _text.Text = text.Replace("\r\n", "\n").Replace("\n", "\r\n");
            }
            catch (Exception e) when (Fehlertext.Bekannt(e))
            {
                await Fehler(e, false);
            }
        }

        private void Beschrifte(Uebergabe? u)
        {
            if (_kopf == null) return;
            var bereit = u != null && _ablauf!.Vorbereitet?.BehandlungId == u.BehandlungId;
            _kopf.Text = u != null ? Rueckfragen.Person(u) : _wartende.Count == 0 ? "Nichts offen" : "Eintrag links auswählen";
            _bereiten!.Visible = _vonHand!.Visible = u != null;
            _bereiten.Enabled = _taste.Length > 0 && !bereit && !(u != null && _ablauf!.Unbestaetigt.ContainsKey(u.BehandlungId));
            _anleitung!.Text = bereit
                ? "Jetzt in der Ordinationssoftware die Kartei von " + u!.Name + " öffnen, ins Textfeld klicken und " + _taste + " drücken."
                : _wartende.Count == 0 ? "Freigegebene Einträge erscheinen hier von selbst." : "";
            _anleitung.BackColor = bereit ? Stil.GutFlaeche : Color.White;
            _anleitung.ForeColor = bereit ? Stil.GutText : Stil.Gedaempft;
        }

        private void Bereite()
        {
            if (!(_liste?.SelectedItem is Uebergabe u)) return;
            _ablauf!.Bereite(u);
            _meldung.Visible = false;
            Beschrifte(u);
        }

        private async Task VonHand()
        {
            if (!(_liste?.SelectedItem is Uebergabe u) || _server == null) return;
            if (!_ablauf!.Unbestaetigt.ContainsKey(u.BehandlungId))
            {
                if (!Rueckfragen.Frage("Steht der Eintrag schon in der Kartei?",
                        "Chairside nimmt den Eintrag von " + u.Name + " aus der Liste und löscht die Aufnahme dieser Behandlung.",
                        "Ja, steht drin", "Abbrechen")) return;
                _ablauf.Unbestaetigt[u.BehandlungId] = "von_hand";
            }
            _ablauf.Verwirf();
            Melde(await _ablauf.BestaetigeOffene() ? "Erledigt: " + u.Name : Ergebnistext(Ergebnis.BestaetigungOffen), true);
            await Lade(true);
        }

        // ── Einfügen ─────────────────────────────────────────────────────
        private async Task Einfuegen()
        {
            if (_server == null || _ablauf == null)
            {
                Nach("Bitte zuerst in Chairside anmelden.");
                return;
            }
            _zuletzt = DateTime.UtcNow;
            var name = _ablauf.Vorbereitet?.Name;
            try
            {
                var ergebnis = await _ablauf.Taste(_wartende);
                MerkeProgramm();
                if (ergebnis == Ergebnis.Fertig) Melde("Eingefügt und bestätigt: " + name, true);
                else if (ergebnis != Ergebnis.Abgebrochen) Nach(Ergebnistext(ergebnis));
                await Lade(true);
            }
            catch (Exception e) when (Fehlertext.Bekannt(e))
            {
                await Fehler(e, false);
                Nach(null);
            }
            Beschrifte(_liste?.SelectedItem as Uebergabe);
        }

        private string Ergebnistext(Ergebnis e)
        {
            switch (e)
            {
                case Ergebnis.NichtsVorbereitet: return "Bitte zuerst einen Eintrag auswählen und „Einfügen vorbereiten“ drücken.";
                case Ergebnis.VorbereitungAbgelaufen: return "Die Vorbereitung ist nach 5 Minuten abgelaufen. Bitte noch einmal vorbereiten.";
                case Ergebnis.FalschesFenster: return "Bitte zuerst in der Ordinationssoftware ins Textfeld klicken, dann " + _taste + " drücken.";
                case Ergebnis.FalschesProgramm: return "Nicht eingefügt: Das aktive Fenster gehört nicht zu Ihrer Ordinationssoftware (" + _ablauf!.Programm + ").";
                case Ergebnis.PatientPasstNicht: return "Nicht eingefügt: Die Nummer passt nicht. Bitte prüfen Sie, welche Kartei offen ist.";
                case Ergebnis.SchonErledigt: return "Dieser Eintrag wurde schon an einem anderen Gerät übernommen.";
                case Ergebnis.FensterGewechselt: return "Nicht eingefügt: Das Fenster hat gewechselt oder nimmt keine Eingabe an. Bitte noch einmal " + _taste + " drücken.";
                case Ergebnis.NichtAngekommen: return "Der Eintrag bleibt offen. Falls ein Teil des Textes in der Kartei steht, bitte dort zuerst löschen.";
                case Ergebnis.BestaetigungOffen: return "Der Eintrag steht in der Kartei, die Bestätigung an Chairside fehlt noch. Bitte nicht noch einmal einfügen.";
                default: return "";
            }
        }

        private void MerkeProgramm()
        {
            if (_e.Programm == _ablauf!.Programm) return;
            _e.Programm = _ablauf.Programm;
            if (!_demo) _e.Speichere(_pfad);
        }

        // ── Hilfen ───────────────────────────────────────────────────────
        private async Task Takt()
        {
            if (_server == null) return;
            if (!_demo && DateTime.UtcNow - _zuletzt > SperreNach) await Abmelden("Nach 15 Minuten ohne Eingabe abgemeldet.");
            else await Lade(true);
        }

        private async Task Fehler(Exception e, bool leise)
        {
            if (e is ApiFehler a && a.NeuAnmelden) await Abmelden("Bitte neu anmelden.");
            else if (!leise || e is System.Net.Http.HttpRequestException) Melde(Fehlertext.Von(e), false);
        }

        /// <summary>Meldung zeigen und Chairside nach vorne holen.</summary>
        private void Nach(string? text)
        {
            if (text != null) Melde(text, false);
            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
            Activate();
        }

        private void Melde(string text, bool gut)
        {
            _meldung.Text = text;
            _meldung.BackColor = gut ? Stil.GutFlaeche : Stil.OffenFlaeche;
            _meldung.ForeColor = gut ? Stil.GutText : Stil.OffenText;
            _meldung.Visible = true;
        }

        private void Zeige(Control c)
        {
            _meldung.Visible = false;
            foreach (var alt in _inhalt.Controls.Cast<Control>().ToList()) alt.Dispose();
            _inhalt.Controls.Clear();
            _inhalt.Controls.Add(c);
        }
    }

    /// <summary>Probe ohne Server: zwei erfundene Einträge, um das Einfügen in der Ordinationssoftware zu testen.</summary>
    internal sealed class ProbeServer : IServer
    {
        private readonly List<Uebergabe> _liste = new List<Uebergabe>
        {
            new Uebergabe { BehandlungId = "probe-1", Patientennummer = "0001", Name = "Platzhalter Anna", Geburtsjahr = 1980, FreigegebenAm = DateTimeOffset.Now },
            new Uebergabe { BehandlungId = "probe-2", Patientennummer = "0002", Name = "Platzhalter Bernd", Geburtsjahr = 1975, FreigegebenAm = DateTimeOffset.Now },
        };

        public Task<List<Uebergabe>> Wartende() => Task.FromResult(_liste.ToList());
        public Task<bool> WartetNoch(string bid) => Task.FromResult(_liste.Any(u => u.BehandlungId == bid));
        public Task<string> KarteiText(string bid) => Task.FromResult(
            "TESTEINTRAG AUS CHAIRSIDE, BITTE LÖSCHEN\nAnlass: Kontrolle (Platzhalter)\nBefund 36 MO: Füllung undicht\n" +
            "Therapie 36 MO: Kompositfüllung, Komposit\nUmlaute: ä ö ü ß – „Anführung“\nFolgetermin: in 6 Monaten, Kontrolle");

        public Task Bestaetige(string bid, string abgleich)
        {
            _liste.RemoveAll(u => u.BehandlungId == bid);
            return Task.CompletedTask;
        }
    }
}
