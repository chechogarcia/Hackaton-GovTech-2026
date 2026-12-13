"""Pruebas sin red: el LLM se reemplaza por respuestas fijas."""
import json
from pathlib import Path

import pytest

from core import config, divipola, flujo, interprete, llm, monto, rutas, ubicacion, validador
from core.config import RAIZ
from core.interprete import Clasificacion
from whatsapp import mensajes


def fila(id, categoria, subcategoria, condiciones=None, letra="A"):
    return {
        "id": id, "categoria": categoria, "subcategoria": subcategoria,
        "tipo_responsabilidad": "no_aplica", "descripcion_corta": f"Caso {id}", "ejemplos": ["x"],
        "condiciones": condiciones or {}, "autoridad": f"PRUEBA Autoridad {letra}",
        "requisito_previo": "ninguno", "norma": f"PRUEBA Ley {ord(letra)} de 1900, art. 7",
        "texto_norma": "PRUEBA", "si_falla": "", "llevar": [], "canal_alternativo": "ninguno",
        "fuente": "PRUEBA",
    }


TABLA = [
    fila("a1", "arriendo", "deposito", letra="A"),
    fila("a2", "arriendo", "desalojo", letra="B"),
    fila("c1", "cuota", "incumplimiento", {"hay_menores": "si"}, "C"),
    fila("c2", "cuota", "incumplimiento", {"hay_menores": "no"}, "D"),
    fila("m1", "ruido", "ruido", {"municipio": "Bogotá"}, "E"),
]
BUENA = {"por_que": "Porque sí.", "antes": "Ve directo.", "siguiente_paso": "Ve hoy."}


@pytest.fixture
def simular(monkeypatch):
    original = rutas.cargar
    monkeypatch.setattr(rutas, "cargar", lambda n: TABLA if n == "rutas" else original(n))

    def _simular(categoria="arriendo", subcategoria="deposito", explicacion=BUENA,
                 verificacion=(True, "ninguna"), **extra):
        datos = {"hay_menores": extra.pop("hay_menores", "desconocido")}
        clasificacion = {
            "categoria": categoria, "subcategoria": subcategoria, "confianza": "alta",
            "riesgo": False, "municipio": "desconocido", "datos": datos, **extra,
        }

        def pedir_json(modelo, sistema, mensaje, esquema):
            if "consistente" in esquema["properties"]:
                assert "RELATO" not in mensaje
                r = verificacion
                if not isinstance(r, Exception):
                    return dict(zip(("consistente", "motivo"), r))
            else:
                r = clasificacion if "categoria" in esquema["properties"] else explicacion
            if isinstance(r, Exception):
                raise r
            return r

        monkeypatch.setattr(llm, "pedir_json", pedir_json)

    return _simular


def test_ruta_directa(simular):
    simular()
    r = flujo.iniciar("no me devuelven el depósito")
    assert (r.tipo, r.fila["id"], r.explicacion, r.riesgo) == ("ruta", "a1", BUENA, False)


@pytest.mark.parametrize("extra", [{"categoria": "no_se"}, {"confianza": "baja"}])
def test_sin_certeza_remite(simular, extra):
    simular(**extra)
    r = flujo.iniciar("algo raro")
    assert (r.tipo, r.motivo) == ("remision", "sin_categoria")


@pytest.mark.parametrize("valor,esperada", [("si", "c1"), ("no", "c2")])
def test_pregunta_y_continua(simular, valor, esperada):
    simular("cuota", "incumplimiento")
    r = flujo.iniciar("no me pagan la cuota")
    assert (r.tipo, r.pregunta.clave) == ("pregunta", "hay_menores")
    assert flujo.responder(r, valor).fila["id"] == esperada


def test_no_sabe_remite_sin_repetir_la_pregunta(simular):
    simular("cuota", "incumplimiento")
    r = flujo.responder(flujo.iniciar("no me pagan la cuota"), "desconocido")
    assert (r.tipo, r.motivo) == ("remision", "datos_insuficientes")


