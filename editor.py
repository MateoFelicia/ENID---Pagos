"""Editor único del curso para administración y profesores asignados."""
import re
from urllib.parse import urlparse

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from werkzeug.utils import secure_filename

from db import db
from imagenes import ImagenInvalida
import indice
import pdf_protegido
from pdfs import PdfInvalido, leer_pdf
from models import CapituloVideo, Clase, Curso, Modulo, Recurso
from progreso import video_embed
from sitio import _guardar_imagen
from utils import exigir_editor, staff_required

bp = Blueprint("editor", __name__)

MAX_ARCHIVO = 30 * 1024 * 1024
EXTENSIONES_ARCHIVO = {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "zip", "txt", "mp4", "webm", "mov"}
TIPOS_VIDEO = {"mp4", "webm", "mov"}


def capitulos_desde_texto(texto):
    """Convierte filas «Título | mm:ss» en capítulos; devuelve también los errores."""
    capitulos, errores = [], []
    for numero, fila in enumerate((texto or "").splitlines(), 1):
        if not fila.strip():
            continue
        coincidencia = re.fullmatch(r"\s*(.{1,160}?)\s*\|\s*(\d{1,4}):([0-5]\d)\s*", fila)
        if not coincidencia:
            errores.append(f"Línea {numero}: usá Título | mm:ss, por ejemplo «Presión | 01:25».")
            continue
        titulo, minutos, segundos = coincidencia.groups()
        capitulos.append({"titulo": titulo.strip(), "segundos": int(minutos) * 60 + int(segundos)})
    return capitulos, errores


def _curso_editor(curso_id):
    return exigir_editor(db.session.get(Curso, curso_id))


def _recurso_editor(curso, recurso_id):
    recurso = db.session.get(Recurso, recurso_id)
    if recurso is None or recurso.clase.curso_id != curso.id:
        abort(404)
    return recurso


def _url_valida(url):
    try:
        parsed = urlparse((url or "").strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname)
    except ValueError:
        return False


def _leer_archivo(archivo, tipo):
    if not archivo or not archivo.filename:
        return None
    nombre = secure_filename(archivo.filename)
    extension = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    permitidas = TIPOS_VIDEO if tipo == "video" else EXTENSIONES_ARCHIVO
    if extension not in permitidas:
        raise ValueError("Ese tipo de archivo no está permitido.")
    datos = archivo.stream.read(MAX_ARCHIVO + 1)
    archivo.stream.seek(0)
    if len(datos) > MAX_ARCHIVO:
        raise ValueError("El archivo pesa más de 30 MB. Probá con uno más liviano.")
    if tipo == "video" and not (archivo.mimetype or "").startswith("video/"):
        raise ValueError("El archivo no parece ser un video compatible.")
    return nombre[:255], archivo.mimetype or "application/octet-stream", datos


def _sincronizar_capitulos(recurso, texto):
    capitulos, errores = capitulos_desde_texto(texto)
    if errores:
        return errores
    recurso.capitulos.clear()
    recurso.capitulos.extend(
        CapituloVideo(titulo=fila["titulo"], segundos=fila["segundos"], orden=orden)
        for orden, fila in enumerate(capitulos, 1)
    )
    return []


def _guardar_recurso(recurso, clase, tipo):
    if tipo not in {"video", "link", "foto", "archivo", "pdf", "texto"}:
        abort(400)
    titulo = (request.form.get("titulo") or "").strip()
    if not titulo or len(titulo) > 160:
        flash("Poné un título de hasta 160 caracteres.", "danger")
        return False

    url = (request.form.get("url") or "").strip()
    texto = (request.form.get("texto") or "").strip()
    archivo = request.files.get("archivo")
    foto = request.files.get("foto")
    archivo_guardado = None
    try:
        if tipo in {"video", "link"}:
            if archivo and archivo.filename:
                archivo_guardado = _leer_archivo(archivo, tipo)
                url = ""
            elif not _url_valida(url):
                flash("Pegá un enlace completo que empiece con https:// o http://.", "danger")
                return False
            elif tipo == "video" and video_embed(url) is None:
                flash("Ese enlace no parece ser de YouTube, Vimeo o Google Drive. Revisalo y probá de nuevo.", "danger")
                return False
        elif tipo == "foto":
            if foto and foto.filename:
                recurso.imagen = _guardar_imagen(foto, max_lado=1600)
            elif recurso.imagen is None:
                flash("Elegí una imagen JPG, PNG, WEBP o GIF de hasta 10 MB.", "danger")
                return False
        elif tipo == "archivo":
            archivo_guardado = _leer_archivo(archivo, tipo)
            if archivo_guardado is None and not recurso.archivo_datos:
                flash("Elegí un archivo para subir.", "danger")
                return False
        elif tipo == "pdf":
            # PDF completo de la clase: se lee solo en el aula, nunca se descarga
            if archivo and archivo.filename:
                datos, _ = leer_pdf(archivo, max_bytes=pdf_protegido.MAX_BYTES)
                nombre = secure_filename(archivo.filename)[:255] or "clase.pdf"
                archivo_guardado = (nombre, "application/pdf", datos)
            elif not recurso.archivo_datos:
                flash("Elegí el PDF de la clase para subir.", "danger")
                return False
        elif tipo == "texto" and not texto:
            flash("Escribí el texto que querés guardar.", "danger")
            return False
    except ImagenInvalida as error:
        flash(str(error), "danger")
        return False
    except (ValueError, PdfInvalido) as error:
        flash(str(error), "danger")
        return False

    recurso.clase = clase
    recurso.tipo = tipo
    recurso.titulo = titulo
    recurso.url = url if tipo in {"video", "link"} else None
    recurso.texto = texto if tipo == "texto" else None
    if archivo_guardado:
        recurso.archivo_nombre, recurso.archivo_mimetype, recurso.archivo_datos = archivo_guardado
        if tipo == "pdf":
            pdf_protegido.limpiar_cache()

    if tipo == "video" and not archivo_guardado:
        errores = _sincronizar_capitulos(recurso, request.form.get("capitulos", ""))
        if errores:
            for error in errores:
                flash(error, "danger")
            return False
    elif tipo != "video":
        recurso.capitulos.clear()

    entradas, errores = indice.entradas_desde_texto(request.form.get("indice"), tipo)
    if errores:
        for error in errores:
            flash(error, "danger")
        return False
    if tipo == "pdf" and archivo_guardado and not entradas:
        entradas = pdf_protegido.marcadores(archivo_guardado[2])
        if entradas:
            flash("El PDF trae marcadores: armé el índice con ellos. Revisalo abajo.", "info")
    indice.guardar(recurso, entradas)
    return True


