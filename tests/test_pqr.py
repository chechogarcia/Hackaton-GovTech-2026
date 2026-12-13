from core import peticion, pqr


def test_catalogo():
    for alias, grupo in pqr.ALIAS:
        assert pqr.detectar(alias) == grupo, alias
    assert len(pqr.PREGUNTAS) == sum(len(g["opciones"]) for g in pqr.GRUPOS.values())
    for grupo, datos in pqr.GRUPOS.items():
        if grupo != pqr.OTRA:
            assert datos["fuentes"] and datos["alias"]
        for fuente in datos["fuentes"]:
            assert pqr.CATALOGO["fuentes"][fuente].startswith("https://")
        opciones = pqr.opciones(grupo)
        assert len({s["dato"] for s in opciones}) == len(opciones)
        for s in opciones:
            assert s["tipo"] in peticion.tipos()
            assert s["pedido"].startswith("Que ") and "¿" in s["pregunta"]
            assert "acta" not in s["dato"].lower().split()


def test_prioridad_y_ambiguedad():
    assert pqr.detectar("EPS SURA S.A.") == "EPS"
    assert pqr.detectar("Nueva E.P.S.") == "EPS"
    assert pqr.detectar("Seguros Sura") == "Aseguradora"
    assert pqr.detectar("ARL Sura") == "ARL"
    assert pqr.detectar("Superintendencia de Servicios Públicos Domiciliarios") == "Superservicios"
    assert pqr.detectar("Alcaldía de Medellín - Secretaría de Movilidad") == "Tránsito o movilidad"
    for nombre in ("Sura", "Compensar", "Entidad clásica", "Banco EPS", "Desconocida"):
        assert pqr.detectar(nombre) == pqr.OTRA