def test_subcategoria_desconocida_se_pregunta(simular):
    simular(subcategoria="ninguna")
    r = flujo.iniciar("tengo un lío con el dueño")
    assert r.pregunta.clave == "subcategoria"
    assert flujo.responder(r, "desalojo").fila["id"] == "a2"
    r = flujo.iniciar("tengo un lío con el dueño")
    assert flujo.responder(r, "ninguna").tipo == "remision"


def test_subcategoria_de_otra_categoria_se_descarta(simular):
    simular(subcategoria="incumplimiento")
    assert flujo.iniciar("un lío con el dueño").pregunta.clave == "subcategoria"


def test_municipio_se_compara_sin_tildes(simular):
    simular("ruido", "ruido")
    r = flujo.iniciar("el vecino hace ruido")
    assert r.pregunta.clave == "municipio"
    assert flujo.responder(r, "bogota").fila["id"] == "m1"
    r = flujo.iniciar("el vecino hace ruido")
    assert flujo.responder(r, "Cali").tipo == "remision"


def test_filas_iguales_con_rutas_distintas_remiten(simular, monkeypatch):
    simular()
    monkeypatch.setattr(rutas, "rutas", lambda: [*TABLA, fila("a3", "arriendo", "deposito", letra="Z")])
    assert flujo.iniciar("no me devuelven el depósito").motivo == "varias_rutas"


def test_alerta_marca_riesgo_aunque_el_llm_no_lo_vea(simular):
    simular()
    assert flujo.iniciar("El dueño ME AMENAZO, y no devuelve el depósito").riesgo


def test_alerta_funciona_si_falla_el_llm(simular, monkeypatch):
    def falla(*_):
        raise llm.ErrorLLM("x")

    monkeypatch.setattr(llm, "pedir_json", falla)
    r = flujo.iniciar("mi pareja me pega")
    assert (r.tipo, r.motivo, r.riesgo) == ("remision", "error_tecnico", True)


def test_alerta_exige_palabras_completas():
    assert not interprete.hay_alerta("el perro come pegado a mi puerta")


def test_alerta_reconoce_todas_las_frases_de_los_abogados():
    frases = (Path(__file__).parent / "datos" / "frases_riesgo.txt").read_text(encoding="utf-8")
    assert [f for f in frases.splitlines() if not interprete.hay_alerta(f)] == []


@pytest.mark.parametrize("relato", [
    "La EPS no le pone la vacuna a mi bebé", "Me toca pagar un impuesto muy alto",
    "Quiero obligar a mi vecino a pintar la fachada", "El juez ordenó embargo y secuestro del carro",
    "Dejaron cortar el agua por no pagar", "Quiero tocar el tema del contrato con el dueño",
    "Puso un candado en el camino", "Viola el reglamento del conjunto", "Me pagaron con un cheque",
])
def test_alerta_no_se_activa_con_usos_normales(relato):
    assert not interprete.hay_alerta(relato)


@pytest.mark.parametrize("cambio,rechazo", [
    ({"explicacion": llm.ErrorLLM("x")}, "redactor_error"),
    ({"explicacion": {**BUENA, "por_que": "Lo dice la Ley 820 de 2003."}}, "validador"),
    ({"verificacion": (False, "inventa un plazo")}, "verificador"),
    ({"verificacion": llm.ErrorLLM("x")}, "verificador_error"),
])
def test_explicacion_mala_muestra_la_fila(simular, cambio, rechazo):
    simular(**cambio)
    r = flujo.iniciar("RELATO no me devuelven el depósito")
    assert (r.tipo, r.fila["id"], r.explicacion, r.rechazo) == ("ruta", "a1", None, rechazo)


def test_como_llegar():
    assert ubicacion.como_llegar("Casa & Justicia", "Bogotá").endswith(
        "search/?api=1&query=Casa%20%26%20Justicia%2C%20Bogot%C3%A1%2C%20Colombia")
    assert "desconocido" not in ubicacion.como_llegar("Casa", "desconocido")
    con_direccion = ubicacion.como_llegar("Casa", "Cali", "Calle 5 # 10-20")
    assert "dir/?api=1&destination=Calle%205%20%23%2010-20%2C%20Cali" in con_direccion
    assert con_direccion.endswith("&travelmode=transit")


