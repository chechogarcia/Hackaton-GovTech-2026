"""Mi pasaporte: códigos de acceso, historial de orientaciones y radicados.

Todas las funciones reciben el id del pasaporte de la sesión, nunca uno escrito en la página.
"""
import re
import secrets
from datetime import timedelta

import bcrypt
from psycopg.types.json import Jsonb

from core import config, croma, db
from core.flujo import AUTOLESION, Resultado

MINUTOS_CODIGO = 10
MAX_INTENTOS = 5
MINUTOS_BLOQUEO = 15
SEGUNDOS_ENTRE_CODIGOS = 60
MAX_RADICADOS = 10
HORAS_CACHE = 6


class NoPermitido(Exception):
    """El mensaje se puede mostrar a la persona."""


def es_demo() -> bool:
    return config.obtener("DEMO_MODE").lower() == "true"


def normalizar_telefono(texto: str) -> str | None:
    """Formato E.164. Un celular de 10 dígitos que empieza por 3 se toma como colombiano."""
    limpio = re.sub(r"[\s().-]", "", texto)
    if re.fullmatch(r"3\d{9}", limpio):
        return f"+57{limpio}"
    if re.fullmatch(r"573\d{9}", limpio):
        return f"+{limpio}"
    return limpio if re.fullmatch(r"\+[1-9]\d{7,14}", limpio) else None


# --- Códigos de acceso -------------------------------------------------------------------


def solicitar_codigo(telefono: str) -> str:
    """Crea un código de un solo uso. Quien llama lo entrega (WhatsApp o pantalla en demo)."""
    demo = es_demo()
    with db.conexion() as c:
        c.execute(
            """delete from codigos_acceso where expira < now() - interval '1 day'
               and coalesce(bloqueado_hasta, now()) <= now()"""
        )
        previo = c.execute(
            """select coalesce(bloqueado_hasta > now(), false) as bloqueado,
                      solicitado > now() - make_interval(secs => %s) as reciente
               from codigos_acceso where telefono = %s and demo = %s for update""",
            (SEGUNDOS_ENTRE_CODIGOS, telefono, demo),
        ).fetchone()
        if previo and previo["bloqueado"]:
            raise NoPermitido(f"Hubo muchos intentos. Espera {MINUTOS_BLOQUEO} minutos.")
        if previo and previo["reciente"]:
            raise NoPermitido("Espera un minuto antes de pedir otro código.")
        codigo = f"{secrets.randbelow(10**6):06d}"
        # No reinicia los intentos: pedir otro código no sirve para seguir adivinando.
        c.execute(
            """insert into codigos_acceso (telefono, demo, codigo_hash, expira)
               values (%s, %s, %s, now() + make_interval(mins => %s))
               on conflict (telefono, demo) do update set codigo_hash = excluded.codigo_hash,
                   expira = excluded.expira, solicitado = now(), usado = false""",
            (telefono, demo, bcrypt.hashpw(codigo.encode(), bcrypt.gensalt()).decode(), MINUTOS_CODIGO),
        )
    return codigo


def verificar_codigo(telefono: str, codigo: str) -> bool:
    codigo = re.sub(r"\s", "", codigo)
    with db.conexion() as c:
        f = c.execute(
            """select codigo_hash, intentos from codigos_acceso
               where telefono = %s and demo = %s and not usado and expira > now()
                 and coalesce(bloqueado_hasta <= now(), true) for update""",
            (telefono, es_demo()),
        ).fetchone()
        if not f:
            return False
        correcto = bool(re.fullmatch(r"[0-9]{6}", codigo)) and bcrypt.checkpw(
            codigo.encode(), f["codigo_hash"].encode()
        )
        intentos = 0 if correcto else f["intentos"] + 1
        bloquear = intentos >= MAX_INTENTOS
        c.execute(
            """update codigos_acceso set usado = %s, intentos = %s, bloqueado_hasta =
                   case when %s then now() + make_interval(mins => %s) end
               where telefono = %s and demo = %s""",
            (correcto or bloquear, 0 if bloquear else intentos, bloquear, MINUTOS_BLOQUEO,
             telefono, es_demo()),
        )
    return correcto


# --- Pasaporte ---------------------------------------------------------------------------


def buscar(telefono: str) -> str | None:
    with db.conexion() as c:
        f = c.execute(
            "select id from pasaportes where telefono = %s and demo = %s", (telefono, es_demo())
        ).fetchone()
    return str(f["id"]) if f else None


