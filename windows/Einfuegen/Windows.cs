using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;
using Chairside.Kern;

namespace Chairside.Einfuegen
{
    internal static class Native
    {
        public const int WM_HOTKEY = 0x0312;
        public const uint MOD_CONTROL = 2, MOD_SHIFT = 4, MOD_NOREPEAT = 0x4000;

        [DllImport("user32.dll", SetLastError = true)]
        public static extern bool RegisterHotKey(IntPtr hWnd, int id, uint modifiers, uint vk);
        [DllImport("user32.dll")] public static extern bool UnregisterHotKey(IntPtr hWnd, int id);
        [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int max);
        [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vk);
        [DllImport("user32.dll")] public static extern uint GetClipboardSequenceNumber();
        [DllImport("user32.dll", SetLastError = true)]
        public static extern uint SendInput(uint n, INPUT[] eingaben, int groesse);

        [StructLayout(LayoutKind.Sequential)]
        public struct INPUT { public uint type; public Eingabe u; }

        [StructLayout(LayoutKind.Explicit)]
        public struct Eingabe
        {
            [FieldOffset(0)] public MOUSEINPUT mi; // größtes Mitglied, bestimmt die Größe der Union
            [FieldOffset(0)] public KEYBDINPUT ki;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }

        [StructLayout(LayoutKind.Sequential)]
        public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }

        public static INPUT Taste(ushort vk, bool los) =>
            new INPUT { type = 1, u = new Eingabe { ki = new KEYBDINPUT { wVk = vk, dwFlags = los ? 2u : 0u } } };
    }

    /// <summary>Fügt über die Zwischenablage und Strg+V in das aktive Feld ein.</summary>
    internal sealed class WindowsZiel : IZiel
    {
        private const int Strg = 0x11, Umschalt = 0x10, Alt = 0x12;
        private uint _eigeneAblage;

        public Fenster? Vordergrund()
        {
            var h = Native.GetForegroundWindow();
            if (h == IntPtr.Zero) return null;
            var titel = new StringBuilder(1024);
            Native.GetWindowText(h, titel, titel.Capacity);
            Native.GetWindowThreadProcessId(h, out var pid);
            try
            {
                using (var p = Process.GetProcessById((int)pid))
                using (var ich = Process.GetCurrentProcess())
                    return new Fenster { Handle = h, Titel = titel.ToString(), Programm = p.ProcessName, IstChairside = p.Id == ich.Id };
            }
            catch (ArgumentException)
            {
                return null; // Programm inzwischen beendet
            }
        }

        public async Task<bool> FuegeEin(Fenster ziel, string text, Func<Fenster, bool> nochRichtig)
        {
            if (!await TastenLosgelassen()) return false;
            if (Native.GetForegroundWindow() != ziel.Handle)
            {
                Native.SetForegroundWindow(ziel.Handle);
                await Task.Delay(250); // das Programm setzt den Cursor selbst wieder in sein Feld
            }

            if (!InAblage(text)) return false;
            // Letzte Prüfung direkt vor dem Tastendruck, ohne Wartezeit dazwischen.
            var jetzt = Vordergrund();
            if (jetzt == null || jetzt.Handle != ziel.Handle || !nochRichtig(jetzt))
            {
                LeereAblage();
                return false;
            }
            var tasten = new[]
            {
                Native.Taste(Strg, false), Native.Taste(0x56, false), Native.Taste(0x56, true), Native.Taste(Strg, true),
            };
            var gesendet = Native.SendInput((uint)tasten.Length, tasten, Marshal.SizeOf(typeof(Native.INPUT))) == tasten.Length;
            await Task.Delay(1500); // dem Programm Zeit geben, die Ablage zu lesen
            LeereAblage();
            return gesendet;
        }

        private static async Task<bool> TastenLosgelassen()
        {
            for (var i = 0; i < 60; i++)
            {
                if (Native.GetAsyncKeyState(Strg) >= 0 && Native.GetAsyncKeyState(Umschalt) >= 0 && Native.GetAsyncKeyState(Alt) >= 0)
                    return true;
                await Task.Delay(50);
            }
            return false;
        }

        private bool InAblage(string text)
        {
            var d = new DataObject();
            d.SetText(text, TextDataFormat.UnicodeText);
            // Windows-Zwischenablageverlauf und Cloud-Abgleich dürfen Patientendaten nicht aufheben.
            d.SetData("ExcludeClipboardContentFromMonitorProcessing", new MemoryStream(new byte[4]));
            d.SetData("CanIncludeInClipboardHistory", new MemoryStream(new byte[4]));
            d.SetData("CanUploadToCloudClipboard", new MemoryStream(new byte[4]));
            try { Clipboard.SetDataObject(d, true, 10, 50); }
            catch (ExternalException) { return false; }
            _eigeneAblage = Native.GetClipboardSequenceNumber();
            return true;
        }

        /// <summary>Leert die Zwischenablage, außer jemand hat inzwischen etwas anderes kopiert.</summary>
        public void LeereAblage()
        {
            if (_eigeneAblage == 0 || Native.GetClipboardSequenceNumber() != _eigeneAblage) return;
            try
            {
                Clipboard.Clear();
                _eigeneAblage = 0;
            }
            catch (ExternalException)
            {
                // Ablage gerade belegt; beim Beenden wird es noch einmal versucht
            }
        }
    }

    /// <summary>Nicht exportierbarer Schlüssel im Windows-Schlüsselspeicher, wenn möglich im TPM.</summary>
    internal static class WindowsSchluessel
    {
        public static IGeraeteSchluessel Erzeuge(out string ablage)
        {
            var name = "Chairside-" + Guid.NewGuid().ToString("N");
            foreach (var anbieter in new[] { new CngProvider("Microsoft Platform Crypto Provider"), CngProvider.MicrosoftSoftwareKeyStorageProvider })
            {
                try
                {
                    var key = CngKey.Create(CngAlgorithm.ECDsaP256, name,
                        new CngKeyCreationParameters { Provider = anbieter, ExportPolicy = CngExportPolicies.None });
                    var s = new EcSchluessel(new ECDsaCng(key));
                    s.OeffentlichDer();
                    s.Signiere(new byte[] { 1 }); // manche TPM legen an, können dann aber nicht signieren
                    ablage = anbieter.Provider + "|" + name;
                    return s;
                }
                catch (CryptographicException) when (anbieter != CngProvider.MicrosoftSoftwareKeyStorageProvider)
                {
                    // kein (brauchbares) TPM: Software-Speicher
                }
            }
            throw new CryptographicException("Kein Schlüsselspeicher verfügbar");
        }

        public static IGeraeteSchluessel Oeffne(string ablage)
        {
            var t = ablage.Split('|');
            if (t.Length != 2) throw new CryptographicException("Schlüssel unbekannt");
            return new EcSchluessel(new ECDsaCng(CngKey.Open(t[1], new CngProvider(t[0]))));
        }
    }
}
