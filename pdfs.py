"""Validación de los PDF que sube el dueño (dossier y muestra gratis)."""
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGINAS_MUESTRA = 200


class PdfInvalido(Exception):
    pass


def leer_pdf(archivo, paginas=None, max_bytes=MAX_BYTES):
    """Recibe un FileStorage y devuelve (bytes, cantidad_de_paginas).

    Con `paginas`, se queda solo con las primeras N: así el PDF completo de una clase
    nunca queda guardado ni se puede descargar entero desde la muestra gratis.
    """
    datos = archivo.read(max_bytes + 1)
    if not datos:
        raise PdfInvalido("Elegí un PDF para subir.")
    if len(datos) > max_bytes:
        raise PdfInvalido(f"El PDF pesa más de {max_bytes // (1024 * 1024)} MB. Probá con uno más liviano.")
    if not datos.startswith(b"%PDF"):
        raise PdfInvalido("El archivo no es un PDF.")
    try:
        lector = PdfReader(BytesIO(datos))
        if lector.is_encrypted:
            raise PdfInvalido("El PDF tiene contraseña. Subilo sin protección.")
        total = len(lector.pages)
    except PdfInvalido:
        raise
    except (PdfReadError, ValueError, KeyError, OSError):
        raise PdfInvalido("No se pudo leer el PDF. Probá exportarlo de nuevo.")
    if total == 0:
        raise PdfInvalido("El PDF no tiene páginas.")
    if not paginas or paginas >= total:
        return datos, total

    escritor = PdfWriter()
    for pagina in lector.pages[:paginas]:
        escritor.add_page(pagina)
    salida = BytesIO()
    escritor.write(salida)
    return salida.getvalue(), paginas
