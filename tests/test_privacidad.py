"""El filtro quita identificadores y conserva lo que se necesita para orientar."""
import pytest

from core import flujo, interprete, llm
from core.privacidad import limpiar


@pytest.mark.parametrize("texto, secreto", [
    ("mi cédula es 1.023.456.789", "1.023.456.789"),
    ("CC 52345678", "52345678"),
    ("llámame al 310 555 1234", "310 555 1234"),
    ("escríbeme a ana@correo.com", "ana@correo.com"),
    ("vivo en la calle 59A sur # 81-20", "81-20"),
    ("la moto de placa ABC12D", "ABC12D"),
    ("el proceso 11001400300120230012300", "11001400300120230012300"),
    ("me llamo Ana Pérez", "Ana"),
])
def test_quita_identificadores(texto, secreto):
    assert secreto not in limpiar(texto)


@pytest.mark.parametrize("texto", [
    "Me deben 3000000 desde 2023", "Le presté $1.500.000.000", "Debo 10.000.000 de pesos",
    "Le presté 1500000000 pesos", "Vivo en Suba, Bogotá, y me debe 3 meses", "Pago 1.200.000 al mes",
    "La señora de arriba hace ruido a las 3 de la mañana",
])
def test_conserva_montos_fechas_y_lugares(texto):
    assert limpiar(texto) == texto


def test_la_ia_recibe_el_relato_limpio(monkeypatch):
    recibidos = []

    def interpretar(relato):
        recibidos.append(relato)
        raise llm.ErrorLLM("sin red")

    monkeypatch.setattr(interprete, "interpretar", interpretar)
    flujo.iniciar("Mi cédula es 1.023.456.789 y no me pagan la cuota")
    assert recibidos and "1.023" not in recibidos[0]
