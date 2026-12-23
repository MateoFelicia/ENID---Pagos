"""PDF completo de una clase que se lee solo dentro del aula.

El PDF nunca sale del servidor: cada página se dibuja acá como imagen, con el escudo de
ENID grande y semitransparente en el centro, y el navegador la pinta en un <canvas>.
No hay enlace de descarga ni URL del archivo original.

Lo que esto NO puede impedir: que alguien saque capturas de pantalla o fotos al monitor.
Por eso va la marca de agua: cualquier copia queda marcada como material de ENID.
"""
import threading
from collections import OrderedDict
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image
from sqlalchemy import func

from db import db
from models import Archivo, Recurso

LOGO = Path(__file__).resolve().parent / "static" / "img" / "logo-enid.png"
ANCHO_PAGINA = 1400        # px de la imagen de cada página: nítida en pantallas grandes
OPACIDAD_LOGO = 0.16       # 0 = invisible, 1 = opaco
TAMANO_LOGO = 0.62         # fracción del ancho (o alto) de la página que ocupa el escudo
MAX_BYTES = 30 * 1024 * 1024

# PDFium no se puede usar desde varios hilos a la vez (gunicorn corre con hilos).
_candado = threading.Lock()


class _Cache:
    """LRU chiquito en memoria. Las claves llevan la 'versión' del PDF, así que al
    reemplazarlo las páginas viejas dejan de usarse solas."""

    def __init__(self, maximo):
        self.maximo = maximo
        self.datos = OrderedDict()

    def get(self, clave):
        if clave in self.datos:
            self.datos.move_to_end(clave)
            return self.datos[clave]
        return None

    def put(self, clave, valor):
        self.datos[clave] = valor
        self.datos.move_to_end(clave)
        while len(self.datos) > self.maximo:
            self.datos.popitem(last=False)

    def clear(self):
        self.datos.clear()


_tamanos = _Cache(64)      # (id, versión) -> [(ancho, alto), ...] por página
_paginas = _Cache(160)     # (id, versión, n) -> JPEG ya marcado
_logo = None


def limpiar_cache():
    _tamanos.clear()
    _paginas.clear()


# De dónde sale el PDF: el de una clase (Recurso) o uno suelto (Archivo, p. ej. el libro de regalo)
_COLUMNAS = {
    "recurso": (Recurso.id, Recurso.archivo_datos, Recurso.archivo_nombre),
    "archivo": (Archivo.id, Archivo.datos, Archivo.nombre),
}


def version(recurso_id, origen="recurso"):
    """Identifica el PDF guardado sin traer el archivo entero de la base."""
    col_id, col_datos, col_nombre = _COLUMNAS[origen]
    fila = db.session.query(func.length(col_datos), col_nombre).filter(col_id == recurso_id).one_or_none()
    if fila is None or not fila[0]:
        return None
    return f"{origen}-{fila[0]}-{fila[1] or ''}"


def _datos(recurso_id, origen="recurso"):
    col_id, col_datos, _ = _COLUMNAS[origen]
    return db.session.query(col_datos).filter(col_id == recurso_id).scalar()


def tamanos_paginas(recurso_id, origen="recurso"):
    """Ancho y alto (en puntos) de cada página, para reservar el lugar antes de cargarlas."""
    clave = (origen, recurso_id, version(recurso_id, origen))
    if clave[2] is None:
        return []
    guardado = _tamanos.get(clave)
    if guardado is not None:
        return guardado
    datos = _datos(recurso_id, origen)
    with _candado:
        documento = pdfium.PdfDocument(datos)
        try:
            tamanos = [tuple(round(x, 1) for x in documento.get_page_size(i)) for i in range(len(documento))]
        finally:
            documento.close()
    _tamanos.put(clave, tamanos)
    return tamanos


def _logo_transparente():
    global _logo
    if _logo is None:
        logo = Image.open(LOGO).convert("RGBA")
        alfa = logo.getchannel("A").point(lambda a: int(a * OPACIDAD_LOGO))
        logo.putalpha(alfa)
        _logo = logo
    return _logo


def marcar(imagen):
    """Pone el escudo de ENID grande, centrado y semitransparente sobre la página."""
    logo = _logo_transparente()
    lado = min(imagen.width * TAMANO_LOGO / logo.width, imagen.height * TAMANO_LOGO / logo.height)
    tamano = (max(1, int(logo.width * lado)), max(1, int(logo.height * lado)))
    logo = logo.resize(tamano, Image.LANCZOS)
    base = imagen.convert("RGBA")
    base.alpha_composite(logo, ((base.width - logo.width) // 2, (base.height - logo.height) // 2))
    return base.convert("RGB")


def pagina_jpeg(recurso_id, numero, origen="recurso"):
    """JPEG de la página `numero` (desde 1) con la marca de agua, o None si no existe."""
    ver = version(recurso_id, origen)
    if ver is None or numero < 1:
        return None
    clave = (origen, recurso_id, ver, numero)
    guardado = _paginas.get(clave)
    if guardado is not None:
        return guardado
    datos = _datos(recurso_id, origen)
    with _candado:
        documento = pdfium.PdfDocument(datos)
        try:
            if numero > len(documento):
                return None
            pagina = documento[numero - 1]
            ancho = pagina.get_width() or 1
            imagen = pagina.render(scale=ANCHO_PAGINA / ancho).to_pil()
            pagina.close()
        finally:
            documento.close()
    salida = BytesIO()
    marcar(imagen).save(salida, "JPEG", quality=82, optimize=True)
    jpeg = salida.getvalue()
    _paginas.put(clave, jpeg)
    return jpeg
