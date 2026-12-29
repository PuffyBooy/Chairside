using System;
using System.IO;
using System.Net.Http;
using System.Security.Cryptography;
using System.Threading.Tasks;
using Chairside.Kern;
using Xunit;

/// <summary>Gegen den echten Server (server/tests/windows_testserver.py). Ohne CHAIRSIDE_TEST_ORDNER übersprungen.</summary>
public sealed class MitServerFactAttribute : FactAttribute
{
    public MitServerFactAttribute()
    {
        if (ServerTests.Ordner == null) Skip = "CHAIRSIDE_TEST_ORDNER ist nicht gesetzt";
    }
}

public class ServerTests
{
    public static readonly string? Ordner = Environment.GetEnvironmentVariable("CHAIRSIDE_TEST_ORDNER");
#if NETFRAMEWORK
    private const string Datei = "kopplung-1.json";
#else
    private const string Datei = "kopplung-0.json";
#endif

    private static Kopplungstext Text() => Kopplungstext.Lies(File.ReadAllText(Path.Combine(Ordner!, Datei)));

    private static IGeraeteSchluessel Schluessel() => new EcSchluessel(ECDsa.Create(ECCurve.NamedCurves.nistP256));

    [MitServerFact]
    public async Task Koppeln_anmelden_lesen_bestaetigen()
    {
        var k = Text();
        using var api = new ApiClient(k.Server, k.CaSha256, "", Schluessel());
        await api.Kopple(k.Code);
        Assert.Contains(await api.Personen(), p => p.Kuerzel == "AS-B");

        var falsch = await Assert.ThrowsAsync<ApiFehler>(() => api.Anmelden("AS-B", "000111"));
        Assert.True(falsch.NeuAnmelden);
        var admin = await Assert.ThrowsAsync<ApiFehler>(() => api.Anmelden("ADMIN", "907153"));
        Assert.Equal("rolle_fehlt", admin.Code);
        Assert.False(api.Angemeldet);

        // Signatur-DER hängt von Zufallswerten ab (führende Nullen), deshalb mehrmals
        for (var i = 0; i < 20; i++) await api.Anmelden("AS-B", "735104");

        var liste = await api.Wartende();
        Assert.NotEmpty(liste);
        var u = liste[0];
        Assert.StartsWith("PLATZHALTER-", u.Patientennummer);
        Assert.Equal("Platzhalter Patient:in", u.Name);
        Assert.Equal(1980, u.Geburtsjahr);
        Assert.NotNull(u.FreigegebenAm);
        Assert.Contains("Befund", await api.KarteiText(u.BehandlungId));

        Assert.True(await api.WartetNoch(u.BehandlungId));
        await api.Bestaetige(u.BehandlungId, "nummer");
        Assert.False(await api.WartetNoch(u.BehandlungId));
        Assert.Equal(liste.Count - 1, (await api.Wartende()).Count);
        var nochmal = await Assert.ThrowsAsync<ApiFehler>(() => api.Bestaetige(u.BehandlungId, "nummer"));
        Assert.Equal(409, nochmal.Status);
        await api.Abmelden();
    }

    [MitServerFact]
    public async Task Fremdes_Zertifikat_wird_abgelehnt()
    {
        var k = Text();
        using var falscheCa = new ApiClient(k.Server, new string('0', 64), "", Schluessel());
        await Assert.ThrowsAsync<HttpRequestException>(() => falscheCa.Personen());
        // Richtige CA, aber ein Name, für den das Zertifikat nicht gilt
        using var falscherName = new ApiClient(k.Server.Replace("localhost", "127.0.0.2"), k.CaSha256, "", Schluessel());
        await Assert.ThrowsAsync<HttpRequestException>(() => falscherName.Personen());
    }
}

public class KopplungTests
{
    [Fact]
    public void Gueltiger_Text()
    {
        var k = Kopplungstext.Lies(" {\"server\":\"https://praxis.local:8443\",\"code\":\"ABC\",\"ca_sha256\":\"" + new string('A', 64) + "\"} ");
        Assert.Equal(new string('a', 64), k.CaSha256);
    }

    [Theory]
    [InlineData("")]
    [InlineData("hallo")]
    [InlineData("{}")]
    [InlineData("{\"server\":\"http://praxis.local\",\"code\":\"ABC\",\"ca_sha256\":\"00\"}")]
    [InlineData("{\"server\":\"https://praxis.local\",\"code\":\"ABC\",\"ca_sha256\":null}")]
    public void Ungueltiger_Text(string text) => Assert.Throws<FormatException>(() => Kopplungstext.Lies(text));
}
