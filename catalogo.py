"""Páginas de venta: la ficha de cada curso o pack antes de pagar, el formulario para
bajar el dossier y la muestra gratis, y el panel para cargarlas."""
import csv
import io
import re
from collections import namedtuple
from decimal import Decimal
from io import BytesIO

from flask import (
    Blueprint, Response, abort, current_app, flash, redirect, render_template, request, send_file, url_for,
)
from flask_login import current_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

import emailer
import indice
import sitio
from db import db
from extensions import limiter
from models import (
    MESES_CAPSULA, Archivo, Curso, FichaVenta, Interesado, Pack, ahora_argentina,
)
from pdfs import PdfInvalido, leer_pdf
from progreso import resumen_curso
from utils import acceso_a_curso, admin_required, inscripcion_con_acceso, puede_editar_curso

bp = Blueprint("catalogo", __name__)

DIAS_ENLACE = 60
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MESES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

BloqueTemario = namedtuple("BloqueTemario", "titulo detalle items")
Dato = namedtuple("Dato", "icono etiqueta valor")


# ---------------------------------------------------------------- ayudas

def ficha_de(producto):
    """La ficha cargada, o una vacía que no se guarda (para no romper la página)."""
    return producto.ficha if producto.ficha is not None else FichaVenta(certificado=False)


def _serializador():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def _token(tipo, producto_id, interesado_id):
    return _serializador().dumps({"t": tipo, "id": producto_id, "i": interesado_id}, salt="material")


def _leer_token(token):
    try:
        datos = _serializador().loads(token, salt="material", max_age=DIAS_ENLACE * 24 * 3600)
    except (SignatureExpired, BadSignature):
        return None
    if not isinstance(datos, dict) or datos.get("t") not in ("curso", "pack"):
        return None
    modelo = Curso if datos["t"] == "curso" else Pack
    producto = db.session.get(modelo, datos.get("id"))
    return (datos["t"], producto) if producto is not None else None


def _producto_publico(tipo, producto_id):
    if tipo == "curso":
        curso = db.session.get(Curso, producto_id)
        visible = curso is not None and curso.activo and (
            curso.publicada or (current_user.is_authenticated and puede_editar_curso(current_user, curso)))
        return curso if visible else None
    if tipo == "pack":
        pack = db.session.get(Pack, producto_id)
        visible = pack is not None and pack.cursos and (
            pack.publicada or (current_user.is_authenticated and current_user.es_admin))
        return pack if visible else None
    return None


def mes_anio(fecha):
    return f"{MESES[fecha.month].capitalize()} {fecha.year}" if fecha else ""


def _temario_curso(curso):
    clases = [c for c in curso.clases if c.publicada]
    bloques = []
    for modulo in curso.modulos:
        clases_modulo = [c for c in clases if c.modulo_id == modulo.id]
        items = [c.titulo for c in clases_modulo]
        detalle = modulo.descripcion
        if curso.modalidad == "vivo" and curso.minutos_por_clase and clases_modulo:
            cantidad = len(clases_modulo)
            duracion = f"{cantidad} clase{'s' if cantidad != 1 else ''} en vivo de {curso.minutos_por_clase} min"
            detalle = " · ".join(texto for texto in (detalle, duracion) if texto)
        if items or modulo.descripcion:
            bloques.append(BloqueTemario(modulo.titulo, detalle, items))
    sueltas = [c for c in clases if c.modulo_id is None or c.modulo_id not in {m.id for m in curso.modulos}]
    if sueltas and not bloques and any(c.descripcion for c in sueltas):
        # Módulo del programa en vivo: cada clase es un bloque con sus temas (una línea por tema)
        for clase in sueltas:
            detalle = " · ".join(x for x in (
                fecha_corta(clase.fecha),
                f"{curso.minutos_por_clase} min en vivo" if curso.modalidad == "vivo" and curso.minutos_por_clase else None,
            ) if x) or None
            temas = [t.strip() for t in (clase.descripcion or "").splitlines() if t.strip()]
            bloques.append(BloqueTemario(clase.titulo, detalle, temas))
    elif sueltas:
        bloques.append(BloqueTemario("Clases" if bloques else "", None, [c.titulo for c in sueltas]))
    return bloques


DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def fecha_corta(fecha):
    """«miércoles 3/2 · 21 h» (hora de Argentina)."""
    if not fecha:
        return None
    hora = f"{fecha.hour} h" if not fecha.minute else f"{fecha:%H:%M} h"
    return f"{DIAS[fecha.weekday()]} {fecha.day}/{fecha.month} · {hora}"


def _cursos_del_pack(pack):
    return sorted(pack.cursos, key=lambda c: (c.numero is None, c.numero or 0, c.fecha is None, c.fecha, c.id))


