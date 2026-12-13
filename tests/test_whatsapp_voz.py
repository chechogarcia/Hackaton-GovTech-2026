"""Notas de voz en el bot, con Kapso, Groq y gTTS simulados."""
import logging

import pytest

from core import kapso, voz
from tests.test_whatsapp import TEL, bot_listo, evento, publicar  # noqa: F401
from whatsapp import bot, conversacion, mensajes

RELATO = "SECRETO el papá no paga la cuota"


@pytest.fixture
def canal(bot_listo, monkeypatch):  # noqa: F811
    """Guarda lo que recibe la persona. `dicho` es lo que se oye en la nota de voz."""
    c = {"textos": [], "audios": [], "descargas": [], "dicho": RELATO}
    monkeypatch.setenv("KAPSO_WEBHOOK_SECRET", "PRUEBA")
    monkeypatch.setenv("GROQ_API_KEY", "PRUEBA")
    monkeypatch.setattr(kapso, "enviar", lambda t, m, b=(): c["textos"].append(m))
    monkeypatch.setattr(kapso, "enviar_audio", lambda t, a: c["audios"].append(a))
    monkeypatch.setattr(kapso, "descargar", lambda i: c["descargas"].append(i) or b"ogg")
    monkeypatch.setattr(voz, "transcribir", lambda audio, archivo: c["dicho"])
    monkeypatch.setattr(voz, "leer", lambda texto: texto)
    bot._vistos.clear()
    return c


def hablar(canal, dicho):
    canal["dicho"] = dicho
    canal["n"] = canal.get("n", 0) + 1
    publicar(evento(id=f"voz{canal['n']}", type="audio", audio={"id": "m1"}))
    return canal["textos"][-1]


def test_no_escucha_antes_de_aceptar(canal):
    assert "no somos tu abogado" in hablar(canal, RELATO)
    assert "Tu voz se convierte" in canal["textos"][0] and len(canal["audios"]) == 1
    assert mensajes.botones(hablar(canal, "Sí.")) == ("Sí", "No")
    assert not canal["descargas"] and conversacion.leer(TEL)["paso"] == "aviso"


def test_recorrido_con_voz(canal, caplog):
    caplog.set_level(logging.DEBUG)
    publicar(evento("hola", id="a")), publicar(evento("sí", id="b"))
    assert "nota de voz" in canal["textos"][-1] and not canal["audios"]  # escribió: solo texto
    assert "*1.*" in hablar(canal, RELATO)
    assert "SECRETO" not in repr(conversacion.leer(TEL)) and "SECRETO" not in caplog.text
    opciones = list(conversacion.leer(TEL)["datos"]["pregunta"]["opciones"])
    hablar(canal, f"La opción {'dos' if opciones[1] == 'si' else 'uno'}.")
    ruta, audio = canal["textos"][-2], canal["audios"][-1]
    assert "https://" in ruta and "PRUEBA Autoridad C" in ruta
    assert "PRUEBA Autoridad C" in audio and "no asesoría jurídica" in audio
    assert "https://" not in audio and "*" not in audio and "SECRETO" not in audio
    assert "dos PDF" in canal["textos"][-1] and "Estadísticas" in hablar(canal, "No.")
    assert "Mi pasaporte" in hablar(canal, "No.")


@pytest.mark.parametrize("dicho", ["", "Gracias."])
def test_silencio(canal, dicho):
    publicar(evento("hola", id="a")), publicar(evento("sí", id="b"))
    assert hablar(canal, dicho) == mensajes.NO_SE_OYE
    assert conversacion.leer(TEL)["paso"] == "relato"


def test_los_fallos_de_voz_no_dejan_sin_respuesta(canal, monkeypatch):
    def falla(*_):
        raise voz.ErrorVoz("x")

    publicar(evento("hola", id="a")), publicar(evento("sí", id="b"))
    monkeypatch.setattr(voz, "leer", falla)
    assert "*1.*" in hablar(canal, RELATO) and not canal["audios"]
    monkeypatch.setattr(voz, "transcribir", falla)
    assert hablar(canal, RELATO) == mensajes.NO_SE_OYE


def test_sin_clave_pide_texto(canal, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    assert "solo puedo leer mensajes de texto" in hablar(canal, RELATO)
    assert not canal["descargas"] and not canal["audios"]


@pytest.mark.parametrize("orden,numero", [
    ("2", 2), ("dos", 2), ("la opcion dos", 2), ("si dos", None), ("no se", None), ("", None),
])
def test_numeros_dichos(orden, numero):
    assert conversacion._numero(orden) == numero


def test_lee_las_frases_en_orden(monkeypatch):
    monkeypatch.setattr(voz, "_leer_frase", lambda f: f"[{f}]".encode())
    assert voz.leer("Uno. ¿Dos? Tres.").decode() == "[Uno.][¿Dos?][Tres.]"


def test_el_aviso_con_voz_conserva_los_botones(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "PRUEBA")
    assert len(mensajes.aviso()) <= kapso.LIMITE_BOTONES


def test_kapso_descarga_y_envia_audio(monkeypatch):
    pedidos = []

    class R:
        status_code, content = 200, b"ogg"
        enlace = "https://api.kapso.ai/meta/whatsapp/media_download?token=x"

        def json(self):
            return {"id": "m9", "download_url": self.enlace}

    for metodo in ("get", "post"):
        monkeypatch.setattr(kapso.requests, metodo, lambda url, **k: pedidos.append((url, k)) or R())
    monkeypatch.setenv("KAPSO_API_KEY", "PRUEBA")
    monkeypatch.setenv("KAPSO_PHONE_NUMBER_ID", "9")
    assert kapso.descargar("m/1") == b"ogg"
    assert pedidos[0][0].endswith("/v24.0/m%2F1") and pedidos[0][1]["params"] == {"phone_number_id": "9"}
    assert "headers" not in pedidos[1][1]  # el enlace ya trae su propio permiso
    kapso.enviar_audio(TEL, b"mp3")
    assert pedidos[2][0].endswith("/9/media") and pedidos[2][1]["files"]["file"][1] == b"mp3"
    assert pedidos[3][1]["json"]["audio"] == {"id": "m9"}
    monkeypatch.setattr(R, "enlace", "https://otro.example/x")
    with pytest.raises(kapso.ErrorEnvio):
        kapso.descargar("m1")
    assert len(pedidos) == 5  # no visita enlaces de otros sitios
