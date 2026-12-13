"""Días hábiles y festivos de Colombia (Ley 51 de 1983)."""
from datetime import date

from core import plazos


def test_festivos_2026_coinciden_con_el_calendario_oficial():
    esperados = {
        date(2026, 1, 1), date(2026, 1, 12), date(2026, 3, 23), date(2026, 4, 2), date(2026, 4, 3),
        date(2026, 5, 1), date(2026, 5, 18), date(2026, 6, 8), date(2026, 6, 15), date(2026, 6, 29),
        date(2026, 7, 20), date(2026, 8, 7), date(2026, 8, 17), date(2026, 10, 12), date(2026, 11, 2),
        date(2026, 11, 16), date(2026, 12, 8), date(2026, 12, 25),
    }
    assert plazos.festivos(2026) == esperados


def test_pascua():
    assert plazos.pascua(2026) == date(2026, 4, 5)
    assert plazos.pascua(2027) == date(2027, 3, 28)


def test_quince_dias_habiles_desde_el_13_de_diciembre_de_2026():
    # Sin sábados, domingos, 25 de diciembre ni 1 de enero.
    assert plazos.sumar_habiles(date(2026, 12, 13), 15) == date(2027, 1, 5)
    assert plazos.sumar_habiles(date(2026, 12, 13), 10) == date(2026, 12, 28)
    assert plazos.sumar_habiles(date(2026, 12, 13), 30) == date(2027, 1, 27)


def test_se_cuenta_desde_el_dia_siguiente():
    assert plazos.sumar_habiles(date(2026, 12, 14), 1) == date(2026, 12, 15)
    assert plazos.sumar_habiles(date(2026, 12, 11), 1) == date(2026, 12, 14)  # viernes → lunes


def test_habiles_entre():
    assert plazos.habiles_entre(date(2026, 12, 13), date(2027, 1, 5)) == 15
    assert plazos.habiles_entre(date(2027, 1, 5), date(2026, 12, 13)) == -15


def test_fecha_larga():
    assert plazos.fecha_larga(date(2027, 1, 5)) == "martes 5 de enero de 2027"
