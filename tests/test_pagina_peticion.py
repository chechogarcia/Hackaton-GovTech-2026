"""Recorre la página de derecho de petición como lo haría una persona. Datos ficticios.

El envío por correo se prueba contra un servidor SMTP local de verdad (tests/smtp_local.py).
"""
import pytest
from streamlit.testing.v1 import AppTest

from core.flujo import Resultado
from core.interprete import Clasificacion
from core.peticion import Pedido, Peticion
from tests.smtp_local import ServidorSMTP

PAGINA = "../paginas/peticion.py"


def abrir():
    return AppTest.from_file(PAGINA, default_timeout=30).run()


def boton(at, inicio):
    return next(b for b in at.button if b.label.startswith(inicio))


def texto(at):
    tipos = ("subheader", "markdown", "success", "error", "info", "warning", "text", "caption")
    return " ".join(str(e.value) for t in tipos for e in at.get(t))


def enviar_formulario(at, formulario, etiqueta="Seguir"):
    at.button(key=f"FormSubmitter:{formulario}-{etiqueta}").click().run()


def llenar_datos(at):
    at.text_input[0].input("CONSULTANTE DEMO")
    enviar_formulario(at, "nombre")
    at.text_input[0].input("12")  # documento inválido: no avanza
    enviar_formulario(at, "cedula")
    assert at.session_state.pet_paso == "cedula" and "Revisa el número" in texto(at)
    at.text_input[0].input("1000000001")
    enviar_formulario(at, "cedula")
    at.text_input[0].input("demo@ejemplo")  # correo inválido
    enviar_formulario(at, "contacto")
    assert "Revisa el correo" in texto(at)
    at.text_input[0].input("demo@ejemplo.org")
    at.text_input[1].input("3100000000")
    enviar_formulario(at, "contacto")


def test_desde_cero_con_ida_y_vuelta():
    at = abrir()
    assert not at.exception
    boton(at, "Empezar").click().run()
    at.text_input[0].input("Comisaría de Familia PRUEBA")
    enviar_formulario(at, "entidad")
    assert at.session_state.pet_paso == "pedidos"
    boton(at, "➕ Quiero saber si revisaron").click().run()
    boton(at, "Seguir").click().run()
    assert at.session_state.pet_paso == "hechos"
    at.text_area[0].input("Pedí seguimiento en marzo. No me respondieron.")
    enviar_formulario(at, "hecho", "Agregar")
    assert at.session_state.pet.hechos == ["Pedí seguimiento en marzo.", "No me respondieron."]
    boton(at, "Seguir").click().run()
    llenar_datos(at)
    at.text_input[0].input("Bogotá")
    enviar_formulario(at, "ciudad")
    assert at.session_state.pet_paso == "revisar"
    assert "Lo que pides" in texto(at) and "10 días hábiles" in texto(at)

    # La persona cambia un pedido, agrega otro y quita uno
    at.text_area[0].input("Que me informen qué seguimiento hicieron en marzo de 2026.").run()
    boton(at, "Me gusta así").click().run()
    assert at.session_state.pet.pedidos[0].texto == "Que me informen qué seguimiento hicieron en marzo de 2026."
    boton(at, "➕ Quiero pedir también").click().run()
    boton(at, "➕ Quiero saber en qué va").click().run()
    boton(at, "Seguir").click().run()
    assert len(at.session_state.pet.pedidos) == 2
    boton(at, "No quiero pedir esto").click().run()
    assert len(at.session_state.pet.pedidos) == 1

    boton(at, "👍 Está bien").click().run()
    assert at.session_state.pet_paso == "enviar" and at.get("download_button")
    assert "no está activo" in texto(at)  # sin SMTP configurado: correo propio o PDF
    enviar_formulario(at, "entrega", "Ya la entregué")
    assert "Por ley tienen 10 días hábiles" in texto(at) and "Mi pasaporte" in texto(at)
    assert not at.exception


