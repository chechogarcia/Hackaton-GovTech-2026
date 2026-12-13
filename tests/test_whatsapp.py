"""El bot con LLM y Kapso simulados. Con TEST_DATABASE_URL local usa la base de verdad."""
import hashlib
import hmac
import json
import os

import pytest
from fastapi.testclient import TestClient

from core import db, flujo, kapso, llm, pasaporte, registro, rutas
from core.config import RAIZ
from core.interprete import Clasificacion
from whatsapp import bot, conversacion, mensajes

TEL = "+573000000000"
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
    assert "no somos tu abogado" in decir("hola") and "SÍ" in decir("qué es esto")
    assert "Cuéntame" in decir("Sí.")
    r = decir("SECRETO el papá no paga la cuota")
    assert "*1.*" in r and "Responde con el número" in r
    assert "SECRETO" not in repr(conversacion.leer(TEL))
    assert "del 1 al 4" in decir("9")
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
    monkeypatch.setenv("KAPSO_WEBHOOK_SECRET", "PRUEBA")
    monkeypatch.setattr(kapso, "enviar", lambda t, m, b=(): salida.append((t, m)))
    monkeypatch.setattr(conversacion, "atender", lambda t, m: [f"eco {m}"])
    bot._vistos.clear()
    return salida


def evento(texto="", id="1", direccion="inbound", **mensaje):
    cuerpo = {"text": {"body": texto}} if texto else {}
    return {
        "message": {"id": id, "from": "573000000000", "type": "text", **cuerpo,
                    "kapso": {"direction": direccion}, **mensaje},
        "conversation": {"phone_number": "+573000000000"},
        "phone_number_id": "9",
    }


def publicar(cuerpo, firma=None, tipo="whatsapp.message.received"):
    crudo = json.dumps(cuerpo).encode()
    firma = firma or hmac.new(b"PRUEBA", crudo, hashlib.sha256).hexdigest()
    return TestClient(bot.app).post("/whatsapp", content=crudo, headers={
        "X-Webhook-Signature": firma, "X-Webhook-Event": tipo})


def test_webhook(enviados):
    hola = evento("¿Qué tal? ñ")
    assert publicar(hola, "falsa").status_code == 403 and not enviados
    assert publicar(hola).status_code == 200
    assert enviados == [(TEL, "eco ¿Qué tal? ñ")]
    publicar(hola)  # reintento de Kapso
    assert len(enviados) == 1
    publicar(evento(id="2", type="interactive", interactive={
        "type": "button_reply", "button_reply": {"id": "opcion_1", "title": "Sí"}}))
    assert enviados[-1] == (TEL, "eco Sí")
    publicar(evento(id="3", type="audio"))
    assert "texto" in enviados[-1][1]
    sin_from = evento("hola", id="4")
    del sin_from["message"]["from"]
    publicar(sin_from)
    assert enviados[-1] == (TEL, "eco hola")


def test_webhook_agrupado(enviados):
    publicar({"type": "whatsapp.message.received", "batch": True,
              "data": [evento("uno"), evento("dos", id="2")]})
    assert [m for _, m in enviados] == ["eco uno", "eco dos"]


def test_webhook_ignora_lo_demas(enviados):
    publicar(evento("x"), tipo="whatsapp.message.sent")
    publicar(evento("x", id="2", direccion="outbound"))
    publicar(evento(id="3", type="reaction"))
    publicar(evento("x", id="4", kapso={"direction": "inbound", "origin": "history_sync"}))
    assert publicar({"message": None}).status_code == 200
    assert publicar([]).status_code == 200
    assert not enviados


def test_webhook_sin_configurar_rechaza():
    assert publicar(evento("hola")).status_code == 403


def test_error_no_filtra_datos(enviados, monkeypatch, caplog):
    def falla(t, m):
        raise RuntimeError(f"{t} {m}")

    monkeypatch.setattr(conversacion, "atender", falla)
    publicar(evento("SECRETO"))
    assert "problema técnico" in enviados[0][1]
    assert TEL not in caplog.text and "SECRETO" not in caplog.text


