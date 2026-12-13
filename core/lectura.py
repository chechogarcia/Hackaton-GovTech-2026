"""Lectura en memoria. Nunca devuelve texto libre, nombres, números de caso ni imágenes."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zlib
import tempfile

from PIL import Image, ImageOps

from core import rutas
from core.texto import normalizar

MAX_BYTES = 8 * 1024 * 1024
MAX_PAGINAS = 6
_MESES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
_MARCAS = re.compile(
    rf"\b(?:[0-3]?\d de (?:{_MESES}) de(?:l)? (?:19|20)\d\d|"
    r"[0-3]?\d[/-][01]?\d[/-](?:19|20)\d\d|(?:19|20)\d\d-[01]\d-[0-3]\d|"
    r"(?:[01]?\d|2[0-3]):[0-5]\d(?: ?[ap]\.? ?m\.?)?|"
    r"(?:\d{1,3}|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|quince|veinte|treinta)"
    r"\)? (?:dias?(?: habiles| calendario)?|horas?|meses|mes))\b"
)


@dataclass(frozen=True)
class Hoja:
    resumen: str
    explicaciones: tuple[tuple[str, str], ...]
    marcas: tuple[str, ...]


def explicar(texto: str) -> Hoja:
    limpio = normalizar(texto[:60000])
    catalogo = rutas.cargar("defensa")["lectura"]

    def menciona(palabras):
        return any(re.search(r"\b" + re.escape(normalizar(p)) + r"\b", limpio) for p in palabras)

    asuntos = [tema for palabras, tema in catalogo["asuntos"] if menciona(palabras)]
    acciones = [nota for palabras, nota in catalogo["acciones"] if menciona(palabras)]
    resumen = "Esta hoja menciona " + " y ".join(asuntos) + ". " if asuntos else ""
    resumen += " ".join(acciones)
    ideas = tuple(
        (titulo, nota) for palabras, titulo, nota in catalogo["claves"] if menciona(palabras)
    )
    marcas = dict.fromkeys(m.group().replace(")", "").replace("dias", "días").replace("habiles", "hábiles")
                           for m in _MARCAS.finditer(limpio))
    return Hoja(resumen.strip(), ideas, tuple(marcas)[:12])


def lee_archivos() -> bool:
    """Las fotos y los PDF necesitan programas del servidor. Sin ellos, solo se ofrece pegar el texto."""
    if sys.platform == "darwin" and shutil.which("swift"):
        return True
    return all(shutil.which(p) for p in ("tesseract", "pdftotext", "pdftoppm"))


def _ejecutar(orden: list[str], datos: bytes, segundos: int = 12) -> bytes:
    return subprocess.run(orden, input=datos, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          timeout=segundos, check=True).stdout


def _imagen(datos: bytes) -> bytes:
    with Image.open(BytesIO(datos), formats=["JPEG", "PNG"]) as foto:
        if foto.width * foto.height > 25000000:
            raise ValueError
        foto.thumbnail((2200, 2200))
        imagen = ImageOps.exif_transpose(foto).convert("RGB")
        salida = BytesIO()
        imagen.save(salida, "PNG")
        return salida.getvalue()


def _ocr(datos: bytes) -> str:
    return _ejecutar(["tesseract", "stdin", "stdout", "-l", "spa"], datos).decode("utf-8")


def _paginas(datos: bytes) -> list[str]:
    pdf = datos.startswith(b"%PDF-")
    if not pdf:
        datos = _imagen(datos)
    if sys.platform == "darwin" and not (shutil.which("tesseract") and shutil.which("pdftotext")):
        script = Path(__file__).with_name("leer_macos.swift")
        cache = Path(tempfile.gettempdir()) / "cercania-swift-modules"
        salida = _ejecutar(["swift", "-module-cache-path", str(cache), str(script)], datos, 60)
        return salida.decode("utf-8").removesuffix("\f").split("\f")[:MAX_PAGINAS]
    if not pdf:
        return [_ocr(datos)]
    salida = _ejecutar(["pdftotext", "-l", str(MAX_PAGINAS), "-", "-"], datos)
    paginas = salida.decode("utf-8").removesuffix("\f").split("\f")[:MAX_PAGINAS]
    for i, pagina in enumerate(paginas, 1):
        if len(pagina.strip()) < 40:
            try:
                imagen = _ejecutar(["pdftoppm", "-f", str(i), "-singlefile", "-scale-to", "2000",
                                    "-png", "-"], datos)
                paginas[i - 1] = _ocr(imagen) or pagina
            except (OSError, subprocess.SubprocessError, ValueError):
                pass  # Conserva las demás páginas si el escaneo no se pudo leer.
    return paginas


def leer(datos: bytes) -> list[Hoja]:
    if not datos or len(datos) > MAX_BYTES:
        return [explicar("")]
    try:
        return [explicar(p) for p in _paginas(datos)]
    except (OSError, ValueError, SyntaxError, zlib.error, subprocess.SubprocessError, Image.DecompressionBombError):
        return [explicar("")]
