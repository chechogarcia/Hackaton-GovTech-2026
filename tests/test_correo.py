"""Envío real del derecho de petición contra un servidor SMTP local. Datos ficticios."""
from datetime import date

import pytest

from core import correo, peticion
from tests.smtp_local import ServidorSMTP
from tests.test_peticion import ejemplo


@pytest.fixture
def smtp(monkeypatch):
    servidor = ServidorSMTP()
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", str(servidor.puerto))
    monkeypatch.setenv("SMTP_TLS", "false")
    monkeypatch.setenv("SMTP_REMITENTE", "CercanIA PRUEBA <peticiones@cercania.test>")
    yield servidor
    servidor.shutdown()
    servidor.server_close()


def test_sin_configurar_no_envia():
    assert not correo.disponible()
    with pytest.raises(correo.ErrorCorreo):
        correo.enviar(correo.armar("a@b.co", "c@d.co", "x", "y", b"%PDF", "a.pdf"))


def test_envia_a_la_entidad_con_copia_y_pdf(smtp):
    p = ejemplo()
    hoy = date(2026, 12, 13)
    m = correo.armar("pqrs@entidad.test", p.correo, "Derecho de petición - CONSULTANTE DEMO",
                     peticion.formal(p, hoy), peticion.pdf(p, hoy), "derecho_de_peticion.pdf")
    correo.enviar(m)
    assert len(smtp.recibidos) == 1
    r = smtp.recibidos[0]
    assert set(r["destinos"]) == {"pqrs@entidad.test", "demo@ejemplo.org"}
    recibido = r["mensaje"]
    assert recibido["Reply-To"] == "demo@ejemplo.org"
    assert "PRIMERA." in recibido.get_body(("plain",)).get_content()
    adjunto = next(recibido.iter_attachments())
    assert adjunto.get_filename() == "derecho_de_peticion.pdf"
    assert adjunto.get_content()[:4] == b"%PDF"


def test_servidor_caido(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", "1")
    monkeypatch.setenv("SMTP_TLS", "false")
    monkeypatch.setenv("SMTP_REMITENTE", "x@cercania.test")
    with pytest.raises(correo.ErrorCorreo):
        correo.enviar(correo.armar("a@b.co", "c@d.co", "x", "y", b"%PDF", "a.pdf"))
