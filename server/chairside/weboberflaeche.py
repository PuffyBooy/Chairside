"""Oberfläche für den Raum-PC (Windows, Edge oder Chrome) unter `/raum/`: reine Dateien aus `web/`, ohne
Build-Schritt und ohne fremde Adressen. Sie spricht dieselbe API wie die Apps. Anleitung: docs/raum-pc.md."""

from __future__ import annotations

from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding
from fastapi import FastAPI
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from chairside.fehler import nicht_gefunden

WEB = Path(__file__).parent / "web"
PFAD = "/raum/"

KOPFZEILEN = {
    # Nur eigene Dateien, nur eigener Server: Inhalte können die Praxis über diese Seite nicht verlassen
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; media-src blob:; manifest-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-cache",  # nach einem Update des Servers sofort die neue Oberfläche
}


class _Dateien(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        antwort = await super().get_response(path, scope)
        antwort.headers.update(KOPFZEILEN)
        return antwort


def kopplungslink(server: str, code: str) -> str:
    """Der Code steht hinter `#`: Dieser Teil bleibt im Browser und geht nicht an den Server."""
    return f"{server.rstrip('/')}{PFAD}#code={code}"


def einbinden(app: FastAPI, ca_pem: Path) -> None:
    @app.get("/", include_in_schema=False)
    def start() -> RedirectResponse:
        return RedirectResponse(PFAD)

    @app.get(PFAD + "praxis-ca.crt", include_in_schema=False)
    def praxis_ca() -> Response:
        """Öffentliches Praxis-Zertifikat zum Installieren unter Windows (DER, damit der Datei-Hash gleich dem
        Fingerabdruck ist, den der Server beim Einrichten anzeigt)."""
        if not ca_pem.exists():
            raise nicht_gefunden("Praxis-Zertifikat")
        der = x509.load_pem_x509_certificate(ca_pem.read_bytes()).public_bytes(Encoding.DER)
        return Response(der, media_type="application/x-x509-ca-cert",
                        headers={"Content-Disposition": "attachment; filename=praxis-ca.crt"})  # fmt: skip

    app.mount(PFAD, _Dateien(directory=WEB, html=True), name="raum")
