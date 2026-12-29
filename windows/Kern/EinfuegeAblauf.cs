using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Chairside.Kern
{
    public sealed class Fenster
    {
        public IntPtr Handle;
        public string Titel = "";
        public string Programm = ""; // Name der EXE ohne Endung
        public bool IstChairside;
    }

    public interface IZiel
    {
        Fenster? Vordergrund();
        /// <summary>Holt das Fenster nach vorne, prüft mit <paramref name="nochRichtig"/> und fügt erst dann ein.</summary>
        Task<bool> FuegeEin(Fenster ziel, string text, Func<Fenster, bool> nochRichtig);
    }

    public interface IRueckfragen
    {
        bool IstOrdinationssoftware(Fenster f);
        /// <summary>Patientennummer aus der Ordinationssoftware abtippen; null = abgebrochen.</summary>
        string? NummerAbtippen(Uebergabe u, Uebergabe? anderePerson, bool vorigeFalsch);
        bool IstAngekommen(Uebergabe u);
    }

    public enum Ergebnis
    {
        NichtsVorbereitet, VorbereitungAbgelaufen, FalschesFenster, FalschesProgramm, Abgebrochen,
        PatientPasstNicht, SchonErledigt, FensterGewechselt, NichtAngekommen, BestaetigungOffen, Fertig,
    }

    /// <summary>Der ganze Weg vom Tastendruck bis zur Bestätigung, ohne Windows-Aufrufe und damit testbar.</summary>
    public sealed class EinfuegeAblauf
    {
        public static readonly TimeSpan Gueltig = TimeSpan.FromMinutes(5);
        private const int Versuche = 3;

        private readonly IZiel _ziel;
        private readonly IRueckfragen _fragen;
        private readonly Func<DateTime> _uhr;
        private DateTime _seit;
        private bool _laeuft;

        public IServer Server { get; set; }
        public string Programm { get; set; }
        public Uebergabe? Vorbereitet { get; private set; }

        /// <summary>Eingefügt, aber die Bestätigung am Server fehlt noch (Netz weg). Nicht noch einmal einfügen.</summary>
        public Dictionary<string, string> Unbestaetigt { get; } = new Dictionary<string, string>();

        public EinfuegeAblauf(IServer server, IZiel ziel, IRueckfragen fragen, string programm, Func<DateTime>? uhr = null)
        {
            Server = server;
            _ziel = ziel;
            _fragen = fragen;
            Programm = programm;
            _uhr = uhr ?? (() => DateTime.UtcNow);
        }

        public void Bereite(Uebergabe u)
        {
            Vorbereitet = u;
            _seit = _uhr();
        }

        public void Verwirf() => Vorbereitet = null;

        public async Task<Ergebnis> Taste(IReadOnlyCollection<Uebergabe> wartende)
        {
            if (_laeuft) return Ergebnis.Abgebrochen;
            _laeuft = true;
            try { return await Ausfuehren(wartende); }
            finally { _laeuft = false; }
        }

        private async Task<Ergebnis> Ausfuehren(IReadOnlyCollection<Uebergabe> wartende)
        {
            var u = Vorbereitet;
            if (u == null) return Ergebnis.NichtsVorbereitet;
            if (_uhr() - _seit > Gueltig)
            {
                Verwirf();
                return Ergebnis.VorbereitungAbgelaufen;
            }
            if (Unbestaetigt.ContainsKey(u.BehandlungId)) return Ergebnis.BestaetigungOffen;

            // Das Zielfenster zuerst festhalten, noch vor jeder Netzanfrage.
            var f = _ziel.Vordergrund();
            if (f == null || f.IstChairside) return Ergebnis.FalschesFenster;
            if (Programm.Length == 0)
            {
                if (!_fragen.IstOrdinationssoftware(f)) return Ergebnis.Abgebrochen;
                Programm = f.Programm;
            }
            else if (!string.Equals(Programm, f.Programm, StringComparison.OrdinalIgnoreCase))
            {
                return Ergebnis.FalschesProgramm;
            }

            // Text und Stand frisch vom Server: Ein anderer PC kann den Eintrag schon eingefügt haben.
            if (!await Server.WartetNoch(u.BehandlungId))
            {
                Verwirf();
                return Ergebnis.SchonErledigt;
            }
            var text = await Server.KarteiText(u.BehandlungId);

            Func<Fenster, bool> nochRichtig;
            string abgleich;
            if (PatientAbgleich.TitelPasst(f.Titel, u))
            {
                abgleich = "fenstertitel";
                nochRichtig = jetzt => PatientAbgleich.TitelPasst(jetzt.Titel, u);
            }
            else
            {
                var andere = PatientAbgleich.AnderePerson(f.Titel, u, wartende);
                var richtig = false;
                for (var i = 0; i < Versuche && !richtig; i++)
                {
                    var eingabe = _fragen.NummerAbtippen(u, andere, i > 0);
                    if (eingabe == null) return Ergebnis.Abgebrochen;
                    richtig = PatientAbgleich.NummerPasst(eingabe, u.Patientennummer);
                }
                if (!richtig)
                {
                    Verwirf();
                    return Ergebnis.PatientPasstNicht;
                }
                abgleich = "nummer";
                var titel = PatientAbgleich.OhneUhrzeit(f.Titel);
                nochRichtig = jetzt => PatientAbgleich.OhneUhrzeit(jetzt.Titel) == titel;
            }

            if (!await _ziel.FuegeEin(f, Windowszeilen(text), nochRichtig)) return Ergebnis.FensterGewechselt;

            Verwirf(); // nie zweimal aus einer Vorbereitung
            if (!_fragen.IstAngekommen(u)) return Ergebnis.NichtAngekommen;
            Unbestaetigt[u.BehandlungId] = abgleich;
            return await BestaetigeOffene() ? Ergebnis.Fertig : Ergebnis.BestaetigungOffen;
        }

        /// <summary>Holt fehlende Bestätigungen nach. true = keine mehr offen.</summary>
        public async Task<bool> BestaetigeOffene()
        {
            foreach (var e in new List<KeyValuePair<string, string>>(Unbestaetigt))
            {
                try
                {
                    await Server.Bestaetige(e.Key, e.Value);
                }
                catch (ApiFehler x) when (x.Status == 409)
                {
                    // schon bestätigt, z. B. an einem anderen Gerät
                }
                catch (Exception x) when (x is ApiFehler || x is System.Net.Http.HttpRequestException || x is TaskCanceledException)
                {
                    return false;
                }
                Unbestaetigt.Remove(e.Key);
            }
            return true;
        }

        private static string Windowszeilen(string t) => t.Replace("\r\n", "\n").Replace("\n", "\r\n");
    }
}