@bp.route("/admin/cursos/<int:curso_id>/editor")
@bp.route("/profe/cursos/<int:curso_id>/editor")
@staff_required
def curso(curso_id):
    curso = _curso_editor(curso_id)
    return render_template("editor/curso.html", curso=curso, texto_indice=indice.texto_de, embeds={
        recurso.id: video_embed(recurso.url) for clase in curso.clases for recurso in clase.recursos
    })


@bp.post("/cursos/<int:curso_id>/clases/<int:clase_id>/recursos")
@staff_required
def nuevo_recurso(curso_id, clase_id):
    curso = _curso_editor(curso_id)
    clase = db.session.get(Clase, clase_id)
    if clase is None or clase.curso_id != curso.id:
        abort(404)
    tipo = request.form.get("tipo", "")
    recurso = Recurso(clase=clase, orden=max((item.orden for item in clase.recursos), default=0) + 1)
    if _guardar_recurso(recurso, clase, tipo):
        db.session.add(recurso)
        db.session.commit()
        flash("Guardado ✓", "success")
    return redirect(url_for("editor.curso", curso_id=curso.id) + f"#clase-{clase.id}")


@bp.post("/cursos/<int:curso_id>/recursos/<int:recurso_id>/guardar")
@staff_required
def guardar_recurso(curso_id, recurso_id):
    curso = _curso_editor(curso_id)
    recurso = _recurso_editor(curso, recurso_id)
    if _guardar_recurso(recurso, recurso.clase, recurso.tipo):
        db.session.commit()
        flash("Guardado ✓", "success")
    else:
        db.session.rollback()
    return redirect(url_for("editor.curso", curso_id=curso.id) + f"#clase-{recurso.clase_id}")


@bp.post("/cursos/<int:curso_id>/recursos/<int:recurso_id>/eliminar")
@staff_required
def eliminar_recurso(curso_id, recurso_id):
    curso = _curso_editor(curso_id)
    recurso = _recurso_editor(curso, recurso_id)
    clase_id = recurso.clase_id
    db.session.delete(recurso)
    db.session.commit()
    flash("Recurso eliminado.", "success")
    return redirect(url_for("editor.curso", curso_id=curso.id) + f"#clase-{clase_id}")


@bp.post("/cursos/<int:curso_id>/ordenar")
@staff_required
def ordenar(curso_id):
    curso = _curso_editor(curso_id)
    tipo = request.form.get("tipo")
    identidad = request.form.get("id", type=int)
    direccion = -1 if request.form.get("direccion") == "arriba" else 1
    if tipo == "modulo":
        actual = db.session.get(Modulo, identidad)
        if actual is None or actual.curso_id != curso.id:
            abort(404)
        lista = curso.modulos
        clave_grupo = lambda item: True
    elif tipo == "clase":
        actual = db.session.get(Clase, identidad)
        if actual is None or actual.curso_id != curso.id:
            abort(404)
        lista = curso.clases
        clave_grupo = lambda item: item.modulo_id == actual.modulo_id
    elif tipo == "recurso":
        actual = db.session.get(Recurso, identidad)
        if actual is None or actual.clase.curso_id != curso.id:
            abort(404)
        lista = actual.clase.recursos
        clave_grupo = lambda item: True
    else:
        abort(400)
    grupo = [item for item in lista if clave_grupo(item)]
    posicion = grupo.index(actual)
    destino = posicion + direccion
    if 0 <= destino < len(grupo):
        for orden, item in enumerate(grupo, 1):
            item.orden = orden
        grupo[posicion].orden, grupo[destino].orden = grupo[destino].orden, grupo[posicion].orden
        db.session.commit()
        flash("Orden actualizado ✓", "success")
    return redirect(url_for("editor.curso", curso_id=curso.id))
