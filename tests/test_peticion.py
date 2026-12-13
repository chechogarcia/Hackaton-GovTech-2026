"""Derecho de petición con el modelo del equipo: escrito, versión sencilla, aprobación y avisos."""
from datetime import date

from core import peticion
from core.peticion import Pedido, Peticion

HOY = date(2026, 12, 13)
FILA = {"autoridad": "Comisaría de Familia PRUEBA", "descripcion_corta": "Incumplimiento de la cuota ya fijada",
        "norma": "Norma PRUEBA, art. 1"}


def ejemplo() -> Peticion:
    return Peticion(
        entidad="Comisaría de Familia PRUEBA", ciudad="Bogotá",
        pedidos=[Pedido("Que me entreguen copia del acta que firmé.", "informacion"),
                 Pedido("Que me informen en qué va mi trámite.", "general")],
        hechos=["Firmé un acuerdo en marzo.", "No me dieron copia."],
        nombre="CONSULTANTE DEMO", cedula="1000000001", celular="3100000000", correo="demo@ejemplo.org",
    )


def test_pregunta_en_orden_lo_que_falta():
    assert peticion.faltantes(Peticion()) == ["entidad", "pedidos", "hechos", "nombre", "cedula", "contacto", "ciudad"]
    assert peticion.faltantes(ejemplo()) == []


def test_usa_lo_que_la_persona_ya_conto():
    p = peticion.desde_orientacion(FILA, {"municipio": "Bogotá"},
                                   "En marzo firmamos un acuerdo. No me dieron copia\ny dejó de pagar en agosto")
    assert p.entidad == "Comisaría de Familia PRUEBA" and p.ciudad == "Bogotá"
    assert p.hechos == ["En marzo firmamos un acuerdo.", "No me dieron copia.", "Y dejó de pagar en agosto."]
    assert p.situacion and p.norma == "Norma PRUEBA, art. 1"
    assert peticion.faltantes(p) == ["pedidos", "nombre", "cedula", "contacto"]
    assert peticion.desde_orientacion(None, {"municipio": "desconocido"}).ciudad == ""


def test_escrito_sigue_el_modelo():
    texto = peticion.formal(ejemplo(), HOY)
    orden = ["Bogotá, 13 de diciembre de 2026", "Señores,", "Comisaría de Familia PRUEBA", "E.", "ASUNTO: DERECHO DE PETICIÓN",
             "CONSULTANTE DEMO, mayor de edad, con Cédula de Ciudadanía No. 1000000001", "artículo 23",
             "Ley 1437 de 2011", "Ley 1755 de 2015", "con el fin de solicitarle:",
             "I. HECHOS:", "PRIMERO. Firmé un acuerdo en marzo.", "SEGUNDO. No me dieron copia.",
             "II. CONSIDERACIONES:", "diez (10) días", "quince (15) días",
             "III. PETICIÓN:", "PRIMERA. Que me entreguen copia", "SEGUNDA. Que me informen",
             "IV. NOTIFICACIONES", "Celular: 3100000000", "Correo Electrónico: demo@ejemplo.org",
             "Cordialmente,", "C.C. 1000000001"]
    posiciones = [texto.index(parte) for parte in orden]
    assert posiciones == sorted(posiciones)
    assert "identificado" not in texto  # no se supone el género


def test_consideraciones_desde_la_ruta_y_anexos():
    p = ejemplo()
    p.situacion, p.norma, p.anexos = FILA["descripcion_corta"], FILA["norma"], ["Copia de mi cédula"]
    texto = peticion.formal(p, HOY)
    assert "corresponde a: Incumplimiento de la cuota ya fijada" in texto and "Norma PRUEBA, art. 1" in texto
    assert "IV. ANEXOS:" in texto and "V. NOTIFICACIONES" in texto


def test_otros_documentos():
    p = ejemplo()
    p.tipo_documento = "CE"
    texto = peticion.formal(p, HOY)
    assert "con Cédula de Extranjería No. 1000000001" in texto
    assert "Cédula de Extranjería 1000000001" in texto


def test_dividir_hechos():
    assert peticion.dividir_hechos("") == []
    assert peticion.dividir_hechos("Uno dos. Tres cuatro! ok") == ["Uno dos.", "Tres cuatro!"]
    assert len(peticion.dividir_hechos(". ".join(["Algo pasó"] * 20))) == peticion.MAX_HECHOS


def test_version_sencilla_de_tu_y_con_plazos():
    texto = peticion.sencillo(ejemplo())
    assert "Lo que pides" in texto and "10 días hábiles" in texto and "15 días hábiles" in texto
    assert "usted" not in texto.lower() and "CONSIDERACIONES" not in texto


def test_plazos_ordenados_y_sin_repetir():
    p = ejemplo()
    p.pedidos.append(Pedido("Otra copia.", "informacion"))
    assert peticion.plazos_de(p) == [("informacion", 10), ("general", 15)]


def test_cualquier_cambio_anula_el_visto_bueno():
    p = ejemplo()
    antes = peticion.huella(p, HOY)
    p.hechos[0] = "Otra cosa."
    assert peticion.huella(p, HOY) != antes


def test_pdf_en_memoria():
    assert peticion.pdf(ejemplo(), HOY)[:4] == b"%PDF"


def test_enlace_de_correo():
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
    assert peticion.documento_valido("1.000.000.001") and not peticion.documento_valido("12")
    assert peticion.correo_valido("a@b.co") and not peticion.correo_valido("a@b")
    assert peticion.celular_valido("310 000 0000") and peticion.celular_valido("") and not peticion.celular_valido("abc")
