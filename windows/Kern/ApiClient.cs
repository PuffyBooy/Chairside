using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Runtime.Serialization;
using System.Text;
using System.Threading.Tasks;

namespace Chairside.Kern
{
    public sealed class ApiFehler : Exception
    {
        public int Status { get; }
        public string Code { get; }
        public ApiFehler(int status, string code, string titel) : base(titel) { Status = status; Code = code; }
        public bool NeuAnmelden => Status == 401;
    }

    [DataContract]
    internal sealed class ProblemDto
    {
        [DataMember(Name = "code")] public string? Code = "";
        [DataMember(Name = "title")] public string? Titel = "";
    }

    [DataContract]
    internal sealed class KoppelnAnfrage
    {
        [DataMember(Name = "code")] public string Code = "";
        [DataMember(Name = "public_key")] public string PublicKey = "";
    }

    [DataContract]
    internal sealed class KoppelnAntwort
    {
        [DataMember(Name = "geraet_id")] public string GeraetId = "";
        [DataMember(Name = "typ")] public string Typ = "";
    }

    [DataContract]
    internal sealed class ChallengeDto
    {
        [DataMember(Name = "geraet_id", EmitDefaultValue = false)] public string? GeraetId = null;
        [DataMember(Name = "challenge", EmitDefaultValue = false)] public string? Challenge = null;
    }

    [DataContract]
    internal sealed class PinAnfrage
    {
        [DataMember(Name = "geraet_id")] public string GeraetId = "";
        [DataMember(Name = "kuerzel")] public string Kuerzel = "";
        [DataMember(Name = "pin")] public string Pin = "";
        [DataMember(Name = "challenge")] public string Challenge = "";
        [DataMember(Name = "geraete_signatur")] public string Signatur = "";
    }

    [DataContract]
    internal sealed class AnmeldeAntwort
    {
        [DataMember(Name = "token")] public string Token = "";
        [DataMember(Name = "anzeigename")] public string Anzeigename = "";
        [DataMember(Name = "rollen")] public List<string> Rollen = new List<string>();
    }

    [DataContract]
    internal sealed class BestaetigenAnfrage
    {
        [DataMember(Name = "adapter")] public string Adapter = "windows_helfer";
        [DataMember(Name = "abgleich")] public string Abgleich = "";
    }

    /// <summary>REST-Client für den Chairside-Server im Praxisnetz.</summary>
    public sealed class ApiClient : IServer, IDisposable
    {
        private readonly HttpClient _http;
        private readonly IGeraeteSchluessel _schluessel;
        private readonly Dictionary<string, PatientDto> _patienten = new Dictionary<string, PatientDto>();
        private readonly Dictionary<string, string> _idempotenz = new Dictionary<string, string>();
        private string? _token;

        public string GeraetId { get; private set; }
        public bool Angemeldet => _token != null;

        public ApiClient(string server, string caSha256, string geraetId, IGeraeteSchluessel schluessel)
        {
            GeraetId = geraetId;
            _schluessel = schluessel;
            var handler = new HttpClientHandler
            {
                UseProxy = false, // Server steht im Praxisnetz, Patientendaten nie über einen Proxy
                AllowAutoRedirect = false,
                ServerCertificateCustomValidationCallback = (_, c, kette, f) => Zertifikat.Pruefe(c, kette, f, caSha256),
            };
            _http = new HttpClient(handler)
            {
                BaseAddress = new Uri(server.TrimEnd('/') + "/api/v1/"),
                Timeout = TimeSpan.FromSeconds(15),
            };
        }

        public void Dispose() => _http.Dispose();

        public async Task Kopple(string code)
        {
            var a = await Sende<KoppelnAntwort>(HttpMethod.Post, "geraete/koppeln", Json.Schreib(new KoppelnAnfrage
            {
                Code = code.Trim(), PublicKey = Convert.ToBase64String(_schluessel.OeffentlichDer()),
            })).ConfigureAwait(false);
            // iPad-Codes gelten nur für einen Raum und sperren nach kurzer Zeit; für den PC braucht es einen Mac-Code.
            if (a.Typ != "mac")
                throw new ApiFehler(422, "geraetetyp", "Dieser Code ist für ein iPad. Bitte einen Code für „Mac“ erzeugen.");
            GeraetId = a.GeraetId;
        }

        public Task<List<Person>> Personen() =>
            Sende<List<Person>>(HttpMethod.Get, "anmelden/kacheln?geraet_id=" + Uri.EscapeDataString(GeraetId));

