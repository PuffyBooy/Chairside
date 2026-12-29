using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace Chairside.Kern
{
    /// <summary>
    /// Vergleicht den vorbereiteten Eintrag mit der Kartei, die in der Ordinationssoftware offen ist.
    /// Automatisch gilt nur: Nummer UND voller Name stehen im Fenstertitel. Alles andere muss ein Mensch abtippen.
    /// Der Fensterinhalt zählt bewusst nicht: Dort können Listen mit vielen Patient:innen stehen.
    /// </summary>
    public static class PatientAbgleich
    {
        private static readonly HashSet<string> Titel = new HashSet<string>
            { "dr", "mag", "ing", "dipl", "prof", "di", "ddr", "msc", "bsc", "ma", "ba", "med", "dent", "univ", "herr", "frau" };

        public static bool TitelPasst(string fenstertitel, Uebergabe u) =>
            EnthaeltNummer(fenstertitel, u.Patientennummer) && EnthaeltName(fenstertitel, u.Name);

        public static bool NummerPasst(string eingabe, string nummer)
        {
            var a = Nummer(eingabe);
            return a.Length > 0 && a == Nummer(nummer);
        }

        /// <summary>Anderer wartender Eintrag, dessen Name im Titel steht (Hinweis auf die falsche Kartei).</summary>
        public static Uebergabe? AnderePerson(string fenstertitel, Uebergabe gewaehlt, IEnumerable<Uebergabe> wartende) =>
            EnthaeltName(fenstertitel, gewaehlt.Name)
                ? null
                : wartende.FirstOrDefault(w => Nummer(w.Patientennummer) != Nummer(gewaehlt.Patientennummer)
                                               && EnthaeltName(fenstertitel, w.Name));

        /// <summary>Titel ohne Uhrzeit, damit eine mitlaufende Uhr nicht als Fensterwechsel zählt.</summary>
        public static string OhneUhrzeit(string titel) => Regex.Replace(titel ?? "", @"\b\d{1,2}:\d{2}(:\d{2})?\b", "");

        private static bool EnthaeltNummer(string text, string nummer)
        {
            var n = (nummer ?? "").Trim();
            // Ganze Nummer, nicht als Teil einer längeren Nummer, eines Datums oder einer Version
            return n.Length > 0 && Regex.IsMatch(text ?? "",
                @"(?<![\p{L}\p{N}])(?<!\p{N}[.,:/\-])" + Regex.Escape(n) + @"(?![\p{L}\p{N}])(?![.,:/\-]\p{N})",
                RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        }

        private static bool EnthaeltName(string text, string name)
        {
            var gesucht = Woerter(name).Where(w => w.Length > 1 && !Titel.Contains(w)).ToList();
            var vorhanden = new HashSet<string>(Woerter(text));
            return gesucht.Count >= 2 && gesucht.All(vorhanden.Contains);
        }

        private static IEnumerable<string> Woerter(string text)
        {
            var t = (text ?? "").ToLowerInvariant().Replace("ä", "ae").Replace("ö", "oe").Replace("ü", "ue").Replace("ß", "ss");
            var b = new StringBuilder();
            foreach (var z in t.Normalize(NormalizationForm.FormD))
                if (CharUnicodeInfo.GetUnicodeCategory(z) != UnicodeCategory.NonSpacingMark) b.Append(z);
            return Regex.Split(b.ToString(), @"[^\p{L}\p{N}]+").Where(w => w.Length > 0);
        }

        private static string Nummer(string text)
        {
            var t = Regex.Replace(text ?? "", @"\s", "").ToUpperInvariant();
            return t.Length > 0 && t.All(z => z >= '0' && z <= '9') ? t.TrimStart('0').PadLeft(1, '0') : t;
        }
    }
}
