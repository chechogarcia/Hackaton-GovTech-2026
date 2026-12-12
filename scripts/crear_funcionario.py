"""Crea o actualiza un funcionario del panel.

Uso: python scripts/crear_funcionario.py usuario "Nombre" "Entidad" region
     python scripts/crear_funcionario.py --demo

region es un código de departamento (11 es Bogotá) o "nacional". La contraseña se pide en
pantalla. Con --demo se crean los dos usuarios de demostración con las contraseñas de los
secretos DEMO_CLAVE_BOGOTA y DEMO_CLAVE_NACIONAL.
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import auth_funcionarios, config, db  # noqa: E402

DEMO = [
    ("demo_bogota", "Funcionario de demostración (Bogotá)", "11", "DEMO_CLAVE_BOGOTA"),
    ("demo_nacional", "Funcionario de demostración (nacional)", "nacional", "DEMO_CLAVE_NACIONAL"),
]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if args == ["--demo"]:
        faltan = [secreto for *_, secreto in DEMO if not config.obtener(secreto)]
        if faltan:
            sys.exit(f"Agrega a .streamlit/secrets.toml: {', '.join(faltan)}")
        nuevos = [(u, n, "Entidad de demostración", r, config.obtener(s)) for u, n, r, s in DEMO]
    elif len(args) == 4:
        clave = getpass.getpass("Contraseña: ")
        if clave != getpass.getpass("Repítela: "):
            sys.exit("Las contraseñas no coinciden.")
        nuevos = [(*args, clave)]
    else:
        sys.exit(__doc__)

    db.crear_tablas()
    for usuario, nombre, entidad, region, clave in nuevos:
        try:
            auth_funcionarios.crear(usuario, nombre, entidad, region, clave)
        except ValueError as e:
            sys.exit(f"{usuario}: {e}")
        print(f"Listo: {usuario} (región {region})")


if __name__ == "__main__":
    main()