def test_empieza_con_lo_que_ya_conto():
    at = AppTest.from_file(PAGINA, default_timeout=30)
    fila = {"autoridad": "Comisaría de Familia PRUEBA", "descripcion_corta": "Cuota ya fijada que no se paga",
            "norma": "Norma PRUEBA, art. 1"}
    at.session_state.resultado = Resultado(
        tipo="ruta", riesgo=False, fila=fila,
        clasificacion=Clasificacion("cuota_alimentos", "incumplimiento", "alta", False, {"municipio": "Bogotá"}),
    )
    at.session_state.relato_peticion = "En marzo firmamos la cuota en la comisaría. No me dieron copia del acta"
    at.run()
    boton(at, "Empezar con lo que ya me contaste").click().run()
    p = at.session_state.pet
    assert p.entidad == "Comisaría de Familia PRUEBA" and p.ciudad == "Bogotá"
    assert p.hechos == ["En marzo firmamos la cuota en la comisaría.", "No me dieron copia del acta."]
    assert at.session_state.pet_paso == "entidad"  # confirma la oficina exacta
    assert "nombre exacto de la oficina" in texto(at)
    at.text_input[0].input("Comisaría de Familia PRUEBA de Bosa")
    enviar_formulario(at, "entidad")
    assert at.session_state.pet.entidad == "Comisaría de Familia PRUEBA de Bosa"
    assert at.session_state.pet_paso == "pedidos"  # después solo pregunta lo que falta


def test_con_riesgo_no_reutiliza_el_relato():
    at = AppTest.from_file(PAGINA, default_timeout=30)
    at.session_state.resultado = Resultado(tipo="ruta", riesgo=True, fila={"autoridad": "X"})
    at.run()
    assert not any(b.label.startswith("Empezar con lo que") for b in at.button)


def lista():
    return Peticion(entidad="Comisaría de Familia PRUEBA", ciudad="Bogotá",
                    pedidos=[Pedido("Copia del acta.", "informacion")], hechos=["Firmé un acuerdo."],
                    nombre="CONSULTANTE DEMO", cedula="1000000001", correo="demo@ejemplo.org")


def test_si_cambia_algo_pide_aprobar_otra_vez():
    at = AppTest.from_file(PAGINA, default_timeout=30)
    at.session_state.pet, at.session_state.pet_paso, at.session_state.pet_aprobada = lista(), "enviar", "otra"
    at.run()
    assert "Cambiaste algo" in texto(at) and not at.get("download_button")


@pytest.fixture
def smtp(monkeypatch):
    servidor = ServidorSMTP()
    for clave, valor in {"SMTP_HOST": "127.0.0.1", "SMTP_PORT": str(servidor.puerto), "SMTP_TLS": "false",
                         "SMTP_REMITENTE": "CercanIA PRUEBA <peticiones@cercania.test>"}.items():
        monkeypatch.setenv(clave, valor)
    yield servidor
    servidor.shutdown()
    servidor.server_close()


def test_envia_por_correo_una_sola_vez(smtp):
    at = AppTest.from_file(PAGINA, default_timeout=30)
    at.session_state.pet, at.session_state.pet_paso = lista(), "revisar"
    at.run()
    boton(at, "👍 Está bien").click().run()
    at.text_input(key="pet_correo_entidad").input("pqrs@entidad.test").run()
    boton(at, "✉️ Enviar ahora").click().run()
    assert not at.exception
    assert len(smtp.recibidos) == 1
    recibido = smtp.recibidos[0]
    assert set(recibido["destinos"]) == {"pqrs@entidad.test", "demo@ejemplo.org"}
    cuerpo = recibido["mensaje"].get_body(("plain",)).get_content()
    assert "PRIMERA. Copia del acta." in cuerpo and "ASUNTO: DERECHO DE PETICIÓN" in cuerpo
    assert "Enviamos tu petición a pqrs@entidad.test" in texto(at)
    assert "Por ley tienen 10 días hábiles" in texto(at)
    at.run()  # volver a cargar no reenvía
    assert len(smtp.recibidos) == 1


# --- Guardar en Mi pasaporte y entidad sugerida ---
def _lista(entidad):
    from core.peticion import Pedido, Peticion
    return Peticion(entidad=entidad, ciudad="Y", pedidos=[Pedido("Copia.", "informacion")],
                    hechos=["H."], nombre="N", cedula="1000000001", correo="a@b.co")


