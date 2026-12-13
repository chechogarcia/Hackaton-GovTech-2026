"""La voz en la web, con Groq y gTTS simulados."""
import logging

import pytest
import requests
from streamlit.testing.v1 import AppTest

from core import voz

RELATO = "Mi vecino pone música hasta las tres"


class Respuesta:
    def __init__(self, status_code=200, cuerpo=None):
        self.status_code, self.cuerpo = status_code, cuerpo

    def json(self):
        if self.cuerpo is None:
            raise ValueError
        return self.cuerpo


@pytest.fixture
def con_clave(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "PRUEBA")


def simular(monkeypatch, respuesta):
    llamadas = []

    def post(url, **datos):
        llamadas.append((url, datos))
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta

    monkeypatch.setattr(requests, "post", post)
    return llamadas


def test_transcribe_en_espanol(monkeypatch, con_clave):
    llamadas = simular(monkeypatch, Respuesta(cuerpo={"text": f" {RELATO} "}))
    assert voz.transcribir(b"audio") == RELATO
    assert llamadas[0][1]["data"]["language"] == "es"
    assert llamadas[0][1]["files"]["file"][1] == b"audio"


@pytest.mark.parametrize("respuesta", [
    requests.ConnectionError(RELATO), Respuesta(429), Respuesta(), Respuesta(cuerpo={}),
    Respuesta(cuerpo={"text": None}),
])
def test_los_errores_no_incluyen_el_relato(monkeypatch, con_clave, respuesta):
    simular(monkeypatch, respuesta)
    with pytest.raises(voz.ErrorVoz) as e:
        voz.transcribir(b"audio")
    assert RELATO not in str(e.value)


def test_no_envia_audios_muy_grandes(monkeypatch, con_clave):
    llamadas = simular(monkeypatch, Respuesta(cuerpo={"text": RELATO}))
    monkeypatch.setattr(voz, "MAX_BYTES", 3)
    with pytest.raises(voz.ErrorVoz):
        voz.transcribir(b"audio")
    assert not llamadas


def abrir():
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    return next(b for b in at.button if b.label.startswith("Acepto")).click().run()


def grabar(at):
    return at.audio_input[0].set_value(("relato.wav", b"audio", "audio/wav")).run()


def test_sin_clave_solo_se_puede_escribir():
    at = abrir()
    assert at.text_area and not at.audio_input


def test_la_grabacion_se_suma_a_lo_escrito(monkeypatch, con_clave, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(voz, "transcribir", lambda audio: RELATO)
    at = abrir()
    at.text_area[0].input("Vivo en un conjunto.").run()
    grabar(at)
    assert not at.exception
    assert at.text_area[0].value == f"Vivo en un conjunto. {RELATO}"
    assert "Revísalo" in at.info[0].value
    assert at.audio_input[0].value is None  # el audio no queda en memoria
    assert RELATO not in caplog.text


@pytest.mark.parametrize("dicho", [None, "", "Gracias."])
def test_si_no_se_entiende_conserva_lo_escrito(monkeypatch, con_clave, dicho):
    def transcribir(audio):
        if dicho is None:
            raise voz.ErrorVoz("PRUEBA")
        return dicho

    monkeypatch.setattr(voz, "transcribir", transcribir)
    at = abrir()
    at.text_area[0].input("Vivo en un conjunto.").run()
    grabar(at)
    assert at.text_area[0].value == "Vivo en un conjunto."
    assert "Inténtalo otra vez" in at.info[0].value


def test_recorta_los_relatos_muy_largos(monkeypatch, con_clave):
    monkeypatch.setattr(voz, "transcribir", lambda audio: "hola " * 1000)
    at = grabar(abrir())
    assert not at.exception
    assert len(at.text_area[0].value) == 2000
    assert "muy largo" in at.info[0].value


def test_si_falla_la_lectura_el_aviso_sigue_ahi(monkeypatch):
    def leer(texto):
        raise voz.ErrorVoz("PRUEBA")

    monkeypatch.setattr(voz, "leer", leer)
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    next(b for b in at.button if "Escuchar" in b.label).click().run()
    assert not at.exception
    assert any("No pudimos preparar el audio" in c.value for c in at.caption)
