using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Windows.Forms;

namespace Chairside.Einfuegen
{
    internal static class Program
    {
        [STAThread]
        private static void Main(string[] args)
        {
            using (new Mutex(true, "Chairside-Einfuegen", out var erste))
            {
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                if (!erste)
                {
                    MessageBox.Show("Die Chairside Einfügehilfe läuft schon.", "Chairside");
                    return;
                }
                var pfad = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Chairside", "einfuegen.json");
                Application.Run(new HauptFenster(pfad, args.Contains("--probe")));
            }
        }
    }
}
