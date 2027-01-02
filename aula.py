"""Aula: página de cada clase con sus partes, progreso del alumno y
administración de módulos y partes."""
from io import BytesIO
from urllib.parse import urlsplit, urlunsplit

from flask import Blueprint, abort, flash, make_response, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

import pdf_protegido
from db import db
from extensions import limiter
from forms import ModuloForm, ParteForm
from models import Clase, Curso, Imagen, Modulo, Parte, Recurso, ahora_argentina
from progreso import armar_aula, avance_clase, marcar, video_embed, vistos
from utils import acceso_a_clase, exigir_editor, puede_editar_curso, staff_required

bp = Blueprint("aula", __name__)


@bp.before_app_request
def impedir_compra_de_borradores():
    """Un curso en borrador no se puede abrir por enlace directo de compra."""
    if request.endpoint != "comprar_curso" or not request.view_args:
        return
    curso = db.session.get(Curso, request.view_args.get("curso_id"))
    if curso and not curso.publicada and not puede_editar_curso(current_user, curso):
        abort(404)


@bp.app_template_filter("video_embed")
def _filtro_video_embed(url):
    return video_embed(url)


def _clase_visible(curso_id, clase_id):
    """La clase, si existe, pertenece al curso y el usuario puede verla; si no, aborta."""
    curso = db.session.get(Curso, curso_id)
    clase = db.session.get(Clase, clase_id)
    if curso is None or clase is None or clase.curso_id != curso.id:
        abort(404)
    editor = puede_editar_curso(current_user, curso)
    if (not curso.publicada or not clase.publicada) and not editor:
        abort(404)
    return curso, clase


def _recurso_visible(curso_id, recurso_id):
    curso = db.session.get(Curso, curso_id)
    recurso = db.session.get(Recurso, recurso_id)
    if curso is None or recurso is None or recurso.clase.curso_id != curso.id:
        abort(404)
    editor = puede_editar_curso(current_user, curso)
    if (not curso.publicada or not recurso.clase.publicada) and not editor:
        abort(404)
    permitido, _, _ = acceso_a_clase(current_user, recurso.clase)
    if not permitido:
        abort(403)
    return curso, recurso


def _embed_con_inicio(embed, segundos):
    if not embed or not segundos:
        return embed
    partes = urlsplit(embed)
    host = (partes.hostname or "").lower()
    if "youtube-nocookie.com" in host or "drive.google.com" in host:
        query = partes.query + ("&" if partes.query else "") + f"start={segundos}"
        return urlunsplit((partes.scheme, partes.netloc, partes.path, query, partes.fragment))
    if "vimeo.com" in host:
        query = partes.query + ("&" if partes.query else "") + f"t={segundos}s"
        return urlunsplit((partes.scheme, partes.netloc, partes.path, query, partes.fragment))
    return embed


def _clase_gratis_reciente():
    return db.session.execute(
        db.select(Clase).join(Curso).where(
            Clase.gratis.is_(True), Clase.publicada.is_(True), Curso.publicada.is_(True)
        ).order_by(Clase.id.desc())
    ).scalars().first()


@bp.get("/clase-gratis")
@bp.get("/clase-gratis/<int:clase_id>")
def clase_gratis(clase_id=None):
    clase = db.session.get(Clase, clase_id) if clase_id else _clase_gratis_reciente()
    if (clase is None or not clase.gratis or not clase.publicada
            or not clase.curso.publicada):
        abort(404)
    partes = [
        (parte, video_embed(parte.video_url))
        for parte in clase.partes if video_embed(parte.video_url)
    ]
    return render_template("clase_gratis.html", clase=clase, partes=partes)


# ---------------------------------------------------------------- alumno

