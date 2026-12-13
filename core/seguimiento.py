"""Seguimiento de derechos de petición en Mi pasaporte y avisos por WhatsApp.

Se guarda solo entidad, tipo, radicado y fechas. Nunca el escrito, el nombre ni el documento.
Todas las funciones reciben el id del pasaporte de la sesión, nunca uno escrito en la página.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

import psycopg

from core import db, kapso, peticion, plazos

log = logging.getLogger(__name__)
COLOMBIA = timezone(timedelta(hours=-5))
MAX_PETICIONES = 20


class NoPermitido(Exception):
    """El mensaje se puede mostrar a la persona."""


def hoy() -> date:
    return datetime.now(COLOMBIA).date()


def registrar(pasaporte_id: str, entidad: str, radicacion: date, dias_por_tipo: list[tuple[str, int]],
              radicado: str = "") -> list[date]:
    """Guarda una fila por plazo. Devuelve las fechas límite."""
    if radicacion > hoy():
        raise NoPermitido("La fecha de entrega no puede ser en el futuro.")
    entidad, radicado = entidad.strip()[:120], radicado.strip()[:60]
    if not entidad or not dias_por_tipo:
        raise NoPermitido("Falta la entidad o lo que pediste.")
    limites = []
    with db.conexion() as c:
        c.execute("select 1 from pasaportes where id = %s for update", (pasaporte_id,))
        n = c.execute(
            "select count(*) as n from peticiones where pasaporte_id = %s", (pasaporte_id,)
        ).fetchone()["n"]
        if n + len(dias_por_tipo) > MAX_PETICIONES:
            raise NoPermitido(f"Puedes seguir hasta {MAX_PETICIONES} plazos a la vez.")
        for tipo, dias in dias_por_tipo:
            limite = plazos.sumar_habiles(radicacion, dias)
            limites.append(limite)
            c.execute(
                """insert into peticiones (pasaporte_id, entidad, tipo, radicado, fecha_radicacion, fecha_limite)
                   values (%s, %s, %s, %s, %s, %s)""",
                (pasaporte_id, entidad, tipo, radicado, radicacion, limite),
            )
    return limites


def listar(pasaporte_id: str) -> list[dict]:
    """Si la tabla aún no existe, no hay peticiones: el resto del pasaporte debe seguir funcionando."""
    try:
        with db.conexion() as c:
            return c.execute(
                """select id, entidad, tipo, radicado, fecha_radicacion, fecha_limite, estado,
                          aviso_hoy, aviso_vencida
                   from peticiones where pasaporte_id = %s order by estado, fecha_limite""",
                (pasaporte_id,),
            ).fetchall()
    except psycopg.errors.UndefinedTable:
        log.error("Falta crear la tabla peticiones (core/esquema.sql)")
        return []


def marcar_respondida(pasaporte_id: str, peticion_id: str, respondida: bool = True) -> None:
    with db.conexion() as c:
        c.execute(
            "update peticiones set estado = %s where id = %s and pasaporte_id = %s",
            ("respondida" if respondida else "esperando", peticion_id, pasaporte_id),
        )


def registrar_prorroga(pasaporte_id: str, fila: dict, nueva: date) -> None:
    """La entidad avisó que necesita más tiempo. Máximo el doble del plazo inicial."""
    dias = peticion.tipos()[fila["tipo"]]["dias"]
    if not peticion.prorroga_valida(fila["fecha_radicacion"], dias, nueva):
        tope = plazos.sumar_habiles(fila["fecha_radicacion"], dias * 2)
        raise NoPermitido(
            f"Esa fecha no cuadra. La entidad puede pedir como máximo hasta el {plazos.fecha_larga(tope)}."
        )
    with db.conexion() as c:
        c.execute(
            """update peticiones set fecha_limite = %s, aviso_hoy = false, aviso_vencida = false
               where id = %s and pasaporte_id = %s""",
            (nueva, fila["id"], pasaporte_id),
        )


def quitar(pasaporte_id: str, peticion_id: str) -> None:
    with db.conexion() as c:
        c.execute("delete from peticiones where id = %s and pasaporte_id = %s", (peticion_id, pasaporte_id))


def enviar_avisos(dia: date | None = None) -> dict:
    """Envía por WhatsApp los avisos que tocan hoy. Lo llama una vez al día el servicio de avisos.

    DESACTIVADO por ahora: WhatsApp no deja enviar texto libre si la persona no escribió en las
    últimas 24 horas, y estos avisos salen 10 a 30 días después. Antes de activarlo hace falta una
    plantilla aprobada por Meta. La página no promete avisos.

    Solo pasaportes reales (no de demostración). Marca cada aviso antes de enviarlo para no
    repetirlo si el servicio se llama dos veces. Devuelve conteos, sin teléfonos.
    """
    dia = dia or hoy()
    conteo = {"enviados": 0, "fallidos": 0}
    if not kapso.disponible():
        return {**conteo, "motivo": "WhatsApp no está disponible"}
    with db.conexion() as c:
        filas = c.execute(
            """select p.id, p.entidad, p.fecha_limite, p.estado, p.aviso_hoy, p.aviso_vencida, s.telefono
               from peticiones p join pasaportes s on s.id = p.pasaporte_id
               where p.estado = 'esperando' and not s.demo and p.fecha_limite <= %s
                 and (not p.aviso_hoy or not p.aviso_vencida)""",
            (dia,),
        ).fetchall()
    for fila in filas:
        aviso = peticion.aviso_del_dia(fila, dia)
        if not aviso:
            continue
        clave, texto = aviso
        columna = "aviso_hoy" if clave == "vence_hoy" else "aviso_vencida"
        with db.conexion() as c:
            marcado = c.execute(
                f"update peticiones set {columna} = true where id = %s and not {columna} returning id",
                (fila["id"],),
            ).fetchone()
        if not marcado:
            continue
        try:
            kapso.enviar(fila["telefono"], texto)
            conteo["enviados"] += 1
        except kapso.ErrorEnvio as e:
            log.warning("No se pudo enviar un aviso de petición: %s", e)
            conteo["fallidos"] += 1
    return conteo
