"""El bot con LLM y Twilio simulados. Con TEST_DATABASE_URL local usa la base de verdad."""
import os

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from core import db, llm, pasaporte, registro, twilio
from whatsapp import bot, conversacion

TEL, URL = "+573000000000", "https://bot.example"
es_local = "@127.0.0.1" in os.environ.get("TEST_DATABASE_URL", "")


@pytest.fixture(params=["memoria", pytest.param("base", marks=pytest.mark.skipif(
    not es_local, reason="sin TEST_DATABASE_URL local"))])
def bot_listo(request, monkeypatch):
    registrados = []
    monkeypatch.setattr(registro, "guardar", lambda r, canal: registrados.append((r, canal)))
    if request.param == "base":
        monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
        db.crear_tablas()
        with db.conexion() as c:
            c.execute("truncate pasaportes, orientaciones, radicados, codigos_acceso, conversaciones")
    else:
        estado, pasaportes = {}, {}
        monkeypatch.setattr(conversacion, "leer", estado.get)
        monkeypatch.setattr(conversacion, "guardar", lambda t, p, d=None: estado.__setitem__(
            t, {"paso": p, "datos": d or {}}))
        monkeypatch.setattr(conversacion, "olvidar", lambda t: estado.pop(t, None))
        monkeypatch.setattr(pasaporte, "buscar", lambda t: "p" if t in pasaportes else None)
        monkeypatch.setattr(pasaporte, "crear", lambda t: pasaportes.setdefault(t, []) is None or "p")
        monkeypatch.setattr(pasaporte, "agregar_orientacion", lambda p, r: pasaportes[TEL].append(r))
        monkeypatch.setattr(pasaporte, "historial", lambda p: pasaportes[TEL])
        monkeypatch.setattr(pasaporte, "borrar", lambda p: pasaportes.pop(TEL))

    def pedir_json(modelo, sistema, mensaje, esquema):
        if "consistente" in esquema["properties"]:
            return {"consistente": True, "motivo": "ninguno"}
        if "categoria" not in esquema["properties"]:
            return {"por_que": "Motivo.", "antes": "Previo.", "siguiente_paso": "Paso."}
        return {"categoria": "cuota_alimentos", "subcategoria": "incumplimiento", "confianza": "alta",
                "riesgo": False, "municipio": "Cali", "datos": {"hay_menores": "desconocido"}}

    monkeypatch.setattr(llm, "pedir_json", pedir_json)
    return registrados


def decir(texto):
    return "\n".join(conversacion.atender(TEL, texto))


def test_recorrido_completo(bot_listo):
    assert "asesoría jurídica" in decir("hola") and "SÍ" in decir("qué es esto")
    assert "Cuéntame" in decir("Sí.")
    r = decir("SECRETO el papá no paga la cuota")
    assert "*1.*" in r and "Responde con el número" in r
    assert "SECRETO" not in repr(conversacion.leer(TEL))
    assert "del 1 al 3" in decir("9")
    r = decir("2" if list(conversacion.leer(TEL)["datos"]["pregunta"]["opciones"])[1] == "si" else "1")
    assert "PRUEBA Autoridad C" in r and "Motivo." in r and "Cali" in r
    assert "SECRETO" not in repr(conversacion.leer(TEL))
    assert "Mi pasaporte" in decir("no") and not bot_listo
    assert "Creamos tu pasaporte" in decir("SI")
    assert len(pasaporte.historial(pasaporte.buscar(TEL))) == 1

    decir("nuevo")
    decir("el papá no paga la cuota")
    decir("no sé")  # también vale el texto de la opción
    assert "en tu pasaporte" in decir("sí")
    assert [canal for _, canal in bot_listo] == ["whatsapp"]
    assert "No se pude" not in decir("borrar mi pasaporte") and pasaporte.buscar(TEL)
    assert "Borramos" in decir("sí") and pasaporte.buscar(TEL) is None
    assert conversacion.leer(TEL) is None


def test_las_opciones_conservan_el_numero(bot_listo, monkeypatch):
    """El número que ve la persona debe ser el que se guarda."""
    decir("hola"), decir("sí")
    r = decir("el papá no paga la cuota")
    vistas = [x.split("* ")[1] for x in r.splitlines() if x.startswith("*")]
    assert vistas == list(conversacion.leer(TEL)["datos"]["pregunta"]["opciones"].values())