        public async Task<string> Anmelden(string kuerzel, string pin)
        {
            Vergiss();
            var c = await Sende<ChallengeDto>(HttpMethod.Post, "anmelden/challenge",
                Json.Schreib(new ChallengeDto { GeraetId = GeraetId })).ConfigureAwait(false);
            var signatur = _schluessel.Signiere(Encoding.UTF8.GetBytes("chairside-anmelden|" + c.Challenge));
            var a = await Sende<AnmeldeAntwort>(HttpMethod.Post, "anmelden/pin", Json.Schreib(new PinAnfrage
            {
                GeraetId = GeraetId, Kuerzel = kuerzel, Pin = pin, Challenge = c.Challenge!,
                Signatur = Convert.ToBase64String(signatur),
            })).ConfigureAwait(false);
            _token = a.Token;
            if (!a.Rollen.Contains("arzt") && !a.Rollen.Contains("assistenz"))
            {
                await Abmelden().ConfigureAwait(false);
                throw new ApiFehler(403, "rolle_fehlt", "Einträge einfügen dürfen nur Ärzt:innen und Assistenz.");
            }
            return a.Anzeigename;
        }

        public async Task Abmelden()
        {
            try
            {
                if (_token != null) await Text(HttpMethod.Post, "abmelden").ConfigureAwait(false);
            }
            catch (Exception e) when (e is ApiFehler || e is HttpRequestException || e is TaskCanceledException)
            {
                // Lokal ist die Sitzung trotzdem beendet; am Server läuft sie von selbst ab.
            }
            finally
            {
                Vergiss();
            }
        }

        private void Vergiss()
        {
            _token = null;
            _patienten.Clear();
        }

        public async Task<List<Uebergabe>> Wartende()
        {
            var liste = new List<Uebergabe>();
            foreach (var b in await Sende<List<BehandlungDto>>(HttpMethod.Get, "behandlungen?status=uebergabe").ConfigureAwait(false))
            {
                if (!_patienten.TryGetValue(b.PatientId, out var p))
                {
                    p = await Sende<PatientDto>(HttpMethod.Get, "patienten/" + b.PatientId).ConfigureAwait(false);
                    _patienten[b.PatientId] = p;
                }
                liste.Add(new Uebergabe
                {
                    BehandlungId = b.Id, Patientennummer = p.ExterneId, Name = p.Anzeigename ?? "", Geburtsjahr = p.Geburtsjahr,
                    FreigegebenAm = DateTimeOffset.TryParse(b.StatusSeit, CultureInfo.InvariantCulture,
                        DateTimeStyles.AssumeUniversal, out var t) ? t : (DateTimeOffset?)null,
                });
            }
            return liste;
        }

        public async Task<bool> WartetNoch(string bid) =>
            (await Sende<BehandlungDto>(HttpMethod.Get, "behandlungen/" + bid).ConfigureAwait(false)).Status == "uebergabe";

        public async Task<string> KarteiText(string bid)
        {
            var k = await Sende<KarteiDto>(HttpMethod.Get, "behandlungen/" + bid + "/kartei-text").ConfigureAwait(false);
            if (!k.Freigegeben) throw new ApiFehler(409, "nicht_freigegeben", "Der Eintrag ist nicht freigegeben.");
            return k.Text;
        }

        public async Task Bestaetige(string bid, string abgleich)
        {
            // Gleicher Schlüssel bei Wiederholung: Ging nur die Antwort verloren, ist der zweite Versuch kein Fehler.
            if (!_idempotenz.TryGetValue(bid, out var key)) _idempotenz[bid] = key = Guid.NewGuid().ToString();
            await Text(HttpMethod.Post, "behandlungen/" + bid + "/uebergabe/bestaetigen",
                Json.Schreib(new BestaetigenAnfrage { Abgleich = abgleich }), key).ConfigureAwait(false);
            _idempotenz.Remove(bid);
        }

        private async Task<T> Sende<T>(HttpMethod m, string pfad, string? json = null) =>
            Json.Lies<T>(await Text(m, pfad, json).ConfigureAwait(false));

        private async Task<string> Text(HttpMethod m, string pfad, string? json = null, string? idempotenz = null)
        {
            using (var r = new HttpRequestMessage(m, pfad))
            {
                if (_token != null) r.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _token);
                if (idempotenz != null) r.Headers.Add("Idempotency-Key", idempotenz);
                if (json != null) r.Content = new StringContent(json, Encoding.UTF8, "application/json");
                using (var a = await _http.SendAsync(r).ConfigureAwait(false))
                {
                    var text = await a.Content.ReadAsStringAsync().ConfigureAwait(false);
                    if (a.StatusCode == HttpStatusCode.OK) return text;
                    ProblemDto p;
                    try { p = Json.Lies<ProblemDto>(text); }
                    catch (Exception e) when (e is SerializationException || e is System.Xml.XmlException) { p = new ProblemDto(); }
                    var titel = string.IsNullOrEmpty(p.Titel) ? "Der Server meldet Fehler " + (int)a.StatusCode + "." : p.Titel!;
                    throw new ApiFehler((int)a.StatusCode, p.Code ?? "", titel);
                }
            }
        }
    }
}