@pytest.mark.parametrize("texto,valida", [
    ("Lo dice la Ley 65 de 1900, artículo 7.", True),
    ("Lo dice la Ley 65.", True),
    ("Lo dice la Ley 65 de 1991.", False),
    ("Lo dice el Decreto 65 de 1900.", False),
    ("Mira el artículo 8.", False),
    ("Mira los artículos 7 y 9.", False),
    ("Según el Código Civil.", False),
    ("Según la Constitución.", False),
    ("Ve a la PRUEBA Autoridad B.", False),
])
def test_validador(simular, texto, valida):
    simular()
    assert validador.es_valida({"por_que": texto}, TABLA[0]) is valida


def test_el_relato_no_queda_en_el_resultado(simular):
    simular("cuota", "incumplimiento")
    assert "SECRETO" not in repr(flujo.iniciar("SECRETO no me pagan la cuota"))


def test_tabla_real_bien_formada(monkeypatch):
    def cargar(nombre):
        return json.loads((config.RAIZ / "data" / f"{nombre}.json").read_text(encoding="utf-8"))

    monkeypatch.setattr(rutas, "cargar", cargar)
    filas = rutas.rutas()
    assert len({f["id"] for f in filas}) == len(filas)
    columnas = {*fila("x", "y", "z"), "aprobada", "acudir_a", "estrategia", "prioridad",
                "autoridad_competente", "alcance", "fundamento",
                "metodos", "activa_con", "abogado", "sedes", "abogado_por_monto", "seguridad"}
    preguntas = rutas.cargar("preguntas")
    for f in filas:
        assert set(f) == columnas, f["id"]
        assert f["tipo_responsabilidad"] in ("contractual", "extracontractual", "no_aplica")
        assert f["categoria"] in rutas.cargar("categorias")
        assert all(c in preguntas for c in f["condiciones"])
    json.dumps(interprete._esquema())


# --- Reglas de los abogados: protección primero y acuerdo solo si es seguro -----------------


@pytest.fixture
def tabla_reglas(monkeypatch):
    base = {"si_falla": "PRUEBA si falla", "descripcion_corta": "PRUEBA", "llevar": [],
            "texto_norma": "PRUEBA", "canal_alternativo": "ninguno", "requisito_previo": "ninguno",
            "norma": "PRUEBA Ley 1 de 2000", "ejemplos": ["PRUEBA"], "condiciones": {},
            "tipo_responsabilidad": "no_aplica", "activa_con": "", "acudir_a": ""}
    tabla = [
        {**base, "id": "acuerdo", "categoria": "deuda", "subcategoria": "prestamo",
         "autoridad": "PRUEBA Propuesta", "acudir_a": "PRUEBA Centro",
         "estrategia": "acuerdo_voluntario"},
        {**base, "id": "menor", "categoria": "familia", "subcategoria": "menor",
         "autoridad": "PRUEBA Línea", "estrategia": "proteccion", "activa_con": "menor_en_riesgo"},
        {**base, "id": "violencia", "categoria": "familia", "subcategoria": "violencia",
         "autoridad": "PRUEBA Comisaría", "estrategia": "proteccion",
         "activa_con": "violencia_familiar"},
    ]
    monkeypatch.setattr(rutas, "rutas", lambda: tabla)
    monkeypatch.setattr(flujo, "_explicar", lambda f: (None, None))


def seguir(riesgo=False, categoria="deuda", **datos):
    subcategoria = "prestamo" if categoria == "deuda" else "ninguna"
    return flujo._avanzar(Clasificacion(categoria, subcategoria, "alta", riesgo, datos), [])


def test_acuerdo_solo_si_es_seguro(tabla_reglas):
    r = seguir()
    assert r.fila["id"] == "acuerdo" and rutas.primero_acuerdo(r.fila)
    r = seguir(riesgo=True)
    assert (r.tipo, r.motivo) == ("remision", "riesgo")


def test_si_ya_lo_intento_pasa_a_la_entidad(tabla_reglas):
    r = seguir(acuerdo_fallido="si")
    assert r.fila["autoridad"] == "PRUEBA Centro" and not rutas.primero_acuerdo(r.fila)
    assert r.fila["requisito_previo"] == "PRUEBA si falla" and r.fila["id"] == "acuerdo"
    assert rutas.rutas()[0]["autoridad"] == "PRUEBA Propuesta"  # la tabla no cambia