def test_sin_aceptar_no_se_analiza(bot_listo, monkeypatch):
    monkeypatch.setattr(llm, "pedir_json", lambda *a: pytest.fail("no debe llamar al LLM"))
    r = conversacion.atender(TEL, "mi pareja me pegó")
    assert "123" in r[0] and "SÍ" in r[1]  # primero la emergencia, después el aviso
    decir("el papá no paga la cuota")
    assert "no analizaremos" in decir("no") and conversacion.leer(TEL) is None


def test_fallo_de_claude_permite_seguir(bot_listo, monkeypatch):
    def falla(*_):
        raise llm.ErrorLLM("x")

    decir("hola"), decir("sí")
    monkeypatch.setattr(llm, "pedir_json", falla)
    r = decir("me amenazó el que me debe la plata")
    assert r.index("123") < r.index("problema técnico") and "NUEVO" in r
    assert conversacion.leer(TEL)["paso"] == "relato"


@pytest.fixture
def enviados(monkeypatch):
    salida = []
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "PRUEBA")
    monkeypatch.setenv("BOT_URL", URL)
    monkeypatch.setattr(twilio, "enviar", lambda t, m: salida.append((t, m)))
    return salida


def publicar(campos, firma=None):
    firma = firma or RequestValidator("PRUEBA").compute_signature(f"{URL}/whatsapp", campos)
    return TestClient(bot.app).post("/whatsapp", data=campos, headers={"X-Twilio-Signature": firma})


def test_webhook(enviados, monkeypatch):
    monkeypatch.setattr(conversacion, "atender", lambda t, m: [f"eco {m}"])
    campos = {"From": f"whatsapp:{TEL}", "Body": "¿Qué tal? ñ"}
    assert publicar(campos, "falsa").status_code == 403 and not enviados
    r = publicar(campos)
    assert r.status_code == 200 and "<Response/>" in r.text
    assert enviados == [(TEL, "eco ¿Qué tal? ñ")]
    publicar({"From": f"whatsapp:{TEL}", "Body": "", "NumMedia": "1"})
    assert "texto" in enviados[-1][1]


def test_webhook_sin_configurar_rechaza(monkeypatch):
    assert publicar({"From": f"whatsapp:{TEL}", "Body": "hola"}).status_code == 403


def test_error_no_filtra_datos(enviados, monkeypatch, caplog):
    def falla(t, m):
        raise RuntimeError(f"{t} {m}")

    monkeypatch.setattr(conversacion, "atender", falla)
    publicar({"From": f"whatsapp:{TEL}", "Body": "SECRETO"})
    assert "problema técnico" in enviados[0][1]
    assert TEL not in caplog.text and "SECRETO" not in caplog.text


def test_dividir_mensajes_largos():
    texto = "\n\n".join(["a" * 900, "b" * 900, "palabra " * 400])
    partes = twilio.dividir(texto)
    assert all(0 < len(p) <= twilio.LIMITE for p in partes)
    assert "".join(partes).replace("\n", "").replace(" ", "") == texto.replace("\n", "").replace(" ", "")
    assert twilio.dividir("hola") == ["hola"]


def test_el_codigo_llega_por_whatsapp_y_no_se_ve(monkeypatch):
    from streamlit.testing.v1 import AppTest

    enviados = []
    for clave in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM", "DATABASE_URL"):
        monkeypatch.setenv(clave, "PRUEBA")
    monkeypatch.setattr(pasaporte, "solicitar_codigo", lambda t: "482913")
    monkeypatch.setattr(twilio, "enviar", lambda t, m: enviados.append((t, m)))
    at = AppTest.from_file("../paginas/mi_pasaporte.py", default_timeout=60).run()
    at.text_input[0].input("300 000 0000")
    at.button[0].click().run()
    assert enviados[0][0] == TEL and "482913" in enviados[0][1]
    assert not at.exception and "codigo_demo" not in at.session_state
    assert "482913" not in " ".join(e.value for t in ("info", "markdown", "warning") for e in at.get(t))