@bp.route("/curso/<int:curso_id>/clase/<int:clase_id>")
@login_required
def ver_clase(curso_id, clase_id):
    curso, clase = _clase_visible(curso_id, clase_id)
    permitido, motivo, vence_el = acceso_a_clase(current_user, clase)
    if not permitido:
        flash("No tenés acceso a este curso.", "warning")
        return redirect(url_for("mis_inscripciones"))

    parte = None
    if clase.partes:
        pedido = request.args.get("parte", type=int)
        parte = next((p for p in clase.partes if p.id == pedido), None) or clase.partes[0]

    recurso = None
    capitulo = None
    if clase.recursos:
        recurso_id = request.args.get("recurso", type=int)
        recurso = next((r for r in clase.recursos if r.id == recurso_id), None) if recurso_id else None
        if recurso_id and recurso is None:
            abort(404)
        if recurso is None and not parte:
            recurso = next((r for r in clase.recursos if r.tipo == "video"), clase.recursos[0])
        if recurso is not None:
            capitulo_id = request.args.get("capitulo", type=int)
            if capitulo_id:
                capitulo = next((c for c in recurso.capitulos if c.id == capitulo_id), None)
                if capitulo is None:
                    abort(404)
            elif recurso.capitulos:
                capitulo = recurso.capitulos[0]

    hechos = vistos(current_user, curso)
    clases = [c for c in curso.clases if c.publicada or puede_editar_curso(current_user, curso)]
    grupos, por_clase, total = armar_aula(curso, clases, hechos)

    # Anterior / siguiente siguiendo el orden en que se muestra el aula
    orden = [c for g in grupos for c in g.clases]
    i = orden.index(clase) if clase in orden else -1
    anterior = orden[i - 1] if i > 0 else None
    siguiente = orden[i + 1] if 0 <= i < len(orden) - 1 else None

    # El índice por temas manda acá con ?desde= (página del PDF o segundo del video)
    desde = max(request.args.get("desde", 0, type=int), 0)
    capitulo_pedido = bool(request.args.get("capitulo"))
    video = parte.video_url if parte else clase.grabacion
    embed = video_embed(video)
    video_archivo = None
    if recurso and recurso.tipo == "video":
        if recurso.archivo_datos:
            video = None
            video_archivo = url_for("aula.recurso_archivo", curso_id=curso.id, recurso_id=recurso.id)
            if capitulo:
                video_archivo += f"#t={capitulo.segundos}"
            embed = None
        else:
            video = recurso.url
            embed = _embed_con_inicio(video_embed(video), capitulo.segundos if capitulo else 0)
            if desde and not video_archivo and not capitulo_pedido:
                embed = _embed_con_inicio(video_embed(video), desde)
            elif desde and not capitulo_pedido:
                video_archivo = video_archivo.split("#")[0] + f"#t={desde}"
    paginas_pdf, enlaces_pdf = [], {}
    if recurso and recurso.tipo == "pdf":
        paginas_pdf = pdf_protegido.tamanos_paginas(recurso.id)
        enlaces_pdf = pdf_protegido.enlaces_internos(recurso.id)
    return render_template(
        "clase.html",
        paginas_pdf=paginas_pdf, enlaces_pdf=enlaces_pdf, desde=desde,
        con_indice=any(r.entradas for c in clases for r in c.recursos),
        curso=curso, clase=clase, parte=parte, hechos=hechos,
        grupos=grupos, por_clase=por_clase, total=total,
        avance=avance_clase(clase, hechos),
        video=video, embed=embed, recursos=clase.recursos,
        recurso=recurso, capitulo=capitulo, video_archivo=video_archivo,
        anterior=anterior, siguiente=siguiente,
        ahora=ahora_argentina(),
        acceso_actual=(permitido, motivo, vence_el),
        acceso_clase=acceso_a_clase,
    )


@bp.get("/curso/<int:curso_id>/recurso/<int:recurso_id>/archivo")
@login_required
def recurso_archivo(curso_id, recurso_id):
    curso, recurso = _recurso_visible(curso_id, recurso_id)
    if recurso.tipo not in {"archivo", "video"} or not recurso.archivo_datos:
        abort(404)
    return send_file(
        BytesIO(recurso.archivo_datos),
        mimetype=recurso.archivo_mimetype or "application/octet-stream",
        as_attachment=recurso.tipo == "archivo",
        download_name=recurso.archivo_nombre or "recurso",
        max_age=0,
    )