def _temario_pack(pack):
    bloques = []
    for curso in _cursos_del_pack(pack):
        titulo = f"Módulo {curso.numero} · {curso.nombre}" if curso.numero else curso.nombre
        detalle = " · ".join(x for x in (mes_anio(curso.fecha), curso.descripcion) if x) or None
        items = [c.titulo for c in curso.clases if c.publicada]
        bloques.append(BloqueTemario(titulo, detalle, items))
    return bloques


def _profes(cursos):
    vistos, profes = set(), []
    for curso in cursos:
        for profe in curso.profesores:
            if profe.id not in vistos:
                vistos.add(profe.id)
                profes.append(profe)
    return profes


def _datos_curso(curso, ficha):
    r = resumen_curso(curso)
    datos = []
    if curso.modalidad == "capsula":
        datos.append(Dato("grabada", "Modalidad", "Videos y PDF, 100% online" if curso.destacada else "Cápsula pregrabada, 100% online"))
        datos.append(Dato("acceso", "Acceso", f"{MESES_CAPSULA} meses desde que pagás"))
    else:
        datos.append(Dato("envivo", "Modalidad", "En vivo por Google Meet, con grabación"))
        if curso.fecha:
            datos.append(Dato("calendario", "Inicio", curso.fecha.strftime("%d/%m/%Y")))
        datos.append(Dato("acceso", "Acceso", "Cada clase, 1 mes desde que se dicta"))
    if curso.destacada:
        tipos = [x.tipo for c in curso.clases if c.publicada for x in c.recursos]
        cuenta = [f"{tipos.count(t)} {n if tipos.count(t) == 1 else p}"
                  for t, n, p in (("pdf", "PDF", "PDF"), ("video", "video", "videos")) if t in tipos]
        if cuenta:
            datos.append(Dato("clases", "Material", " y ".join(cuenta)))
    elif r.clases:
        datos.append(Dato("clases", "Clases", f"{r.clases} clase{'s' if r.clases != 1 else ''}"
                          + (f" · {r.videos} videos" if r.videos else "")))
    if r.duracion:
        datos.append(Dato("duracion", "Duración", r.duracion))
    if curso.profesores:
        datos.append(Dato("profe", "Docente" + ("s" if len(curso.profesores) > 1 else ""),
                          ", ".join(p.nombre for p in curso.profesores)))
    if ficha.certificado:
        datos.append(Dato("certificado", "Certificado", "Incluido"))
    return datos


def _datos_pack(pack, ficha):
    cursos = _cursos_del_pack(pack)
    fechas = [c.fecha for c in cursos if c.fecha]
    datos = [Dato("envivo", "Modalidad", "En vivo por Google Meet, con grabación"),
             Dato("modulos", "Módulos", f"{len(cursos)} módulo{'s' if len(cursos) != 1 else ''}")]
    if fechas:
        desde, hasta = min(fechas), max(fechas)
        datos.append(Dato("calendario", "Cursada", mes_anio(desde) if desde == hasta
                          else f"{mes_anio(desde)} a {mes_anio(hasta)}"))
    datos.append(Dato("acceso", "Acceso", f"Hasta el {pack.acceso_hasta.strftime('%d/%m/%Y')}"
                      if pack.acceso_hasta else "Todas las clases del pack"))
    profes = _profes(cursos)
    if profes:
        datos.append(Dato("profe", "Docente" + ("s" if len(profes) > 1 else ""), ", ".join(p.nombre for p in profes)))
    if ficha.certificado:
        datos.append(Dato("certificado", "Certificado", "Incluido"))
    regalos = pack.regalos()
    if regalos:
        def lista(packs):
            nombres = [f"«{p.libro_regalo}»" for p in packs]
            return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]
        texto = f"{lista(regalos)} en PDF, para leer desde tu cuenta"
        pendientes = [p for p in regalos if not p.libro_archivo_id]
        if pendientes:
            texto += (f". {lista(pendientes)} {'está' if len(pendientes) == 1 else 'están'} en preparación: "
                      "si te inscribís ahora, te avisamos por mail cuando se pueda leer")
        datos.append(Dato("libro", "Regalo" + ("s" if len(regalos) > 1 else ""), texto))
    return datos


def _estado_curso(curso):
    """'acceso', 'pendiente' o None, para elegir el botón."""
    if not current_user.is_authenticated:
        return None
    if inscripcion_con_acceso(current_user, curso) or (
            curso.modalidad == "vivo" and acceso_a_curso(current_user, curso)[0]):
        return "acceso"
    if any(i.estado == "pendiente" and i.curso_id == curso.id for i in current_user.inscripciones):
        return "pendiente"
    return None