def test_la_proteccion_va_antes_que_el_conflicto(tabla_reglas):
    assert seguir(True, violencia_familiar="si").fila["id"] == "violencia"
    r = seguir(True, violencia_familiar="si", ninos_en_casa="si")
    assert (r.fila["id"], r.fila["apoyo"]["id"]) == ("violencia", "menor")
    assert seguir(True, violencia_familiar="si", menor_en_riesgo="si").fila["id"] == "violencia"
    assert seguir(True, menor_en_riesgo="si").fila["id"] == "menor"
    assert seguir(ninos_en_casa="si").fila["id"] == "acuerdo"  # tener niños no es un riesgo
    sexual = {"violencia_sexual_menor": "si", "violencia_familiar": "si"}
    assert seguir(True, **sexual).fila["id"] == "menor"
    r = seguir(True, **sexual, violencia_contra_adulto="si")
    assert (r.fila["id"], r.fila["apoyo"]["id"]) == ("menor", "violencia")
    r = seguir(True, **sexual, violencia_contra_adulto="si", sexual_en_familia="si")
    assert (r.fila["id"], r.fila["apoyo"]["id"]) == ("violencia", "menor")
    assert seguir(True, "no_se", violencia_familiar="si").fila["id"] == "violencia"


def test_senales_van_en_el_esquema_y_no_se_preguntan(tabla_reglas):
    assert {"acuerdo_fallido", "menor_en_riesgo", "violencia_familiar"} < set(rutas.senales())
    datos = interprete._esquema()["properties"]["datos"]["properties"]
    assert datos["violencia_familiar"]["enum"] == ["si", "no"]
    assert "violencia_familiar" not in rutas.valores_de_condiciones()


# --- Apoyos de la tabla: sedes, abogado y aviso de seguridad (tabla real) ---
CONSULTORIO, CASA = "Consultorio jurídico universitario", "Casa de Justicia"
CENTRO = "Centro de conciliación en derecho de una entidad pública"


def test_todas_las_entidades_de_la_tabla_tienen_sedes():
    reales = json.loads((RAIZ / "data" / "rutas.json").read_text(encoding="utf-8"))
    lugares = {ubicacion.lugar(f) for f in reales} - {""}
    # En insolvencia no todo centro está autorizado: no se sugiere ninguno.
    sin_sede = {x for x in lugares if not ubicacion.mejores(x, "Bogotá")}
    assert not {x for x in sin_sede if "insolvencia" not in x}


def test_la_sede_depende_de_la_localidad():
    nombres = {
        x: [s["nombre"] for s in ubicacion.mejores(CONSULTORIO, "Bogotá", {"localidad": x})]
        for x in ("Suba", "Bosa", "Usaquén", "Teusaquillo")
    }
    assert len({n[0] for n in nombres.values()}) >= 3
    assert all(len(set(n)) == 3 for n in nombres.values())
    for x in ("Suba", "Kennedy", "Usme", "Fontibón"):
        mejor = ubicacion.mejores(CASA, x)[0]
        assert x in mejor["motivo"] and mejor["municipio"].startswith("Bogotá")


def test_las_sedes_confirmadas_reemplazan_a_las_del_directorio():
    bosa = [s["direccion"] for s in ubicacion.mejores(CASA, "Bosa")]
    assert "Carrera 81D No. 59A-59 Sur" in bosa and not any("81 A" in d for d in bosa)


def test_por_el_valor_no_sugiere_centros_universitarios():
    for m in ("3 millones", "200 millones"):
        tipos = {s["tipo"] for s in ubicacion.mejores(CONSULTORIO, "Medellín", {"monto": m})}
        assert ("consultorio_juridico" in tipos) == (m == "3 millones")
    assert ubicacion.mejores(CENTRO, "Bogotá", {"monto": "200 millones"})