def crear(telefono: str) -> str:
    """Solo después de verificar el teléfono y de aceptar el consentimiento del pasaporte."""
    with db.conexion() as c:
        c.execute(
            "insert into pasaportes (telefono, demo) values (%s, %s) on conflict do nothing",
            (telefono, es_demo()),
        )
    return buscar(telefono)


def existe(pasaporte_id: str) -> bool:
    with db.conexion() as c:
        return c.execute(
            "select 1 from pasaportes where id = %s and demo = %s", (pasaporte_id, es_demo())
        ).fetchone() is not None


def borrar(pasaporte_id: str) -> None:
    """Elimina el pasaporte, el historial, los radicados y los códigos de acceso."""
    with db.conexion() as c:
        f = c.execute(
            "delete from pasaportes where id = %s returning telefono, demo", (pasaporte_id,)
        ).fetchone()
        if f:
            c.execute(
                "delete from codigos_acceso where telefono = %s and demo = %s",
                (f["telefono"], f["demo"]),
            )


# --- Historial ---------------------------------------------------------------------------


def se_puede_guardar(r: Resultado | None) -> bool:
    # Que alguien hable de hacerse daño nunca queda en un historial.
    return bool(r and r.clasificacion and r.tipo != "pregunta" and r.motivo != AUTOLESION)


def agregar_orientacion(pasaporte_id: str, r: Resultado) -> None:
    """Guarda categoría y autoridad, nunca el relato."""
    if not se_puede_guardar(r):
        return
    categoria = "no_se" if r.motivo == "sin_categoria" else r.clasificacion.categoria
    with db.conexion() as c:
        c.execute(
            """insert into orientaciones (pasaporte_id, categoria, ruta_id, autoridad)
               values (%s, %s, %s, %s)""",
            (pasaporte_id, categoria, r.fila["id"] if r.fila else None,
             (r.fila.get("autoridad_competente") or r.fila["autoridad"]) if r.fila else None),
        )


def historial(pasaporte_id: str) -> list[dict]:
    with db.conexion() as c:
        return c.execute(
            """select fecha, categoria, ruta_id, autoridad from orientaciones
               where pasaporte_id = %s order by fecha desc""",
            (pasaporte_id,),
        ).fetchall()


# --- Radicados ---------------------------------------------------------------------------


def agregar_radicado(pasaporte_id: str, radicado: str, alias: str = "") -> None:
    radicado = re.sub(r"[\s.-]", "", radicado)
    if not re.fullmatch(r"[0-9]{23}", radicado):
        raise NoPermitido("El radicado debe tener 23 números. Está en los documentos del proceso.")
    with db.conexion() as c:
        c.execute("select 1 from pasaportes where id = %s for update", (pasaporte_id,))
        n = c.execute(
            "select count(*) as n from radicados where pasaporte_id = %s", (pasaporte_id,)
        ).fetchone()["n"]
        if n >= MAX_RADICADOS:
            raise NoPermitido(f"Puedes guardar hasta {MAX_RADICADOS} procesos.")
        c.execute(
            """insert into radicados (pasaporte_id, radicado, alias) values (%s, %s, %s)
               on conflict do nothing""",
            (pasaporte_id, radicado, alias.strip()[:60]),
        )


def radicados(pasaporte_id: str) -> list[dict]:
    with db.conexion() as c:
        return c.execute(
            """select id, radicado, alias, ultima_consulta, cache_json,
                      coalesce(ultima_consulta < now() - %s, true) as se_puede_actualizar
               from radicados where pasaporte_id = %s order by alias, radicado""",
            (timedelta(hours=HORAS_CACHE), pasaporte_id),
        ).fetchall()


def consultar_radicado(pasaporte_id: str, fila: dict) -> None:
    """Consulta Croma y guarda la respuesta. No repite la consulta dentro de HORAS_CACHE."""
    if not fila["se_puede_actualizar"]:
        return
    datos = croma.consultar_radicado(fila["radicado"], actualizar=fila["cache_json"] is not None)
    with db.conexion() as c:
        c.execute(
            """update radicados set cache_json = %s, ultima_consulta = now()
               where id = %s and pasaporte_id = %s""",
            (Jsonb(datos), fila["id"], pasaporte_id),
        )


def quitar_radicado(pasaporte_id: str, radicado_id: str) -> None:
    with db.conexion() as c:
        c.execute(
            "delete from radicados where id = %s and pasaporte_id = %s", (radicado_id, pasaporte_id)
        )
