using System;
using System.Drawing;
using System.Windows.Forms;
using Chairside.Kern;

namespace Chairside.Einfuegen
{
    /// <summary>Die Rückfragen beim Einfügen. Immer im Vordergrund, weil gerade die Ordinationssoftware offen ist.</summary>
    internal sealed class Rueckfragen : IRueckfragen
    {
        private const int Breite = 440;

        public bool IstOrdinationssoftware(Fenster f)
        {
            var s = Stil.Spalte(Breite);
            s.Controls.Add(Stil.Zeile("Ist das Ihre Ordinationssoftware?", 13, true));
            s.Controls.Add(Umbruch("Programm: " + f.Programm + "\nFenster: " + f.Titel));
            s.Controls.Add(Umbruch("Chairside merkt sich das Programm und fügt danach nur noch dort ein.", true));
            return JaNein(s, "Ja, hier einfügen", "Nein");
        }

        public string? NummerAbtippen(Uebergabe u, Uebergabe? andere, bool vorigeFalsch)
        {
            var s = Stil.Spalte(Breite);
            s.Controls.Add(Stil.Zeile("Ist die richtige Kartei offen?", 13, true));
            // Die Nummer steht hier absichtlich nicht: Sie soll aus der offenen Kartei kommen.
            s.Controls.Add(Umbruch("Der Eintrag gehört zu " + Person(u) + "."));
            if (andere != null) s.Controls.Add(Warnung("Offen ist anscheinend die Kartei von " + andere.Name + "."));
            if (vorigeFalsch) s.Controls.Add(Warnung("Diese Nummer passt nicht zu " + u.Name + ". Bitte prüfen Sie, welche Kartei offen ist."));
            s.Controls.Add(Umbruch("Patientennummer aus der Ordinationssoftware abtippen:"));
            var feld = new TextBox { Width = 220, Font = Stil.Schrift(13), Margin = new Padding(0, 0, 0, 8) };
            s.Controls.Add(feld);
            return JaNein(s, "Prüfen und einfügen", "Abbrechen", feld) ? feld.Text : null;
        }

        public bool IstAngekommen(Uebergabe u)
        {
            var s = Stil.Spalte(Breite);
            s.Controls.Add(Stil.Zeile("Steht der Eintrag in der Kartei?", 13, true));
            s.Controls.Add(Umbruch("Bitte kurz nachsehen: vollständig und bei " + Person(u) + "."));
            s.Controls.Add(Umbruch("Mit „Ja“ löscht Chairside die Aufnahme dieser Behandlung.", true));
            // Enter löst hier nichts aus: „Ja“ löscht die Aufnahme und soll ein bewusster Klick sein.
            return JaNein(s, "Ja, steht drin", "Nein", null, false);
        }

        public static bool Frage(string titel, string text, string ja, string nein)
        {
            var s = Stil.Spalte(Breite);
            s.Controls.Add(Stil.Zeile(titel, 13, true));
            s.Controls.Add(Umbruch(text));
            return JaNein(s, ja, nein, null, false);
        }

        public static string Person(Uebergabe u) => u.Name + (u.Geburtsjahr is int j ? " (Jahrgang " + j + ")" : "");

        private static bool JaNein(FlowLayoutPanel s, string ja, string nein, Control? fokus = null, bool enterIstJa = true)
        {
            var j = Stil.Knopf(ja, true);
            var n = Stil.Knopf(nein);
            j.DialogResult = DialogResult.OK;
            n.DialogResult = DialogResult.Cancel;
            s.Controls.Add(Stil.Knopfreihe(j, n));
            using (var f = Stil.Dialog("Chairside", s))
            {
                f.TopMost = true;
                if (enterIstJa) f.AcceptButton = j;
                f.CancelButton = n;
                f.Shown += (_, __) =>
                {
                    f.Activate();
                    if (fokus != null) fokus.Focus();
                    else if (!enterIstJa) f.ActiveControl = null;
                };
                return f.ShowDialog() == DialogResult.OK;
            }
        }

        public static Label Umbruch(string text, bool gedaempft = false)
        {
            var l = Stil.Zeile(text, 10, false, gedaempft);
            l.MaximumSize = new Size(Breite - 48, 0);
            return l;
        }

        private static Label Warnung(string text)
        {
            var l = Umbruch(text);
            l.BackColor = Stil.OffenFlaeche;
            l.ForeColor = Stil.OffenText;
            l.Padding = new Padding(8);
            return l;
        }
    }