@bp.get("/curso/<int:curso_id>/recurso/<int:recurso_id>/pagina/<int:numero>")
@login_required
@limiter.limit("900 per hour", key_func=lambda: f"usuario-{current_user.get_id()}")
def pagina_pdf(curso_id, recurso_id, numero):
    """Una página del PDF de la clase como imagen con marca de agua.

    Solo la pide el visor del aula (manda un encabezado propio): abrir esta dirección
    en otra pestaña da 404, y el PDF original no tiene ninguna dirección propia.
    """
    if request.headers.get("X-ENID-Visor") != "1":
        abort(404)
    _, recurso = _recurso_visible(curso_id, recurso_id)
    if recurso.tipo != "pdf":
        abort(404)
    jpeg = pdf_protegido.pagina_jpeg(recurso.id, numero)
    if jpeg is None:
        abort(404)
    respuesta = make_response(jpeg)
    respuesta.headers["Content-Type"] = "image/jpeg"
    respuesta.headers["Cache-Control"] = "no-store, private"
    respuesta.headers["X-Robots-Tag"] = "noindex, nofollow"
    respuesta.headers["Content-Disposition"] = "inline"
    return respuesta


@bp.get("/curso/<int:curso_id>/recurso/<int:recurso_id>/imagen")
@login_required
def recurso_imagen(curso_id, recurso_id):
    _, recurso = _recurso_visible(curso_id, recurso_id)
    if recurso.tipo != "foto" or not recurso.imagen_id:
        abort(404)
    imagen = db.session.get(Imagen, recurso.imagen_id)
    if imagen is None:
        abort(404)
    return send_file(BytesIO(imagen.datos), mimetype=imagen.mimetype, max_age=0)


@bp.route("/curso/<int:curso_id>/clase/<int:clase_id>/visto", methods=["POST"])
@login_required
def marcar_visto(curso_id, clase_id):
    curso, clase = _clase_visible(curso_id, clase_id)
    if not acceso_a_clase(current_user, clase)[0]:
        abort(403)
    parte = None
    parte_id = request.form.get("parte_id", type=int)
    if parte_id:
        parte = db.session.get(Parte, parte_id)
        if parte is None or parte.clase_id != clase.id:
            abort(404)
    visto = request.form.get("visto", "1") == "1"
    marcar(current_user, clase, parte, visto)

    # Al marcar una parte como vista, pasa sola a la siguiente
    destino = parte.id if parte else None
    if visto and parte:
        siguientes = [p for p in clase.partes if p.orden > parte.orden or (p.orden == parte.orden and p.id > parte.id)]
        if siguientes:
            destino = siguientes[0].id
    return redirect(url_for("aula.ver_clase", curso_id=curso.id, clase_id=clase.id, parte=destino))


# ---------------------------------------------------------------- admin: módulos

def _curso_o_404(curso_id):
    return exigir_editor(db.session.get(Curso, curso_id))


@bp.route("/admin/cursos/<int:curso_id>/modulos/nuevo", methods=["GET", "POST"])
@staff_required
def nuevo_modulo(curso_id):
    curso = _curso_o_404(curso_id)
    form = ModuloForm()
    siguiente = max((m.orden for m in curso.modulos), default=0) + 1
    if request.method == "GET":
        form.orden.data = siguiente
    if form.validate_on_submit():
        modulo = Modulo(curso=curso, orden=form.orden.data if form.orden.data is not None else siguiente)
        _guardar_modulo(modulo, form)
        db.session.add(modulo)
        db.session.commit()
        flash("Módulo creado. Ahora podés asignarle clases desde cada clase.", "success")
        return redirect(url_for("administrar_clases", curso_id=curso.id))
    return render_template("admin/modulo_form.html", form=form, curso=curso, titulo="Nuevo módulo")