def test_sin_sede_en_el_municipio_da_la_mas_cercana_y_una_local():
    sedes = ubicacion.mejores(CONSULTORIO, "El Encanto")
    assert sedes[0]["km"] > 0 and "línea recta" in sedes[0]["motivo"]
    quibdo = ubicacion.mejores("Comisaría de Familia", "Quibdó")  # no tiene comisaría registrada
    assert quibdo[0]["km"] > 0 and quibdo[1]["tipo"] == "comisaria_familia_por_confirmar"


def test_todos_los_municipios_tienen_a_donde_ir():
    assert len(divipola.municipios()) == 1122
    for codigo, nombre in list(divipola.municipios().items())[::25]:
        lugar = f"{nombre} {divipola.departamentos()[codigo[:2]]}"
        for entidad in (CONSULTORIO, CASA, CENTRO, "Comisaría de Familia", "Centro zonal del ICBF"):
            assert ubicacion.mejores(entidad, lugar), (lugar, entidad)


def test_localidades_y_nombres_repetidos():
    assert divipola.localidad_en("quiero que me suba el sueldo, vivo en Bogotá") is None
    assert divipola.localidad_en("vivo en Suba, Bogotá") == "Suba"
    assert divipola.codigo_municipio("Armenia") == "63001"
    assert divipola.codigo_municipio("Ciudad Bolívar") == divipola.BOGOTA
    assert divipola.codigo_municipio("Ciudad Bolívar, Antioquia") == "05101"
    assert ubicacion.falta_lugar(CASA, "desconocido") == "municipio"
    assert ubicacion.falta_lugar(CASA, "Bogotá") == "localidad"
    assert not ubicacion.falta_lugar(CASA, "Bogotá", {"localidad": "Suba"})
    assert not ubicacion.falta_lugar("Línea de emergencias 123", "")


def test_aviso_de_seguridad_solo_si_hay_encuentro():
    assert "123" in rutas.encuentro({"estrategia": "conciliacion_familia"})["si_no"]
    for estrategia in ("autogestion", "proteccion", "orientacion", "plazo", ""):
        assert rutas.encuentro({"estrategia": estrategia}) is None


def test_whatsapp_muestra_sedes_abogado_y_seguridad():
    reales = json.loads((RAIZ / "data" / "rutas.json").read_text(encoding="utf-8"))
    fila = next(f for f in reales if f["id"] == "civ_deu_005")
    c = Clasificacion("deuda", fila["subcategoria"], "alta", False, {"municipio": "Bogotá", "localidad": "Teusaquillo"})
    texto = mensajes.resultado(flujo.Resultado("ruta", False, c, fila=fila))
    assert "¿Puedes hablar con esa persona sin peligro?" in texto and "¿Necesitas abogado?" in texto
    assert "La opción que más te conviene" in texto and "Otras opciones" in texto
    assert "travelmode=transit" in texto and "Teusaquillo" in texto


# --- Monto: la persona dice cuánto dinero es y el código hace la cuenta ---
@pytest.mark.parametrize("texto,pesos", [
    ("3 millones", 3_000_000), ("800 mil", 800_000), ("2.500.000", 2_500_000),
    ("un millón y medio", 1_500_000), ("$1,5 millones", 1_500_000), ("2 palos", 2_000_000),
    ("le presté 3 millones en 2024", 3_000_000), ("300000", 300_000), ("medio millón", 500_000),
    ("treinta y cinco millones", 35_000_000), ("ciento veinte millones", 120_000_000),
    ("dos millones quinientos mil", 2_500_000), ("1'200.000", 1_200_000),
    ("no sé", None), ("bastante", None), ("3", None), ("desconocido", None), ("", None),
])
def test_leer_monto(texto, pesos):
    assert monto.leer(texto) == pesos


@pytest.fixture
def prestamo(simular, monkeypatch):
    reales = json.loads((RAIZ / "data" / "rutas.json").read_text(encoding="utf-8"))
    original = rutas.cargar

    def cargar(nombre):
        if nombre == "preguntas":
            return json.loads((RAIZ / "data" / "preguntas.json").read_text(encoding="utf-8"))
        return reales if nombre == "rutas" else original(nombre)

    monkeypatch.setattr(rutas, "cargar", cargar)

    def _prestamo(**extra):
        simular("deuda", "proceso_monitorio_deuda_verbal", **extra)
        return flujo.iniciar("le presté plata a un amigo y no me paga")

    return _prestamo


