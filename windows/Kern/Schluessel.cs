using System;
using System.Linq;
using System.Security.Cryptography;

namespace Chairside.Kern
{
    /// <summary>Geräteschlüssel (P-256). Der private Teil verlässt den PC nie.</summary>
    public interface IGeraeteSchluessel
    {
        byte[] OeffentlichDer();
        byte[] Signiere(byte[] nachricht); // ECDSA-SHA256, DER
    }

    public sealed class EcSchluessel : IGeraeteSchluessel
    {
        private readonly ECDsa _ec;
        public EcSchluessel(ECDsa ec) { _ec = ec; }

        public byte[] OeffentlichDer()
        {
            var q = _ec.ExportParameters(false).Q;
            return Der.OeffentlicherSchluessel(q.X!, q.Y!);
        }

        public byte[] Signiere(byte[] nachricht) =>
            Der.Signatur(_ec.SignData(nachricht, HashAlgorithmName.SHA256));
    }

    /// <summary>Das .NET Framework liefert rohe Werte, der Server erwartet DER (wie CryptoKit).</summary>
    public static class Der
    {
        // SubjectPublicKeyInfo für id-ecPublicKey, prime256v1, unkomprimierter Punkt
        private static readonly byte[] Kopf =
        {
            0x30, 0x59, 0x30, 0x13, 0x06, 0x07, 0x2A, 0x86, 0x48, 0xCE, 0x3D, 0x02, 0x01, 0x06, 0x08, 0x2A,
            0x86, 0x48, 0xCE, 0x3D, 0x03, 0x01, 0x07, 0x03, 0x42, 0x00, 0x04,
        };

        public static byte[] OeffentlicherSchluessel(byte[] x, byte[] y)
        {
            if (x.Length != 32 || y.Length != 32) throw new ArgumentException("Erwartet wird ein P-256-Schlüssel");
            return Kopf.Concat(x).Concat(y).ToArray();
        }

        public static byte[] Signatur(byte[] rs)
        {
            if (rs.Length != 64) throw new ArgumentException("Erwartet wird eine P-256-Signatur");
            var inhalt = Ganzzahl(rs.Take(32)).Concat(Ganzzahl(rs.Skip(32))).ToArray();
            return new byte[] { 0x30, (byte)inhalt.Length }.Concat(inhalt).ToArray();
        }

        private static byte[] Ganzzahl(System.Collections.Generic.IEnumerable<byte> wert)
        {
            var b = wert.SkipWhile(x => x == 0).ToArray();
            if (b.Length == 0) b = new byte[] { 0 };
            if (b[0] >= 0x80) b = new byte[] { 0 }.Concat(b).ToArray();
            return new byte[] { 0x02, (byte)b.Length }.Concat(b).ToArray();
        }
    }
}
