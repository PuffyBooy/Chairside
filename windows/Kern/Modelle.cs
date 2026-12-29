using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;

namespace Chairside.Kern
{
    /// <summary>JSON mit Bordmitteln, damit das Programm eine einzige Datei ohne Zusatz-DLLs bleibt.</summary>
    public static class Json
    {
        public static T Lies<T>(string text)
        {
            using (var s = new MemoryStream(Encoding.UTF8.GetBytes(text)))
            {
                object? wert = new DataContractJsonSerializer(typeof(T)).ReadObject(s);
                if (wert == null) throw new SerializationException("Leere Antwort");
                return (T)wert;
            }
        }

        public static string Schreib<T>(T wert)
        {
            using (var s = new MemoryStream())
            {
                new DataContractJsonSerializer(typeof(T)).WriteObject(s, wert);
                return Encoding.UTF8.GetString(s.ToArray());
            }
        }
    }

    /// <summary>Kopplungstext aus Chairside (Inhalt des QR-Codes).</summary>
    [DataContract]
    public sealed class Kopplungstext
    {
        [DataMember(Name = "server")] public string Server = "";
        [DataMember(Name = "code")] public string Code = "";
        [DataMember(Name = "ca_sha256")] public string CaSha256 = "";

        public static Kopplungstext Lies(string text)
        {
            Kopplungstext k;
            try
            {
                k = Json.Lies<Kopplungstext>((text ?? "").Trim());
            }
            catch (Exception e) when (e is SerializationException || e is FormatException || e is System.Xml.XmlException)
            {
                throw new FormatException("Das ist kein Kopplungstext aus Chairside.");
            }
            if (!Uri.TryCreate(k.Server, UriKind.Absolute, out var url) || url.Scheme != "https")
                throw new FormatException("Im Kopplungstext fehlt eine https-Adresse.");
            k.CaSha256 = (k.CaSha256 ?? "").Replace(":", "").Trim().ToLowerInvariant();
            if (k.CaSha256.Length != 64) throw new FormatException("Im Kopplungstext fehlt der Fingerabdruck.");
            if (string.IsNullOrWhiteSpace(k.Code)) throw new FormatException("Im Kopplungstext fehlt der Code.");
            return k;
        }
    }

    /// <summary>Lokale Einstellungen. Keine Patientendaten, keine PIN, kein Schlüssel.</summary>
    [DataContract]
    public sealed class Einstellungen
    {
        [DataMember(Name = "server")] public string Server = "";
        [DataMember(Name = "ca_sha256")] public string CaSha256 = "";
        [DataMember(Name = "geraet_id")] public string GeraetId = "";
        [DataMember(Name = "schluessel")] public string Schluessel = "";
        [DataMember(Name = "programm")] public string Programm = "";

        public bool Gekoppelt => !string.IsNullOrEmpty(GeraetId);

        public static Einstellungen Lade(string pfad)
        {
            try
            {
                return File.Exists(pfad) ? Json.Lies<Einstellungen>(File.ReadAllText(pfad)) : new Einstellungen();
            }
            catch (Exception e) when (e is SerializationException || e is System.Xml.XmlException)
            {
                return new Einstellungen(); // beschädigte Datei: neu koppeln
            }
        }

        public void Speichere(string pfad)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(pfad)!);
            File.WriteAllText(pfad, Json.Schreib(this));
        }
    }

    [DataContract]
    public sealed class Person
    {
        [DataMember(Name = "kuerzel")] public string Kuerzel = "";
        [DataMember(Name = "anzeigename")] public string Anzeigename = "";
        public override string ToString() => Anzeigename;
    }

    [DataContract]
    public sealed class BehandlungDto
    {
        [DataMember(Name = "id")] public string Id = "";
        [DataMember(Name = "status")] public string Status = "";
        [DataMember(Name = "status_seit")] public string StatusSeit = "";
        [DataMember(Name = "patient_id")] public string PatientId = "";
    }

    [DataContract]
    public sealed class PatientDto
    {
        [DataMember(Name = "id")] public string Id = "";
        [DataMember(Name = "externe_id")] public string ExterneId = "";
        [DataMember(Name = "anzeigename")] public string? Anzeigename = "";
        [DataMember(Name = "geburtsjahr")] public int? Geburtsjahr;
    }

    [DataContract]
    public sealed class KarteiDto
    {
        [DataMember(Name = "freigegeben")] public bool Freigegeben;
        [DataMember(Name = "text")] public string Text = "";
    }

    /// <summary>Ein freigegebener Eintrag, der noch nicht in der Ordinationssoftware steht.</summary>
    public sealed class Uebergabe
    {
        public string BehandlungId = "";
        public string Patientennummer = "";
        public string Name = "";
        public int? Geburtsjahr;
        public DateTimeOffset? FreigegebenAm;
        public override string ToString() => Name; // liest auch der Bildschirmvorleser
    }

    /// <summary>Was die Einfügehilfe vom Chairside-Server braucht.</summary>
    public interface IServer
    {
        System.Threading.Tasks.Task<List<Uebergabe>> Wartende();
        System.Threading.Tasks.Task<bool> WartetNoch(string behandlungId);
        System.Threading.Tasks.Task<string> KarteiText(string behandlungId);
        System.Threading.Tasks.Task Bestaetige(string behandlungId, string abgleich);
    }
}
