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
