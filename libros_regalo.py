"""Libro de regalo en PDF de los packs.

Quien compró (y pagó) un pack con libro lo lee desde «Mis inscripciones», con el mismo visor
protegido que los PDF de las clases: páginas como imagen con el escudo de ENID, sin descarga.
El regalo no vence aunque termine el acceso a las clases del pack.
"""
from flask import Blueprint, abort, make_response, render_template, request
from flask_login import current_user, login_required

import pdf_protegido
from db import db
from extensions import limiter
from models import Inscripcion, Pack

bp = Blueprint("libros", __name__)


def pack_con_libro_comprado(pack_id):
    """El pack que regala el libro, si tiene el PDF cargado y el alumno pagó ese pack u otro que
    lo incluye (el anual trae los regalos de los cuatrimestres); si no, 404."""
    pack = db.session.get(Pack, pack_id)
    if pack is None or not pack.libro_archivo_id:
        abort(404)
    if not getattr(current_user, "es_admin", False):
        comprados = db.session.execute(db.select(Pack).join(Inscripcion).where(
            Inscripcion.usuario_id == current_user.id, Inscripcion.estado == "pagada",
        )).scalars().unique()
        if not any(pack in comprado.regalos() for comprado in comprados):
            abort(404)
    return pack


def compradores_del_regalo(pack):
    """Usuarios que pagaron este pack u otro que trae su regalo (el anual), sin repetir."""
    inscripciones = db.session.execute(db.select(Inscripcion).where(
        Inscripcion.estado == "pagada", Inscripcion.pack_id.is_not(None))).scalars()
    usuarios = {}
    for ins in inscripciones:
        if ins.usuario is not None and pack in ins.pack.regalos():
            usuarios.setdefault(ins.usuario.id, ins.usuario)
    return list(usuarios.values())


def avisar_regalo_listo(pack):
    """Manda a cada comprador el aviso de que ya puede leer el regalo. Devuelve cuántos salieron."""
    from emailer import armar_regalo_listo, enviar_varios
    return enviar_varios([armar_regalo_listo(u, pack) for u in compradores_del_regalo(pack)])


@bp.get("/mis-libros/<int:pack_id>")
@login_required
def leer(pack_id):
    pack = pack_con_libro_comprado(pack_id)
    return render_template("libro.html", pack=pack,
                           paginas=pdf_protegido.tamanos_paginas(pack.libro_archivo_id, origen="archivo"))


@bp.get("/mis-libros/<int:pack_id>/pagina/<int:numero>")
@login_required
@limiter.limit("900 per hour", key_func=lambda: f"usuario-{current_user.get_id()}")
def pagina(pack_id, numero):
    """Una página del libro como imagen con marca de agua (solo para el visor)."""
    if request.headers.get("X-ENID-Visor") != "1":
        abort(404)
    pack = pack_con_libro_comprado(pack_id)
    jpeg = pdf_protegido.pagina_jpeg(pack.libro_archivo_id, numero, origen="archivo")
    if jpeg is None:
        abort(404)
    respuesta = make_response(jpeg)
    respuesta.headers["Content-Type"] = "image/jpeg"
    respuesta.headers["Cache-Control"] = "no-store, private"
    respuesta.headers["X-Robots-Tag"] = "noindex, nofollow"
    respuesta.headers["Content-Disposition"] = "inline"
    return respuesta
