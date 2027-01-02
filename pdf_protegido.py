"""PDF completo de una clase que se lee solo dentro del aula.

El PDF nunca sale del servidor: cada página se dibuja acá como imagen, con el escudo de
ENID grande y semitransparente en el centro, y el navegador la pinta en un <canvas>.
No hay enlace de descarga ni URL del archivo original.

Lo que esto NO puede impedir: que alguien saque capturas de pantalla o fotos al monitor.
Por eso va la marca de agua: cualquier copia queda marcada como material de ENID.
"""
import ctypes
import threading
from collections import OrderedDict
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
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
_enlaces = _Cache(64)      # (id, versión) -> enlaces internos por página
_logo = None


def limpiar_cache():
    _tamanos.clear()
    _paginas.clear()
    _enlaces.clear()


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


def _titulo(marcador):
    return " ".join((marcador.get_title() or "").replace("|", " ").split())


def marcadores(datos):
    """Los marcadores del PDF (los que arman Word o Acrobat) como entradas del índice:
    los del primer nivel son temas y los de abajo, sus aclaraciones."""
    entradas, tema = [], None
    with _candado:
        documento = pdfium.PdfDocument(datos)
        try:
            for m in documento.get_toc(max_depth=3):
                destino, titulo = m.get_dest(), _titulo(m)
                pagina = destino.get_index() if destino else None
                if m.level == 0:
                    tema = titulo[:80]
                if tema and titulo and pagina is not None:
                    entradas.append({"tema": tema, "detalle": titulo[:160] if m.level else None, "desde": pagina + 1})
        finally:
            documento.close()
    return entradas


def enlaces_internos(recurso_id, origen="recurso"):
    """Enlaces del PDF que saltan a otra de sus páginas: {página: [(destino, x, y, ancho, alto)]}.

    Las medidas van en % de la página. Como el visor muestra imágenes, sin esto un índice
    con enlaces hecho en Word, Canva o PowerPoint no se podría tocar."""
    clave = (origen, recurso_id, version(recurso_id, origen))
    if clave[2] is None:
        return {}
    guardado = _enlaces.get(clave)
    if guardado is not None:
        return guardado
    datos, encontrados = _datos(recurso_id, origen), {}
    with _candado:
        documento = pdfium.PdfDocument(datos)
        try:
            for n in range(len(documento)):
                pagina = documento[n]
                izq, abajo, der, arriba = pagina.get_bbox()
                ancho, alto = (der - izq) or 1, (arriba - abajo) or 1
                posicion, enlace = ctypes.c_int(0), pdfium_c.FPDF_LINK()
                # Las páginas giradas cambian de ejes: ahí no se marcan zonas
                while not pagina.get_rotation() and pdfium_c.FPDFLink_Enumerate(
                        pagina, ctypes.byref(posicion), ctypes.byref(enlace)):
                    destino = pdfium_c.FPDFLink_GetDest(documento, enlace)
                    if not destino:
                        accion = pdfium_c.FPDFLink_GetAction(enlace)
                        destino = pdfium_c.FPDFAction_GetDest(documento, accion) if accion else None
                    hasta = pdfium_c.FPDFDest_GetDestPageIndex(documento, destino) if destino else -1
                    zona = pdfium_c.FS_RECTF()
                    if hasta < 0 or not pdfium_c.FPDFLink_GetAnnotRect(enlace, ctypes.byref(zona)):
                        continue
                    x0, x1 = sorted((zona.left, zona.right))
                    y0, y1 = sorted((zona.bottom, zona.top))
                    encontrados.setdefault(n + 1, []).append((hasta + 1, *(round(100 * v, 2) for v in (
                        (x0 - izq) / ancho, (arriba - y1) / alto, (x1 - x0) / ancho, (y1 - y0) / alto))))
                pagina.close()
        finally:
            documento.close()
    _enlaces.put(clave, encontrados)
    return encontrados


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
