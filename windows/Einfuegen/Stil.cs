using System.Drawing;
using System.Windows.Forms;

namespace Chairside.Einfuegen
{
    /// <summary>Farben und Bausteine nach DESIGN.md (Stil „Klar“), Schrift ist die Windows-Systemschrift.</summary>
    internal static class Stil
    {
        public static readonly Color Akzent = ColorTranslator.FromHtml("#4E7D5B");
        public static readonly Color AkzentDunkel = ColorTranslator.FromHtml("#3F6A4B");
        public static readonly Color AkzentWeich = ColorTranslator.FromHtml("#DAE7DD");
        public static readonly Color Hintergrund = ColorTranslator.FromHtml("#F3F4F2");
        public static readonly Color Linie = ColorTranslator.FromHtml("#E5E7E3");
        public static readonly Color Text = ColorTranslator.FromHtml("#1C2320");
        public static readonly Color Gedaempft = ColorTranslator.FromHtml("#66706A");
        public static readonly Color OffenFlaeche = ColorTranslator.FromHtml("#FFF2D6");
        public static readonly Color OffenText = ColorTranslator.FromHtml("#7A4D00");
        public static readonly Color GutFlaeche = ColorTranslator.FromHtml("#E7F3EA");
        public static readonly Color GutText = ColorTranslator.FromHtml("#276236");

        public static Font Schrift(float punkt = 10f, bool fett = false) =>
            new Font("Segoe UI", punkt, fett ? FontStyle.Bold : FontStyle.Regular);

        public static Label Zeile(string text, float punkt = 10f, bool fett = false, bool gedaempft = false) => new Label
        {
            Text = text, AutoSize = true, Font = Schrift(punkt, fett), ForeColor = gedaempft ? Gedaempft : Text,
            Margin = new Padding(0, 0, 0, 8), UseMnemonic = false,
        };

        public static Button Knopf(string text, bool primaer = false)
        {
            var k = new Button
            {
                Text = text, AutoSize = true, MinimumSize = new Size(110, 38), FlatStyle = FlatStyle.Flat, Font = Schrift(),
                BackColor = primaer ? Akzent : Color.White, ForeColor = primaer ? Color.White : Text,
                Padding = new Padding(10, 0, 10, 0), Margin = new Padding(0, 0, 8, 0), UseMnemonic = false,
            };
            k.FlatAppearance.BorderColor = primaer ? AkzentDunkel : Linie;
            k.EnabledChanged += (_, __) => k.BackColor = !k.Enabled ? Linie : primaer ? Akzent : Color.White;
            return k;
        }

        public static FlowLayoutPanel Spalte(int breite) => new FlowLayoutPanel
        {
            FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            Padding = new Padding(24), MinimumSize = new Size(breite, 0), BackColor = Color.White,
        };

        public static FlowLayoutPanel Knopfreihe(params Control[] knoepfe)
        {
            var r = new FlowLayoutPanel { AutoSize = true, WrapContents = false, Margin = new Padding(0, 8, 0, 0) };
            r.Controls.AddRange(knoepfe);
            return r;
        }

        public static Form Dialog(string titel, Control inhalt)
        {
            var f = new Form
            {
                Text = titel, FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false,
                StartPosition = FormStartPosition.CenterScreen, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
                BackColor = Color.White, Font = Schrift(), ShowIcon = false,
            };
            f.Controls.Add(inhalt);
            return f;
        }
    }
}
