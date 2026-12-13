"""Qué papeles le faltan a la persona y cómo conseguir cada uno. Todo con código, sin LLM.

La lista sale de la guía o de la tabla de rutas; cómo se consigue cada papel, de data/papeles.json.
Lo que la persona marca vive solo en su sesión: no se guarda.
"""
from core import flujo, rutas
from core.peticion import Pedido, Peticion


def datos() -> dict:
    return rutas.cargar("papeles")


def _por_nombre() -> dict[str, dict]:
    return {n: p for p in datos()["papeles"].values() for n in p["nombres"]}


def lista(r: "flujo.Resultado") -> list[str]:
    """Papeles para marcar. Vacía si hay peligro: ahí no se espera a reunir documentos."""
    if r.tipo != "ruta" or r.riesgo or r.fila.get("seguridad"):
        return []
    g = flujo.guia(r)
    if g and g["papeles_opcionales"]:
        return []
    nombres = [d["documento"] for d in g["documentos"]] if g else r.fila["llevar"]
    no_son_papeles = datos()["datos"]
    return [n for n in nombres if n not in no_son_papeles]


def faltantes(nombres: list[str], tiene: set[str]) -> list[dict]:
    """Los que no tiene, con la forma de conseguirlos. Un papel sin clasificar se pregunta, no se adivina."""
    d, por_nombre = datos(), _por_nombre()
    salida = []
    for n in nombres:
        if n in tiene:
            continue
        p = por_nombre.get(n) or d["papeles"]["por_preguntar"]
        salida.append({**p, "nombre": n[:1].upper() + n[1:], "etiqueta": d["tipos"][p["tipo"]]})
    return salida


def empezar_peticion(papel: dict, anterior: Peticion | None) -> Peticion:
    """Petición con el papel ya pedido. Si la persona ya había escrito sus datos, no se los pide otra vez."""
    nueva = Peticion(pedidos=[Pedido(papel["pedido"], "informacion")])
    for campo in ("nombre", "cedula", "tipo_documento", "direccion", "correo", "celular", "ciudad"):
        if anterior:
            setattr(nueva, campo, getattr(anterior, campo))
    return nueva