def _entregar(at, p):
    from core import peticion, seguimiento
    at.session_state.pet, at.session_state.pet_paso = p, "enviar"
    at.session_state.pet_aprobada = peticion.huella(p, seguimiento.hoy())
    at.run()
    at.button(key="FormSubmitter:entrega-Ya la entregué").click().run()
    boton(at, "📌 Guardar").click().run()
    assert "Guardada en Mi pasaporte" in texto(at) and "avisamos" not in texto(at)


def test_la_segunda_peticion_tambien_se_guarda(monkeypatch):
    from core import db, seguimiento
    guardadas = []
    monkeypatch.setattr(db, "disponible", lambda: True)
    monkeypatch.setattr(seguimiento, "registrar", lambda _, entidad, *a: guardadas.append(entidad))
    at = AppTest.from_file("../paginas/peticion.py", default_timeout=30)
    at.session_state.pasaporte = "prueba"
    _entregar(at.run(), _lista("Entidad A"))
    boton(at, "Empezar otra").click().run()
    _entregar(at, _lista("Entidad B"))
    assert guardadas == ["Entidad A", "Entidad B"]


def test_sugiere_el_lugar_y_no_el_primer_paso():
    import json
    from pathlib import Path

    from core import flujo
    from core.interprete import Clasificacion
    filas = json.loads((Path(__file__).parent.parent / "data/rutas.json").read_text(encoding="utf-8"))
    f = next(x for x in filas if x["autoridad"].startswith("Propuesta de pago") and x["acudir_a"])
    for riesgo in (False, True):
        at = AppTest.from_file("../paginas/peticion.py", default_timeout=30)
        c = Clasificacion(f["categoria"], f["subcategoria"], "alta", riesgo, {})
        at.session_state.resultado = flujo.Resultado("ruta", riesgo, c, fila=f)
        at.session_state.pet_paso = "entidad"
        at.run()
        usar = [b.label for b in at.button if b.label.startswith("Usar:")]
        assert usar == ([] if riesgo else [f"Usar: {f['acudir_a']}"])


def test_sin_la_tabla_el_pasaporte_sigue(monkeypatch):
    import psycopg

    from core import db, seguimiento

    def falla():
        raise psycopg.errors.UndefinedTable()

    monkeypatch.setattr(db, "conexion", falla)
    assert seguimiento.listar("prueba") == []


def test_pqr_por_entidad_y_pregunta_sin_inventar_hechos():
    at = abrir()
    boton(at, "Empezar").click().run()
    at.text_input[0].input("EPS de prueba")
    enviar_formulario(at, "entidad")
    assert at.selectbox[0].value == "EPS"
    boton(at, "➕ No me entregan").click().run()
    assert at.session_state.pet.pedidos[0].tipo == "general"
    boton(at, "Seguir").click().run()
    assert "¿Qué te falta por recibir" in texto(at)
    assert not at.session_state.pet.hechos
    boton(at, "← Volver").click().run()
    boton(at, "← Volver").click().run()
    at.text_input[0].input("Banco de prueba")
    enviar_formulario(at, "entidad")
    assert at.selectbox[0].value == "Banco o billetera digital"
    assert len(at.session_state.pet.pedidos) == 1
    boton(at, "Quitar").click().run()
    boton(at, "➕ Hay un movimiento").click().run()
    assert "operación" in at.session_state.pet.pedidos[0].texto
    assert not at.exception


def test_pqr_se_puede_elegir_el_sector_sin_cambiar_el_destinatario():
    at = abrir()
    boton(at, "Empezar").click().run()
    at.text_input[0].input("Entidad de prueba")
    enviar_formulario(at, "entidad")
    assert at.selectbox[0].value == "Otra entidad"
    at.selectbox[0].select("EPS").run()
    boton(at, "➕ No me dan cita").click().run()
    assert at.session_state.pet.entidad == "Entidad de prueba"
    assert at.selectbox[0].value == "EPS"
    assert not at.exception