def _estado_pack(pack):
    if not current_user.is_authenticated:
        return None
    propias = [i for i in current_user.inscripciones if i.pack_id == pack.id]
    if any(i.estado == "pagada" for i in propias):
        return "acceso"
    return "pendiente" if any(i.estado == "pendiente" for i in propias) else None


def _packs_con(curso):
    ahora = ahora_argentina()
    return [p for p in curso.packs if p.publicada and (p.vendible_hasta is None or ahora <= p.vendible_hasta)]


def contexto_ficha(tipo, producto):
    ficha = ficha_de(producto)
    comun = {"tipo": tipo, "producto": producto, "ficha": ficha,
             "preguntas": sitio.contenido_portada()["preguntas"]}
    if tipo == "curso":
        cursos = [producto]
        comun.update(
            temas=indice.temas_de(producto, [c for c in producto.clases if c.publicada]),
            datos=_datos_curso(producto, ficha), temario=_temario_curso(producto),
            profes=_profes(cursos), estado=_estado_curso(producto), packs=_packs_con(producto),
            vendible=producto.activo, etiqueta=(
                "MATERIAL · VIDEOS Y PDF" if producto.modalidad == "capsula" and producto.destacada
                else "CÁPSULA PREGRABADA" if producto.modalidad == "capsula"
                else (f"MÓDULO {producto.numero} · EN VIVO" if producto.numero else "CURSO EN VIVO")),
        )
    else:
        cursos = _cursos_del_pack(producto)
        suelto = sum((c.precio for c in cursos), Decimal("0"))
        comun.update(
            datos=_datos_pack(producto, ficha), temario=_temario_pack(producto), profes=_profes(cursos),
            estado=_estado_pack(producto), packs=[], cursos=cursos, ahorro=max(suelto - producto.precio, Decimal("0")),
            vendible=producto.vendible_hasta is None or ahora_argentina() <= producto.vendible_hasta,
            etiqueta="PROGRAMA EN VIVO",
        )
    return comun


# ---------------------------------------------------------------- páginas públicas

@bp.get("/cursos/<int:curso_id>")
def ver_curso_info(curso_id):
    curso = _producto_publico("curso", curso_id)
    if curso is None:
        abort(404)
    return render_template("catalogo/ficha.html", **contexto_ficha("curso", curso))


@bp.post("/material/<tipo>/<int:producto_id>")
@limiter.limit("10 per hour")
def pedir_material(tipo, producto_id):
    producto = _producto_publico(tipo, producto_id)
    if producto is None:
        abort(404)
    volver = (url_for("catalogo.ver_curso_info", curso_id=producto.id) if tipo == "curso"
              else url_for("ver_pack", pack_id=producto.id)) + "#dossier"
    nombre = (request.form.get("nombre") or "").strip()[:120]
    email = (request.form.get("email") or "").strip().lower()[:120]
    telefono = (request.form.get("telefono") or "").strip()[:40]
    digitos = re.sub(r"\D", "", telefono)
    if len(nombre) < 2 or not EMAIL_RE.match(email) or not 6 <= len(digitos) <= 15:
        flash("Revisá tu nombre, tu email y tu teléfono (con código de área).", "warning")
        return redirect(volver)

    interesado = Interesado(nombre=nombre, email=email, telefono=telefono,
                            curso_id=producto.id if tipo == "curso" else None,
                            pack_id=producto.id if tipo == "pack" else None)
    db.session.add(interesado)
    db.session.commit()
    token = _token(tipo, producto.id, interesado.id)
    try:
        html = emailer._renderizar(
            "material", nombre=nombre, producto=producto, ficha=ficha_de(producto),
            url_material=emailer.url_externa("catalogo.ver_material", token=token), dias=DIAS_ENLACE,
        )
        emailer.enviar_email(email, f"Tu material de {producto.nombre} | ENID", html)
    except Exception:  # el mail es un extra: la descarga sigue igual
        current_app.logger.warning("No se pudo enviar el mail del material", exc_info=True)
    return redirect(url_for("catalogo.ver_material", token=token))


@bp.get("/material/<token>")
def ver_material(token):
    leido = _leer_token(token)
    if leido is None:
        flash("El enlace venció. Dejanos tus datos de nuevo y te lo mandamos.", "warning")
        return redirect(url_for("inicio") + "#precio")
    tipo, producto = leido
    return render_template("catalogo/material.html", token=token, tipo=tipo, producto=producto,
                           ficha=ficha_de(producto), dias=DIAS_ENLACE)


@bp.get("/material/<token>/dossier")
def ver_dossier(token):
    leido = _leer_token(token)
    if leido is None:
        return redirect(url_for("catalogo.ver_material", token=token))
    tipo, producto = leido
    return render_template("catalogo/dossier.html", **contexto_ficha(tipo, producto))


