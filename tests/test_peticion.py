"""Derecho de petición: escrito, versión sencilla, aprobación y avisos. Datos ficticios."""
from datetime import date

from core import peticion
from core.peticion import Pedido, Peticion

HOY = date(2026, 12, 13)


def ejemplo() -> Peticion:
    return Peticion(
        entidad="Comisaría de Familia PRUEBA", ciudad="Bogotá",
        pedidos=[Pedido("Que me entreguen copia del acta que firmé.", "informacion"),
                 Pedido("Que me informen en qué va mi trámite.", "general")],
        hechos="Firmé un acuerdo y no tengo copia.", nombre="CONSULTANTE DEMO", cedula="1000000001",
        correo="demo@ejemplo.org",
    )


def test_pregunta_en_orden_lo_que_falta():
    assert peticion.faltantes(Peticion()) == ["entidad", "pedidos", "hechos", "nombre", "cedula", "contacto", "ciudad"]
    assert peticion.faltantes(ejemplo()) == []


def test_escrito_con_los_requisitos_del_articulo_16():
    texto = peticion.formal(ejemplo(), HOY)
    for parte in ("Comisaría de Familia PRUEBA", "CONSULTANTE DEMO", "1000000001", "I. HECHOS",
                  "II. PETICIONES", "1. Que me entreguen copia", "2. Que me informen", "demo@ejemplo.org",
                  "Ley 1755 de 2015", "diez (10) días", "quince (15) días", "13 de diciembre de 2026"):
        assert parte in texto


def test_version_sencilla_de_tu_y_con_plazos():
    texto = peticion.sencillo(ejemplo())
    assert "Vas a pedir" in texto and "10 días hábiles" in texto and "15 días hábiles" in texto
    assert "usted" not in texto.lower()


def test_plazos_ordenados_y_sin_repetir():
    p = ejemplo()
    p.pedidos.append(Pedido("Otra copia.", "informacion"))
    assert peticion.plazos_de(p) == [("informacion", 10), ("general", 15)]


def test_cualquier_cambio_anula_el_visto_bueno():
    p = ejemplo()
    antes = peticion.huella(p, HOY)
    p.pedidos.pop()
    assert peticion.huella(p, HOY) != antes


def test_pdf_en_memoria():
    assert peticion.pdf(ejemplo(), HOY)[:4] == b"%PDF"


def test_enlace_de_correo_no_lleva_datos_fuera_del_cuerpo():
    enlace = peticion.enlace_correo(ejemplo(), HOY, "pqrs@entidad.gov.co")
    assert enlace.startswith("mailto:pqrs%40entidad.gov.co?subject=")


def test_mensaje_al_entregar_calcula_la_fecha():
    texto = peticion.mensaje_radicada("la Comisaría", HOY, 15)
    assert "15 días hábiles" in texto and "martes 5 de enero de 2027" in texto
    assert "te avisamos" not in texto  # sin seguimiento guardado no se promete el aviso
    assert "te avisamos" in peticion.mensaje_radicada("la Comisaría", HOY, 15, con_aviso=True)


def fila(**cambios):
    return {"estado": "esperando", "entidad": "La entidad", "fecha_limite": date(2027, 1, 5),
            "aviso_hoy": False, "aviso_vencida": False, **cambios}


def test_avisos():
    assert peticion.aviso_del_dia(fila(), date(2027, 1, 4)) is None
    assert peticion.aviso_del_dia(fila(), date(2027, 1, 5))[0] == "vence_hoy"
    clave, texto = peticion.aviso_del_dia(fila(), date(2027, 1, 6))
    assert clave == "vencida" and "tutela" in texto and "Defensoría" in texto
    assert peticion.aviso_del_dia(fila(aviso_hoy=True), date(2027, 1, 5)) is None
    assert peticion.aviso_del_dia(fila(estado="respondida"), date(2027, 1, 6)) is None


def test_prorroga_hasta_el_doble():
    assert peticion.prorroga_valida(HOY, 15, date(2027, 1, 20))
    assert not peticion.prorroga_valida(HOY, 15, date(2027, 3, 1))


def test_validaciones():
    assert peticion.documento_valido("1.000.000.001") and not peticion.documento_valido("abc")
    assert peticion.correo_valido("a@b.co") and not peticion.correo_valido("a@b")