@bp.route("/admin/modulos/<int:modulo_id>/editar", methods=["GET", "POST"])
@staff_required
def editar_modulo(modulo_id):
    modulo = db.session.get(Modulo, modulo_id) or abort(404)
    exigir_editor(modulo.curso)
    form = ModuloForm(obj=modulo)
    if form.validate_on_submit():
        _guardar_modulo(modulo, form)
        db.session.commit()
        flash("Módulo actualizado.", "success")
        return redirect(url_for("administrar_clases", curso_id=modulo.curso_id))
    return render_template("admin/modulo_form.html", form=form, curso=modulo.curso, titulo="Editar módulo")


@bp.route("/admin/modulos/<int:modulo_id>/eliminar", methods=["POST"])
@staff_required
def eliminar_modulo(modulo_id):
    modulo = db.session.get(Modulo, modulo_id) or abort(404)
    exigir_editor(modulo.curso)
    curso_id = modulo.curso_id
    for clase in list(modulo.clases):
        clase.modulo_id = None  # las clases no se borran: quedan sin módulo
    db.session.delete(modulo)
    db.session.commit()
    flash("Módulo eliminado. Sus clases quedaron sin módulo.", "success")
    return redirect(url_for("administrar_clases", curso_id=curso_id))


def _guardar_modulo(modulo, form):
    modulo.titulo = form.titulo.data.strip()
    modulo.descripcion = (form.descripcion.data or "").strip() or None
    if form.orden.data is not None:
        modulo.orden = form.orden.data


# ---------------------------------------------------------------- admin: partes

@bp.route("/admin/clases/<int:clase_id>/partes")
@staff_required
def administrar_partes(clase_id):
    clase = db.session.get(Clase, clase_id) or abort(404)
    exigir_editor(clase.curso)
    return render_template("admin/partes.html", clase=clase, curso=clase.curso)


@bp.route("/admin/clases/<int:clase_id>/partes/nueva", methods=["GET", "POST"])
@staff_required
def nueva_parte(clase_id):
    clase = db.session.get(Clase, clase_id) or abort(404)
    exigir_editor(clase.curso)
    form = ParteForm()
    siguiente = max((p.orden for p in clase.partes), default=0) + 1
    if request.method == "GET":
        form.orden.data = siguiente
        form.titulo.data = f"Parte {len(clase.partes) + 1}"
    if form.validate_on_submit():
        parte = Parte(clase=clase, orden=siguiente)
        _guardar_parte(parte, form)
        db.session.add(parte)
        db.session.commit()
        flash("Parte agregada.", "success")
        if request.form.get("otra"):
            return redirect(url_for("aula.nueva_parte", clase_id=clase.id))
        return redirect(url_for("aula.administrar_partes", clase_id=clase.id))
    return render_template("admin/parte_form.html", form=form, clase=clase, titulo="Nueva parte")


@bp.route("/admin/partes/<int:parte_id>/editar", methods=["GET", "POST"])
@staff_required
def editar_parte(parte_id):
    parte = db.session.get(Parte, parte_id) or abort(404)
    exigir_editor(parte.clase.curso)
    form = ParteForm(obj=parte)
    if form.validate_on_submit():
        _guardar_parte(parte, form)
        db.session.commit()
        flash("Parte actualizada.", "success")
        return redirect(url_for("aula.administrar_partes", clase_id=parte.clase_id))
    return render_template("admin/parte_form.html", form=form, clase=parte.clase, titulo="Editar parte")


@bp.route("/admin/partes/<int:parte_id>/eliminar", methods=["POST"])
@staff_required
def eliminar_parte(parte_id):
    parte = db.session.get(Parte, parte_id) or abort(404)
    exigir_editor(parte.clase.curso)
    clase_id = parte.clase_id
    db.session.delete(parte)
    db.session.commit()
    flash("Parte eliminada.", "success")
    return redirect(url_for("aula.administrar_partes", clase_id=clase_id))


def _guardar_parte(parte, form):
    parte.titulo = form.titulo.data.strip()
    parte.video_url = (form.video_url.data or "").strip() or None
    parte.duracion_min = form.duracion_min.data
    if form.orden.data is not None:
        parte.orden = form.orden.data
