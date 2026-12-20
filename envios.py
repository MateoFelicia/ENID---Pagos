"""Libro de regalo: dirección de envío al comprar un pack con libro y lista de envíos en el panel."""
import re

from flask import Blueprint, abort, redirect, render_template, url_for
from flask_login import current_user

from db import db
from models import Inscripcion, ahora_argentina
from utils import admin_required

bp = Blueprint("envios", __name__)

PROVINCIAS = [
    "Buenos Aires", "Ciudad Autónoma de Buenos Aires", "Catamarca", "Chaco", "Chubut", "Córdoba",
    "Corrientes", "Entre Ríos", "Formosa", "Jujuy", "La Pampa", "La Rioja", "Mendoza", "Misiones",
    "Neuquén", "Río Negro", "Salta", "San Juan", "San Luis", "Santa Cruz", "Santa Fe",
    "Santiago del Estero", "Tierra del Fuego", "Tucumán",
]

CAMPOS = {
    "envio_nombre": ("Nombre de quien recibe", 120),
    "envio_telefono": ("Teléfono", 40),
    "envio_direccion": ("Calle, número, piso y depto.", 200),
    "envio_localidad": ("Localidad", 120),
    "envio_provincia": ("Provincia", 60),
    "envio_cp": ("Código postal", 12),
}


def leer_envio(formulario):
    """Devuelve (datos, errores) con los datos de envío del formulario."""
    datos = {campo: (formulario.get(campo) or "").strip()[:largo] for campo, (_, largo) in CAMPOS.items()}
    errores = [f"Falta: {CAMPOS[c][0].lower()}." for c, v in datos.items() if not v]
    if datos["envio_provincia"] and datos["envio_provincia"] not in PROVINCIAS:
        errores.append("Elegí una provincia de la lista.")
    if datos["envio_cp"] and not re.fullmatch(r"[A-Za-z]?\d{4}[A-Za-z]{0,3}", datos["envio_cp"]):
        errores.append("El código postal no parece válido (por ejemplo: 5016 o X5016ABC).")
    if datos["envio_telefono"] and len(re.sub(r"\D", "", datos["envio_telefono"])) < 8:
        errores.append("Revisá el teléfono: tiene que tener al menos 8 números.")
    return datos, errores


def ultimo_envio(usuario):
    """Los datos de envío de la última compra con libro de este alumno (para no volver a pedirlos)."""
    anterior = db.session.execute(
        db.select(Inscripcion).where(Inscripcion.usuario_id == usuario.id, Inscripcion.envio_direccion.is_not(None))
        .order_by(Inscripcion.id.desc())
    ).scalars().first()
    if anterior is None:
        return {"envio_nombre": usuario.nombre}
    return {campo: getattr(anterior, campo) or "" for campo in CAMPOS}


def formulario_envio(pack, datos=None, errores=None):
    return render_template("envio.html", pack=pack, datos=datos or ultimo_envio(current_user),
                           errores=errores or [], campos=CAMPOS, provincias=PROVINCIAS)


@bp.get("/admin/envios")
@admin_required
def administrar():
    filas = db.session.execute(
        db.select(Inscripcion).where(Inscripcion.envio_direccion.is_not(None), Inscripcion.estado == "pagada")
        .order_by(Inscripcion.enviado_en.is_not(None), Inscripcion.pagado_en, Inscripcion.id)
    ).scalars().all()
    return render_template("admin/envios.html", envios=filas,
                           pendientes=sum(1 for f in filas if f.enviado_en is None))


@bp.post("/admin/envios/<int:inscripcion_id>/enviado")
@admin_required
def marcar_enviado(inscripcion_id):
    inscripcion = db.session.get(Inscripcion, inscripcion_id)
    if inscripcion is None or not inscripcion.envio_direccion:
        abort(404)
    inscripcion.enviado_en = None if inscripcion.enviado_en else ahora_argentina()
    db.session.commit()
    return redirect(url_for("envios.administrar"))