    /// <summary>Einmalig pro PC: Kopplungstext aus Chairside einfügen.</summary>
    internal sealed class KoppelnAnsicht : UserControl
    {
        public KoppelnAnsicht(Func<Kopplungstext, System.Threading.Tasks.Task> koppeln)
        {
            var s = Stil.Spalte(520);
            s.Controls.Add(Stil.Zeile("Diesen PC mit Chairside verbinden", 15, true));
            s.Controls.Add(Rueckfragen.Umbruch("In Chairside als Admin „Räume & Geräte“ öffnen, „Gerät koppeln“, „Mac Zentrale“ wählen " +
                                               "und den Kopplungstext kopieren. Der Text gilt 10 Minuten."));
            var feld = new TextBox { Multiline = true, Width = 460, Height = 90, Font = Stil.Schrift(), Margin = new Padding(0, 0, 0, 8) };
            var knopf = Stil.Knopf("Verbinden", true);
            var meldung = Rueckfragen.Umbruch("");
            knopf.Click += async (_, __) =>
            {
                knopf.Enabled = false;
                meldung.Text = "";
                try { await koppeln(Kopplungstext.Lies(feld.Text)); }
                catch (Exception e) when (Fehlertext.Bekannt(e)) { meldung.Text = Fehlertext.Von(e); }
                finally { knopf.Enabled = true; }
            };
            s.Controls.AddRange(new Control[] { feld, meldung, Stil.Knopfreihe(knopf) });
            Controls.Add(s);
            Dock = DockStyle.Fill;
            BackColor = Color.White;
        }
    }

    internal sealed class AnmeldeAnsicht : UserControl
    {
        private readonly ComboBox _person = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 320, Font = Stil.Schrift(11), Margin = new Padding(0, 0, 0, 12) };
        private readonly TextBox _pin = new TextBox { UseSystemPasswordChar = true, Width = 160, Font = Stil.Schrift(13), MaxLength = 12, Margin = new Padding(0, 0, 0, 8) };
        private readonly Label _meldung = Rueckfragen.Umbruch("");
        private readonly Button _knopf = Stil.Knopf("Anmelden", true);
        private readonly ApiClient _api;

        public AnmeldeAnsicht(ApiClient api, Action<string> angemeldet, Action trennen)
        {
            _api = api;
            var s = Stil.Spalte(520);
            var neu = Stil.Knopf("Neu verbinden …");
            s.Controls.Add(Stil.Zeile("Anmelden", 15, true));
            s.Controls.Add(Stil.Zeile("Person"));
            s.Controls.Add(_person);
            s.Controls.Add(Stil.Zeile("PIN"));
            s.Controls.Add(_pin);
            s.Controls.Add(_meldung);
            s.Controls.Add(Stil.Knopfreihe(_knopf, neu));
            Controls.Add(s);
            Dock = DockStyle.Fill;
            BackColor = Color.White;

            neu.Click += (_, __) => trennen();
            _pin.KeyDown += (_, e) => { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; _knopf.PerformClick(); } };
            _knopf.Click += async (_, __) =>
            {
                if (_person.Items.Count == 0) { await LadePersonen(); return; }
                if (!(_person.SelectedItem is Person p)) return;
                _knopf.Enabled = false;
                _meldung.Text = "";
                try { angemeldet(await _api.Anmelden(p.Kuerzel, _pin.Text)); }
                catch (Exception e) when (Fehlertext.Bekannt(e)) { _meldung.Text = Fehlertext.Von(e); }
                finally { _pin.Clear(); _knopf.Enabled = true; }
            };
            Load += async (_, __) => await LadePersonen();
        }

        private async System.Threading.Tasks.Task LadePersonen()
        {
            _meldung.Text = "";
            try
            {
                var personen = await _api.Personen();
                _person.Items.Clear();
                foreach (var p in personen) _person.Items.Add(p);
                if (_person.Items.Count > 0) _person.SelectedIndex = 0;
                _knopf.Text = "Anmelden";
                _pin.Focus();
            }
            catch (Exception e) when (Fehlertext.Bekannt(e))
            {
                _meldung.Text = Fehlertext.Von(e);
                _knopf.Text = "Noch einmal versuchen";
            }
        }
    }

    internal static class Fehlertext
    {
        public static bool Bekannt(Exception e) =>
            e is ApiFehler || e is System.Net.Http.HttpRequestException || e is System.Threading.Tasks.TaskCanceledException
            || e is FormatException || e is System.Security.Cryptography.CryptographicException
            || e is System.Runtime.Serialization.SerializationException;

        public static string Von(Exception e)
        {
            if (e is ApiFehler || e is FormatException) return e.Message;
            if (e is System.Security.Cryptography.CryptographicException)
                return "Der Geräteschlüssel lässt sich nicht verwenden. Bitte neu verbinden.";
            if (e is System.Net.Http.HttpRequestException && e.InnerException is System.Net.WebException w
                && w.Status == System.Net.WebExceptionStatus.TrustFailure)
                return "Das ist nicht der gekoppelte Chairside-Server (Zertifikat passt nicht).";
            return "Der Chairside-Server ist nicht erreichbar. Läuft er, und ist der PC im Praxisnetz?";
        }
    }
}