def test_pregunta_cuanto_dinero_es(prestamo):
    r = prestamo()
    assert r.pregunta.texto == "¿Cuánto dinero es?" and "salario" not in r.pregunta.ayuda
    assert flujo.responder(r, "3 millones").fila["id"] == "civ_deu_005"
    assert flujo.responder(prestamo(), "90 millones").fila["id"] == "civ_deu_017"
    assert flujo.responder(prestamo(), "No sé").motivo == "datos_insuficientes"


def test_si_no_entiende_el_monto_pregunta_otra_vez(prestamo):
    r = flujo.responder(prestamo(), "bastante")
    assert r.tipo == "pregunta" and "No entendí" in r.pregunta.texto
    assert flujo.responder(r, "3000000").fila["id"] == "civ_deu_005"
    r = flujo.responder(flujo.responder(prestamo(), "bastante"), "mucho")
    assert (r.tipo, r.motivo) == ("remision", "datos_insuficientes")


def test_con_el_monto_en_el_relato_no_pregunta(prestamo):
    r = prestamo(monto="3000000")
    assert r.fila["id"] == "civ_deu_005"
    texto = mensajes.resultado(r)
    assert "puedes hacerlo sin abogado" in texto and "salario" not in texto.lower()
    texto = mensajes.resultado(prestamo(monto="90000000"))
    assert "amparo de pobreza" in texto and "salario" not in texto.lower()


def test_hablar_con_alguien_remite(simular):
    simular("cuota", "incumplimiento")
    r = flujo.iniciar("no me pagan la cuota")
    assert list(r.pregunta.opciones.values())[-2:] == ["No sé", "Hablar con alguien"]
    assert flujo.responder(r, flujo.PERSONA).motivo == "persona"


@pytest.mark.parametrize("relato,esperado", [
    ("Hablamos normal, no me ha amenazado ni nada", False), ("Sin amenazas, solo no paga", False),
    ("No, me ha amenazado varias veces", True), ("No me ha pegado pero me amenazó", True),
    ("Nunca me ha amenazado, pero ayer me empujó", True), ("No me deja salir", True),
])
def test_alerta_entiende_la_negacion(relato, esperado):
    assert interprete.hay_alerta(relato) is esperado


def test_del_monto_solo_se_conserva_el_numero(prestamo):
    r = flujo.responder(prestamo(), "SECRETO le di 3 millones")
    assert r.clasificacion.datos["monto"] == "3000000" and "SECRETO" not in repr(r.clasificacion)
    r = flujo.responder(flujo.responder(prestamo(), "bastante"), "SECRETO")
    assert r.clasificacion.datos["monto"] == "desconocido"


# --- Temas sin ruta completa y accidentes ---
def test_tema_claro_sin_ruta_orienta_y_remite(simular):
    simular(categoria="no_se", subcategoria="ninguna", tema="garantia")
    r = flujo.iniciar("la nevera nueva no enfría")
    assert (r.tipo, r.motivo) == ("remision", "sin_categoria")
    texto = mensajes.resultado(r)
    assert flujo.tema(r)["resuelve"] in texto and "*Para empezar:*" in texto
    assert "Defensoría" in texto and "Preferimos no adivinar" not in texto


def test_tema_con_peligro_no_propone_hablar_con_la_otra_persona(simular):
    simular(categoria="no_se", subcategoria="ninguna", tema="visitas", riesgo=True)
    assert flujo.tema(flujo.iniciar("x"))["primer_paso"] == ""
    simular(categoria="no_se", subcategoria="ninguna", tema="salud_eps", riesgo=True)
    assert flujo.tema(flujo.iniciar("x"))["primer_paso"]


def test_sin_tema_remite_como_siempre(simular):
    simular(categoria="no_se", subcategoria="ninguna", tema="ninguno")
    r = flujo.iniciar("algo raro")
    assert flujo.tema(r) is None and "Preferimos no adivinar" in mensajes.resultado(r)