@bp.get("/material/<token>/<any(dossier, muestra):cual>.pdf")
def bajar_pdf(token, cual):
    leido = _leer_token(token)
    if leido is None:
        return redirect(url_for("catalogo.ver_material", token=token))
    _, producto = leido
    archivo = getattr(ficha_de(producto), cual)
    if archivo is None:
        abort(404)
    nombre = re.sub(r"[^A-Za-z0-9]+", "-", f"ENID {producto.nombre} {cual}").strip("-") + ".pdf"
    return send_file(BytesIO(archivo.datos), mimetype="application/pdf", download_name=nombre, as_attachment=False)


# ---------------------------------------------------------------- panel

def _producto_admin(tipo, producto_id):
    modelo = {"curso": Curso, "pack": Pack}.get(tipo)
    producto = db.session.get(modelo, producto_id) if modelo else None
    if producto is None:
        abort(404)
    return producto


def _guardar_pdf(archivo, paginas=None):
    datos, total = leer_pdf(archivo, paginas)
    return Archivo(nombre=(archivo.filename or "archivo.pdf")[:160], mimetype="application/pdf",
                   datos=datos, paginas=total)


@bp.route("/admin/ficha/<tipo>/<int:producto_id>", methods=["GET", "POST"])
@admin_required
def editar_ficha(tipo, producto_id):
    producto = _producto_admin(tipo, producto_id)
    ficha = producto.ficha
    if request.method == "POST":
        if ficha is None:
            ficha = FichaVenta(curso=producto) if tipo == "curso" else FichaVenta(pack=producto)
            db.session.add(ficha)
        ficha.presentacion = (request.form.get("presentacion") or "").strip() or None
        ficha.objetivos = (request.form.get("objetivos") or "").strip() or None
        ficha.dirigido_a = (request.form.get("dirigido_a") or "").strip() or None
        ficha.certificado = request.form.get("certificado") == "on"
        ficha.certificado_texto = (request.form.get("certificado_texto") or "").strip()[:300] or None
        ficha.muestra_titulo = (request.form.get("muestra_titulo") or "").strip()[:160] or None
        try:
            paginas = max(1, min(int(request.form.get("muestra_paginas") or 15), 200))
        except ValueError:
            paginas = 15
        try:
            if request.form.get("quitar_dossier") == "on":
                ficha.dossier = None
            elif request.files.get("dossier") and request.files["dossier"].filename:
                ficha.dossier = _guardar_pdf(request.files["dossier"])
            if request.form.get("quitar_muestra") == "on":
                ficha.muestra = None
            elif request.files.get("muestra") and request.files["muestra"].filename:
                ficha.muestra = _guardar_pdf(request.files["muestra"], paginas)
        except PdfInvalido as error:
            db.session.rollback()
            flash(str(error), "warning")
            return redirect(request.url)
        db.session.commit()
        _borrar_archivos_huerfanos()
        flash("Ficha guardada.", "success")
        return redirect(request.url)
    ver = (url_for("catalogo.ver_curso_info", curso_id=producto.id) if tipo == "curso"
           else url_for("ver_pack", pack_id=producto.id))
    return render_template("admin/ficha_form.html", tipo=tipo, producto=producto,
                           ficha=ficha_de(producto), url_ver=ver)


def _borrar_archivos_huerfanos():
    usados = {i for fila in db.session.execute(db.select(FichaVenta.dossier_id, FichaVenta.muestra_id)) for i in fila if i}
    huerfanos = db.session.execute(db.select(Archivo).where(Archivo.id.not_in(usados) if usados else db.true())).scalars().all()
    for archivo in huerfanos:
        db.session.delete(archivo)
    if huerfanos:
        db.session.commit()


@bp.get("/admin/interesados")
@admin_required
def interesados():
    filas = db.session.execute(db.select(Interesado).order_by(Interesado.creado_en.desc(), Interesado.id.desc())).scalars().all()
    return render_template("admin/interesados.html", interesados=filas)


@bp.get("/admin/interesados.csv")
@admin_required
def interesados_csv():
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(["Fecha", "Nombre", "Email", "Teléfono", "Pidió material de"])
    filas = db.session.execute(db.select(Interesado).order_by(Interesado.creado_en.desc())).scalars()
    for i in filas:
        escritor.writerow([i.creado_en.strftime("%d/%m/%Y %H:%M") if i.creado_en else "",
                           *(_celda(v) for v in (i.nombre, i.email, i.telefono, i.producto_nombre))])
    return Response("﻿" + salida.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=interesados.csv"})


def _celda(valor):
    """Evita que Excel ejecute fórmulas que alguien escribió en el formulario."""
    valor = valor or ""
    return "'" + valor if valor[:1] in ("=", "+", "-", "@") else valor
