using System;
using System.Linq;
using System.Net.Security;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;

namespace Chairside.Kern
{
    /// <summary>Nimmt nur Server, deren Zertifikat von der gekoppelten Praxis-CA stammt (wie Pinning.swift).</summary>
    public static class Zertifikat
    {
        public static bool Pruefe(X509Certificate2? cert, X509Chain? geliefert, SslPolicyErrors fehler, string caSha256)
        {
            if (cert == null || geliefert == null) return false;
            const SslPolicyErrors verboten =
                SslPolicyErrors.RemoteCertificateNotAvailable | SslPolicyErrors.RemoteCertificateNameMismatch;
            if ((fehler & verboten) != 0) return false;

            var bekannt = geliefert.ChainPolicy.ExtraStore.Cast<X509Certificate2>()
                .Concat(geliefert.ChainElements.Cast<X509ChainElement>().Select(e => e.Certificate));
            var ca = bekannt.FirstOrDefault(c => Fingerabdruck(c) == caSha256);
            if (ca == null) return false;

            using (var kette = new X509Chain())
            {
                kette.ChainPolicy.RevocationMode = X509RevocationMode.NoCheck;
                kette.ChainPolicy.VerificationFlags = X509VerificationFlags.AllowUnknownCertificateAuthority;
                kette.ChainPolicy.ExtraStore.Add(ca);
                if (!kette.Build(cert)) return false;
                // AllowUnknownCertificateAuthority ließe auch eine unvollständige Kette durch.
                // Deshalb zählt nur, was wirklich bei der gekoppelten CA endet.
                if (kette.ChainStatus.Any(s => s.Status != X509ChainStatusFlags.UntrustedRoot
                                               && s.Status != X509ChainStatusFlags.NoError)) return false;
                var ende = kette.ChainElements[kette.ChainElements.Count - 1].Certificate;
                return kette.ChainElements.Count > 1 && Fingerabdruck(ende) == caSha256;
            }
        }

        public static string Fingerabdruck(X509Certificate2 c)
        {
            using (var h = SHA256.Create())
                return BitConverter.ToString(h.ComputeHash(c.RawData)).Replace("-", "").ToLowerInvariant();
        }
    }
}
