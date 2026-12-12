"""Acceso de funcionarios: bcrypt, bloqueo por intentos y registro de accesos."""
import bcrypt

from core import db, divipola

NACIONAL = "nacional"
MAX_INTENTOS = 5
MINUTOS_BLOQUEO = 15
LARGO_MINIMO = 10
# Para tardar lo mismo cuando el usuario no existe.
_HASH_FALSO = bcrypt.hashpw(b"no-es-una-clave", bcrypt.gensalt())


def _coincide(clave: str, hash_: bytes) -> bool:
    datos = clave.encode()
    if len(datos) > 72:  # límite de bcrypt
        return False
    return bcrypt.checkpw(datos, hash_)


def crear(usuario: str, nombre: str, entidad: str, region: str, clave: str) -> None:
    """Crea el funcionario o actualiza sus datos y contraseña."""
    if region != NACIONAL and region not in divipola.departamentos():
        raise ValueError(f"Región no válida: {region}. Usa un código de departamento o 'nacional'")
    if len(clave) < LARGO_MINIMO or len(clave.encode()) > 72:
        raise ValueError(f"La contraseña debe tener entre {LARGO_MINIMO} y 72 caracteres")
    hash_ = bcrypt.hashpw(clave.encode(), bcrypt.gensalt()).decode()
    with db.conexion() as c:
        c.execute(
            """insert into funcionarios (usuario, nombre, entidad, region, password_hash)
               values (%s, %s, %s, %s, %s)
               on conflict (usuario) do update set nombre = excluded.nombre,
                   entidad = excluded.entidad, region = excluded.region,
                   password_hash = excluded.password_hash, activo = true,
                   intentos = 0, bloqueado_hasta = null""",
            (usuario.strip().lower(), nombre, entidad, region, hash_),
        )


def entrar(usuario: str, clave: str) -> dict | None:
    """Datos del funcionario, o None sin decir por qué (no revela si el usuario existe)."""
    usuario = usuario.strip().lower()
    with db.conexion() as c:
        f = c.execute(
            """select usuario, nombre, entidad, region, password_hash, intentos,
                      activo and coalesce(bloqueado_hasta <= now(), true) as habilitado
               from funcionarios where usuario = %s for update""",
            (usuario,),
        ).fetchone()
        if not f or not f["habilitado"]:
            _coincide(clave, _HASH_FALSO)
            return None
        if not _coincide(clave, f["password_hash"].encode()):
            intentos = f["intentos"] + 1
            bloquear = intentos >= MAX_INTENTOS
            c.execute(
                """update funcionarios set intentos = %s, bloqueado_hasta =
                       case when %s then now() + make_interval(mins => %s) end
                   where usuario = %s""",
                (0 if bloquear else intentos, bloquear, MINUTOS_BLOQUEO, usuario),
            )
            return None
        c.execute(
            "update funcionarios set intentos = 0, bloqueado_hasta = null where usuario = %s",
            (usuario,),
        )
    registrar_acceso(usuario, f["region"])
    return {k: f[k] for k in ("usuario", "nombre", "entidad", "region")}


def vigente(usuario: str) -> dict | None:
    """Vuelve a leer al funcionario: si lo desactivan, pierde el acceso de inmediato."""
    with db.conexion() as c:
        return c.execute(
            "select usuario, nombre, entidad, region from funcionarios where usuario = %s and activo",
            (usuario,),
        ).fetchone()


def registrar_acceso(usuario: str, region: str) -> None:
    with db.conexion() as c:
        c.execute("insert into accesos_panel (usuario, region) values (%s, %s)", (usuario, region))
