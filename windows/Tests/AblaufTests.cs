using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading.Tasks;
using Chairside.Kern;
using Xunit;

public class AblaufTests : IServer, IZiel, IRueckfragen
{
    private readonly Uebergabe _anna = new Uebergabe { BehandlungId = "b1", Patientennummer = "1234", Name = "Anna Platzhalter" };
    private readonly Uebergabe _bernd = new Uebergabe { BehandlungId = "b2", Patientennummer = "77", Name = "Bernd Muster" };
    private readonly EinfuegeAblauf _ablauf;
    private DateTime _jetzt = new DateTime(2026, 1, 1, 8, 0, 0, DateTimeKind.Utc);

    private Fenster _vorne = new Fenster { Titel = "Kartei Anna Platzhalter 1234", Programm = "ordi" };
    private Fenster? _beimEinfuegen; // null = unverändert
    private readonly Queue<string?> _nummern = new Queue<string?>();
    private bool _istOrdi = true, _angekommen = true, _wartet = true, _netzWeg;
    private Uebergabe? _gewarntVor;
    private int _nummerFragen, _programmFragen;
    private readonly List<string> _eingefuegt = new List<string>();
    private readonly List<string> _bestaetigt = new List<string>();

    public AblaufTests() => _ablauf = new EinfuegeAblauf(this, this, this, "ordi", () => _jetzt);

    // Attrappen
    public Task<List<Uebergabe>> Wartende() => Task.FromResult(new List<Uebergabe> { _anna, _bernd });
    public Task<bool> WartetNoch(string bid) => Task.FromResult(_wartet);
    public Task<string> KarteiText(string bid) => Task.FromResult("Zeile 1\nZeile 2 " + bid);
    Task IServer.Bestaetige(string bid, string abgleich)
    {
        if (_netzWeg) throw new HttpRequestException("weg");
        _bestaetigt.Add(bid + ":" + abgleich);
        return Task.CompletedTask;
    }
    public Fenster? Vordergrund() => _vorne;
    public Task<bool> FuegeEin(Fenster ziel, string text, Func<Fenster, bool> nochRichtig)
    {
        if (!nochRichtig(_beimEinfuegen ?? ziel)) return Task.FromResult(false);
        _eingefuegt.Add(text);
        return Task.FromResult(true);
    }
    public bool IstOrdinationssoftware(Fenster f) { _programmFragen++; return _istOrdi; }
    public string? NummerAbtippen(Uebergabe u, Uebergabe? andere, bool vorigeFalsch)
    {
        _nummerFragen++;
        _gewarntVor = andere;
        return _nummern.Dequeue();
    }
    public bool IstAngekommen(Uebergabe u) => _angekommen;

    private Task<Ergebnis> Taste() => _ablauf.Taste(new[] { _anna, _bernd });

    [Fact]
    public async Task Titel_passt_dann_einfuegen_und_bestaetigen()
    {
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.Fertig, await Taste());
        Assert.Equal(new[] { "Zeile 1\r\nZeile 2 b1" }, _eingefuegt);
        Assert.Equal(new[] { "b1:fenstertitel" }, _bestaetigt);
        Assert.Equal(0, _nummerFragen);
        Assert.Equal(Ergebnis.NichtsVorbereitet, await Taste()); // zweiter Tastendruck fügt nichts ein
        Assert.Single(_eingefuegt);
    }

    [Fact]
    public async Task Falsche_Kartei_warnt_und_falsche_Nummer_fuegt_nie_ein()
    {
        _vorne.Titel = "Kartei Bernd Muster 77";
        foreach (var n in new[] { "77", "77", "78" }) _nummern.Enqueue(n);
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.PatientPasstNicht, await Taste());
        Assert.Same(_bernd, _gewarntVor);
        Assert.Empty(_eingefuegt);
        Assert.Empty(_bestaetigt);
        Assert.Null(_ablauf.Vorbereitet);
    }

    [Fact]
    public async Task Ohne_Angaben_im_Titel_zaehlt_die_abgetippte_Nummer()
    {
        _vorne.Titel = "Ordinationssoftware 10:59:01";
        _beimEinfuegen = new Fenster { Titel = "Ordinationssoftware 10:59:07", Programm = "ordi" }; // nur die Uhr lief weiter
        _nummern.Enqueue("77");
        _nummern.Enqueue("1234");
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.Fertig, await Taste());
        Assert.Equal(new[] { "b1:nummer" }, _bestaetigt);
    }

    [Theory]
    [InlineData("Kartei Anna Platzhalter 1234")]
    [InlineData("Ordinationssoftware")]
    public async Task Kartei_wechselt_im_letzten_Moment(string titel)
    {
        _vorne.Titel = titel;
        _nummern.Enqueue("1234");
        _beimEinfuegen = new Fenster { Titel = "Kartei Bernd Muster 77", Programm = "ordi" };
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.FensterGewechselt, await Taste());
        Assert.Empty(_eingefuegt);
        Assert.Empty(_bestaetigt);
    }

    [Fact]
    public async Task Fremdes_Programm_bekommt_nichts()
    {
        _vorne.Programm = "browser";
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.FalschesProgramm, await Taste());
        _vorne = new Fenster { Titel = _vorne.Titel, Programm = "ordi", IstChairside = true };
        Assert.Equal(Ergebnis.FalschesFenster, await Taste());
        Assert.Empty(_eingefuegt);
    }

    [Fact]
    public async Task Programm_wird_einmal_gefragt()
    {
        _ablauf.Programm = "";
        _istOrdi = false;
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.Abgebrochen, await Taste());
        Assert.Equal("", _ablauf.Programm);
        _istOrdi = true;
        Assert.Equal(Ergebnis.Fertig, await Taste());
        Assert.Equal("ordi", _ablauf.Programm);
        Assert.Equal(2, _programmFragen);
    }

    [Fact]
    public async Task Vorbereitung_laeuft_ab()
    {
        _ablauf.Bereite(_anna);
        _jetzt += TimeSpan.FromMinutes(6);
        Assert.Equal(Ergebnis.VorbereitungAbgelaufen, await Taste());
        Assert.Empty(_eingefuegt);
    }

    [Fact]
    public async Task Anderer_PC_war_schneller()
    {
        _wartet = false;
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.SchonErledigt, await Taste());
        Assert.Empty(_eingefuegt);
    }

    [Fact]
    public async Task Nicht_angekommen_bestaetigt_nichts()
    {
        _angekommen = false;
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.NichtAngekommen, await Taste());
        Assert.Empty(_bestaetigt);
    }

    [Fact]
    public async Task Netz_weg_nach_dem_Einfuegen_fuegt_nicht_doppelt_ein()
    {
        _netzWeg = true;
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.BestaetigungOffen, await Taste());
        _ablauf.Bereite(_anna);
        Assert.Equal(Ergebnis.BestaetigungOffen, await Taste());
        Assert.Single(_eingefuegt);
        _netzWeg = false;
        Assert.True(await _ablauf.BestaetigeOffene());
        Assert.Equal(new[] { "b1:fenstertitel" }, _bestaetigt);
    }
}