def test_temas_bien_formados():
    for t in rutas.cargar("temas").values():
        assert t["resuelve"] and t["ayuda"] and t["primer_paso"] and t["fuente"]
        assert t["enlace"]["url"].startswith("https://")


def test_accidente_muestra_emergencias_y_tambien_la_ruta(tabla_reglas):
    c = Clasificacion("deuda", "prestamo", "alta", True, {}, solo_accidente=True)
    r = flujo._avanzar(c, [])
    assert r.riesgo and r.fila["id"] == "acuerdo"


def test_una_amenaza_nunca_cuenta_como_accidente(simular):
    simular(riesgo=True, riesgo_solo_accidente=True)
    assert flujo.iniciar("el perro me mordió y el dueño me amenazó").clasificacion.solo_accidente is False
    assert flujo.iniciar("el perro me mordió").clasificacion.solo_accidente is True


def test_corte_de_servicios_solo_alerta_si_lo_hace_una_persona():
    assert not interprete.hay_alerta("me cortaron la luz y yo pagué")
    assert interprete.hay_alerta("el dueño me cortó la luz")
    assert interprete.hay_alerta("me cortaron el agua para sacarme")


# --- Respuestas de los abogados del 13 de diciembre ---
def test_la_persona_nunca_ve_topes():
    reales = json.loads((RAIZ / "data" / "rutas.json").read_text(encoding="utf-8"))
    for f in reales:
        for monto_dicho in ("desconocido", "3 millones", "80 millones", "200 millones"):
            vista = flujo.sin_topes(f, {"monto": monto_dicho})
            textos = " ".join(str(vista[k]) for k in (
                "descripcion_corta", "requisito_previo", "si_falla", "canal_alternativo", "alcance"))
            assert "salarios" not in textos, f["id"]
    grande = next(f for f in reales if f["id"] == "civ_deu_017")
    previo = [flujo.sin_topes(grande, {"monto": m})["requisito_previo"] for m in ("80 millones", "90 millones")]
    assert "no el centro universitario" not in previo[0] and "no el centro universitario" in previo[1]


@pytest.mark.parametrize("canon,plazo,esperado", [
    ("1 millón", "1 año", "puedes hacerlo sin abogado"),
    ("5.800.000", "No tiene fecha de fin", "puedes hacerlo sin abogado"),
    ("7 millones", "1 año", "un consultorio jurídico puede llevar tu caso"),
    ("8 millones", "Más de 1 año", "amparo de pobreza"),
    ("1 millón", "Más de 1 año", "a saber si necesitas abogado"),
    ("1 millón", "No sé", "a saber si necesitas abogado"),
])
def test_abogado_en_arriendo_segun_el_contrato(canon, plazo, esperado):
    assert esperado in monto.abogado_por_contrato(canon, plazo)


def test_en_arriendo_no_se_usa_lo_que_debe_la_persona():
    fila = {"abogado": "general", "abogado_por_monto": "arriendo"}
    assert monto.abogado(fila, {"monto": "200 millones"}) == "general"


def test_autolesion_no_muestra_ruta_ni_se_guarda(simular):
    from core import pasaporte, registro
    simular(autolesion=True)
    r = flujo.iniciar("ya no quiero vivir, debo mucha plata")
    assert (r.tipo, r.motivo, r.fila, r.riesgo) == ("remision", "autolesion", None, True)
    texto = mensajes.resultado(r)
    assert "106" in texto and "123" in texto and "Defensoría" not in texto
    assert registro.a_fila(r, "web") is None and not pasaporte.se_puede_guardar(r)


def test_autolesion_por_codigo_si_falla_el_llm(simular, monkeypatch):
    def falla(*_):
        raise llm.ErrorLLM("x")

    monkeypatch.setattr(llm, "pedir_json", falla)
    assert flujo.iniciar("me quiero morir").motivo == "autolesion"


def test_violencia_con_autolesion_conserva_la_ruta_de_proteccion(tabla_reglas):
    c = Clasificacion("no_se", "ninguna", "alta", True, {"violencia_familiar": "si"}, autolesion=True)
    assert flujo._avanzar(c, []).fila["id"] == "violencia"
