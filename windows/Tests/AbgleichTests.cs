using Chairside.Kern;
using Xunit;

public class AbgleichTests
{
    private static readonly Uebergabe Anna = new Uebergabe { BehandlungId = "b1", Patientennummer = "1234", Name = "Dr. Anna Plätzhalter" };
    private static readonly Uebergabe Bernd = new Uebergabe { BehandlungId = "b2", Patientennummer = "77", Name = "Bernd Muster" };

    [Theory]
    [InlineData("Kartei - Plätzhalter Anna (1234)", true)]
    [InlineData("Kartei - PLAETZHALTER, Anna [1234]", true)]
    [InlineData("Kartei - Plätzhalter Anna", false)] // Name allein: Namensgleiche
    [InlineData("Kartei - Patient 1234", false)] // Nummer allein
    [InlineData("Kartei - Plätzhalter Anna (12345)", false)]
    [InlineData("Kartei - Plätzhalter Anna (51234)", false)]
    [InlineData("Plätzhalter Anna, Version 4.1234", false)]
    [InlineData("Plätzhalter Anna, 1234.5", false)]
    [InlineData("Kartei - Plätzhalter Hannah (1234)", false)]
    [InlineData("Kartei - Plätzhalter Annabell (1234)", false)]
    [InlineData("", false)]
    public void Titel(string titel, bool passt) => Assert.Equal(passt, PatientAbgleich.TitelPasst(titel, Anna));

    [Fact]
    public void Nur_ein_Namensteil_reicht_nie() =>
        Assert.False(PatientAbgleich.TitelPasst("Muster 77", new Uebergabe { Patientennummer = "77", Name = "Muster" }));

    [Fact]
    public void Leere_Nummer_passt_nie()
    {
        Assert.False(PatientAbgleich.TitelPasst("Bernd Muster", new Uebergabe { Patientennummer = "", Name = "Bernd Muster" }));
        Assert.False(PatientAbgleich.NummerPasst("", ""));
        Assert.False(PatientAbgleich.NummerPasst(" ", "0001"));
    }

    [Theory]
    [InlineData("1234", "1234", true)]
    [InlineData(" 12 34 ", "1234", true)]
    [InlineData("1234", "001234", true)]
    [InlineData("p-7", "P-7", true)]
    [InlineData("123", "1234", false)]
    [InlineData("12340", "1234", false)]
    [InlineData("0", "1234", false)]
    [InlineData("P-07", "P-7", false)]
    public void Nummer(string eingabe, string nummer, bool passt) => Assert.Equal(passt, PatientAbgleich.NummerPasst(eingabe, nummer));

    [Fact]
    public void Andere_wartende_Person_wird_erkannt()
    {
        Assert.Same(Bernd, PatientAbgleich.AnderePerson("Kartei Muster Bernd", Anna, new[] { Anna, Bernd }));
        Assert.Null(PatientAbgleich.AnderePerson("Kartei Plätzhalter Anna", Anna, new[] { Anna, Bernd }));
        Assert.Null(PatientAbgleich.AnderePerson("Kartei", Anna, new[] { Anna, Bernd }));
    }
}
