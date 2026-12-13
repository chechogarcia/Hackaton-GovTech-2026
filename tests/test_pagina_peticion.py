"""Recorre la página de derecho de petición de principio a fin, sin base de datos. Datos ficticios."""
from streamlit.testing.v1 import AppTest


def boton(at, inicio):
    return next(b for b in at.button if b.label.startswith(inicio))


def texto(at):
    return " ".join(str(e.value) for t in ("subheader", "markdown", "success", "error", "info", "warning", "text", "caption")
                    for e in at.get(t))


def responder(at, valor):
    (at.text_area or at.text_input)[0].input(valor)
    at.button(key="FormSubmitter:" + at.session_state.pet_paso + "-Seguir").click().run()


def test_recorrido_completo():
    at = AppTest.from_file("../paginas/peticion.py", default_timeout=30).run()
    assert not at.exception
    boton(at, "Empezar").click().run()
    assert at.session_state.pet_paso == "entidad"
    responder(at, "Comisaría de Familia PRUEBA")
    assert at.session_state.pet_paso == "pedidos"
    boton(at, "➕ Copia del acta").click().run()
    boton(at, "Seguir").click().run()
    assert at.session_state.pet_paso == "hechos"
    responder(at, "Firmé un acuerdo y no tengo copia.")
    responder(at, "CONSULTANTE DEMO")
    responder(at, "abc")  # documento inválido: no avanza
    assert at.session_state.pet_paso == "cedula" and "solo los números" in texto(at)
    responder(at, "1000000001")
    at.text_input[0].input("demo@ejemplo.org")
    at.button(key="FormSubmitter:contacto-Seguir").click().run()
    responder(at, "Bogotá")
    assert at.session_state.pet_paso == "revisar"
    assert "Vas a pedir" in texto(at) and "10 días hábiles" in texto(at)

    # Agrega otro pedido desde la revisión y vuelve
    boton(at, "➕ Quiero pedir también").click().run()
    boton(at, "➕ En qué va tu trámite").click().run()
    boton(at, "Seguir").click().run()
    assert at.session_state.pet_paso == "revisar" and len(at.session_state.pet.pedidos) == 2

    boton(at, "👍 Me gusta").click().run()
    assert at.session_state.pet_paso == "enviar"
    assert at.get("download_button")
    at.button(key="FormSubmitter:entrega-Ya la entregué").click().run()
    assert "Por ley tienen 10 días hábiles" in texto(at) and "Mi pasaporte" in texto(at)
    assert not at.exception


def test_si_cambia_algo_pide_aprobar_otra_vez():
    at = AppTest.from_file("../paginas/peticion.py", default_timeout=30).run()
    from core.peticion import Pedido, Peticion
    at.session_state.pet = Peticion(entidad="X", ciudad="Y", pedidos=[Pedido("Copia.", "informacion")],
                                    hechos="H.", nombre="N", cedula="1000000001", correo="a@b.co")
    at.session_state.pet_paso = "enviar"
    at.session_state.pet_aprobada = "otra"
    at.run()
    assert "Cambiaste algo" in texto(at) and not at.get("download_button")


# --- Guardar en Mi pasaporte y entidad sugerida ---
def _lista(entidad):
    from core.peticion import Pedido, Peticion
    return Peticion(entidad=entidad, ciudad="Y", pedidos=[Pedido("Copia.", "informacion")],
                    hechos="H.", nombre="N", cedula="1000000001", correo="a@b.co")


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