def test_envio(monkeypatch):
    pedidos = []

    class R:
        status_code = 200

    def post(url, **k):
        pedidos.append((url, k))
        return R

    monkeypatch.setattr(kapso.requests, "post", post)
    with pytest.raises(kapso.ErrorEnvio):
        kapso.enviar(TEL, "hola")
    monkeypatch.setenv("KAPSO_API_KEY", "PRUEBA")
    monkeypatch.setenv("KAPSO_PHONE_NUMBER_ID", "9")
    kapso.enviar(TEL, "hola")
    url, k = pedidos[0]
    assert url == "https://api.kapso.ai/meta/whatsapp/v24.0/9/messages"
    assert k["headers"] == {"X-API-Key": "PRUEBA"}
    assert k["json"] == {"messaging_product": "whatsapp", "to": "573000000000",
                         "type": "text", "text": {"body": "hola"}}
    for texto in (mensajes.aviso(), mensajes.oferta("estadisticas"), mensajes.oferta("pasaporte")):
        kapso.enviar(TEL, texto, mensajes.botones(texto))
        interactivo = pedidos[-1][1]["json"]["interactive"]
        assert [b["reply"]["title"] for b in interactivo["action"]["buttons"]] == ["Sí", "No"]
    assert mensajes.botones(mensajes.OTRA) == ()
    R.status_code = 401
    with pytest.raises(kapso.ErrorEnvio) as e:
        kapso.enviar(TEL, "SECRETO")
    assert TEL not in str(e.value) and "SECRETO" not in str(e.value)


def test_dividir_mensajes_largos():
    texto = "\n\n".join(["a" * 900, "b" * 900, "palabra " * 900])
    partes = kapso.dividir(texto)
    assert all(0 < len(p) <= kapso.LIMITE for p in partes)
    assert "".join(partes).replace("\n", "").replace(" ", "") == texto.replace("\n", "").replace(" ", "")
    assert kapso.dividir("hola") == ["hola"]


def test_el_codigo_llega_por_whatsapp_y_no_se_ve(monkeypatch):
    from streamlit.testing.v1 import AppTest

    enviados = []
    for clave in ("KAPSO_API_KEY", "KAPSO_PHONE_NUMBER_ID", "DATABASE_URL"):
        monkeypatch.setenv(clave, "PRUEBA")
    monkeypatch.setattr(pasaporte, "solicitar_codigo", lambda t: "482913")
    monkeypatch.setattr(kapso, "enviar", lambda t, m: enviados.append((t, m)))
    at = AppTest.from_file("../paginas/mi_pasaporte.py", default_timeout=60).run()
    at.text_input[0].input("300 000 0000")
    at.button[0].click().run()
    assert enviados[0][0] == TEL and "482913" in enviados[0][1]
    assert not at.exception and "codigo_demo" not in at.session_state
    assert "482913" not in " ".join(e.value for t in ("info", "markdown", "warning") for e in at.get(t))


def test_dice_su_localidad_y_recibe_la_sede_mas_cercana(bot_listo, monkeypatch):
    fila = next(f for f in _rutas_reales() if f["id"] == "pol_con_004")
    datos = {"municipio": "desconocido"}
    c = Clasificacion("convivencia", fila["subcategoria"], "alta", False, datos)
    monkeypatch.setattr(flujo, "iniciar", lambda relato: flujo.Resultado("ruta", False, c, fila=fila))
    monkeypatch.setattr(rutas, "rutas", lambda: [fila])
    decir("hola"), decir("sí")
    r = decir("mi vecino hace mucho ruido")
    assert "En qué *municipio*" in r and "Estadísticas" not in r  # una pregunta a la vez
    assert mensajes.botones(r) == ("Saltar",)
    r = decir("Bogotá")
    assert "La opción que más te conviene" in r and "En qué *localidad*" in r
    assert "Estadísticas" not in r
    assert "No encontré ese lugar" in decir("por la casa de mi tía")
    r = decir("Vivo en Suba.")
    assert "Queda en Suba" in r and "Estadísticas" in r and "¿En qué" not in r
    assert "Responde *SÍ* o *NO*" in decir("cualquier cosa")
    assert "Mi pasaporte" in decir("no")

    decir("nuevo"), decir("mi vecino hace mucho ruido")
    r = decir("Saltar")
    assert "Estadísticas" in r and "conviene" not in r


def test_entiende_como_dicen_el_lugar():
    for texto, municipio, localidad in (
        ("Bosa", "Bogotá", "Bosa"), ("en bosa.", "Bogotá", "Bosa"),
        ("Estoy en Bosa, Bogotá", "Bogotá", "Bosa"), ("localidad de Bosa", "Bogotá", "Bosa"),
        ("vivo en Chía", "Chía Cundinamarca", None), ("Barbosa, Santander", "Barbosa Santander", None),
        ("en El Encanto", "El Encanto Amazonas", None), ("Bogotá D.C.", "Bogotá", None),
        ("Barbosa", None, None), ("sí", None, None),
    ):
        d = conversacion._donde(texto)
        assert (d.get("municipio"), d.get("localidad")) == (municipio, localidad), texto


def _rutas_reales():
    return json.loads((RAIZ / "data" / "rutas.json").read_text(encoding="utf-8"))
