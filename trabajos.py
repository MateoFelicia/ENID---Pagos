"""Trabajo práctico de cada módulo en vivo: lo completa el profe y lo ve el alumno cuando se publica."""
from io import BytesIO

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from db import db
from editor import _leer_archivo
from models import Curso, TrabajoPractico, ahora_argentina
from utils import acceso_a_clase, acceso_a_curso, exigir_editor, puede_editar_curso, staff_required

bp = Blueprint("trabajos", __name__)

MAX_CONSIGNA = 10000


def puede_ver_tp(usuario, curso):
    """El TP se ve mientras el alumno tenga abierta al menos una clase del módulo (las gratis no cuentan)."""
    if puede_editar_curso(usuario, curso):
        return True
    tp = curso.trabajo
    if tp is None or not tp.publicado or not curso.publicada:
        return False
    if curso.fecha and ahora_argentina() < curso.fecha:
        return False
    clases = [c for c in curso.clases if c.publicada and not c.gratis]
    if not clases:
        return acceso_a_curso(usuario, curso)[0]
    return any(acceso_a_clase(usuario, c)[0] for c in clases)


def _modulo(curso_id):
    curso = db.session.get(Curso, curso_id)
    if curso is None or curso.modalidad != "vivo":
        abort(404)
    return curso


@bp.route("/profe/cursos/<int:curso_id>/tp", methods=["GET", "POST"])
@staff_required
def editar(curso_id):
    curso = exigir_editor(_modulo(curso_id))
    tp = curso.trabajo
    consigna = tp.consigna if tp else ""
    if request.method == "POST":
        consigna = (request.form.get("consigna") or "").strip()
        publicar = request.form.get("accion") == "publicar"
        error, archivo = None, None
        try:
            archivo = _leer_archivo(request.files.get("archivo"), "archivo")
        except ValueError as e:
            error = str(e)
        queda_archivo = archivo or (tp and tp.archivo_datos and not request.form.get("quitar_archivo"))
        if not error and len(consigna) > MAX_CONSIGNA:
            error = f"La consigna puede tener hasta {MAX_CONSIGNA} caracteres."
        if not error and publicar and not consigna and not queda_archivo:
            error = "El TP está vacío: escribí la consigna o subí un archivo antes de publicarlo."
        if error:
            flash(error, "danger")
        else:
            if tp is None:
                tp = TrabajoPractico(curso=curso)
                db.session.add(tp)
            tp.consigna = consigna or None
            if archivo:
                tp.archivo_nombre, tp.archivo_mimetype, tp.archivo_datos = archivo
            elif not queda_archivo:
                tp.archivo_nombre = tp.archivo_mimetype = tp.archivo_datos = None
            tp.publicado = publicar
            db.session.commit()
            flash("TP publicado: ya lo ven los alumnos del módulo." if publicar
                  else "Guardado como borrador: los alumnos no lo ven.", "success")
            return redirect(url_for("trabajos.editar", curso_id=curso.id))
    return render_template("profe/tp.html", curso=curso, tp=tp, consigna=consigna, max_consigna=MAX_CONSIGNA)


@bp.get("/curso/<int:curso_id>/tp/archivo")
@login_required
def archivo(curso_id):
    curso = _modulo(curso_id)
    if not puede_ver_tp(current_user, curso) or curso.trabajo is None or not curso.trabajo.archivo_datos:
        abort(404)
    tp = curso.trabajo
    return send_file(BytesIO(tp.archivo_datos), mimetype=tp.archivo_mimetype or "application/octet-stream",
                     as_attachment=True, download_name=tp.archivo_nombre or "trabajo-practico", max_age=0)
