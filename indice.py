"""Índice interactivo de un curso: el alumno toca un tema («Estructura») y ve todo lo que
hay sobre ese tema, en cualquier PDF o video, y cada entrada lo lleva a la página o al minuto.

El profe lo escribe en el editor, una línea por entrada:
    Estructura | 12                      página 12 del PDF
    Estructura | Bloque medio | 01:25    minuto del video, con una aclaración
    Estructura                           desde el principio
"""
import re
from types import SimpleNamespace

from flask import Blueprint, abort, redirect, render_template, url_for
from flask_login import current_user, login_required

from db import db
from models import Curso, EntradaTema
from utils import acceso_a_clase, puede_editar_curso, tiene_acceso_curso

bp = Blueprint("indice", __name__)


def entradas_desde_texto(texto, tipo):
    """Convierte las líneas del editor en entradas; devuelve también los errores."""
    entradas, errores = [], []
    for numero, fila in enumerate((texto or "").splitlines(), 1):
        if not fila.strip():
            continue
        trozos = [t.strip() for t in fila.split("|")]
        desde, lugar = 0, trozos[-1]
        if len(trozos) > 1:
            minuto = re.fullmatch(r"(\d{1,4}):([0-5]\d)", lugar)
            if tipo == "pdf" and re.fullmatch(r"\d{1,4}", lugar) and int(lugar):
                desde = int(lugar)
                trozos.pop()
            elif tipo == "video" and minuto:
                desde = int(minuto.group(1)) * 60 + int(minuto.group(2))
                trozos.pop()
            elif tipo in {"pdf", "video"} and (len(trozos) > 2 or re.fullmatch(r"[\d:.\s-]*", lugar)):
                ejemplo = "Estructura | 12" if tipo == "pdf" else "Estructura | 01:25"
                errores.append(f"Índice, línea {numero}: al final va {'la página' if tipo == 'pdf' else 'el minuto'}, por ejemplo «{ejemplo}».")
                continue
        if not trozos[0] or len(trozos) > 2 or len(trozos[0]) > 80 or len(trozos[-1]) > 160:
            errores.append(f"Índice, línea {numero}: usá «Tema | aclaración | lugar». La aclaración y el lugar son opcionales.")
            continue
        entradas.append({"tema": trozos[0], "detalle": (trozos[1] or None) if len(trozos) == 2 else None, "desde": desde})
    return entradas, errores


def _lugar(entrada):
    if not entrada.desde:
        return None
    if entrada.recurso.tipo == "pdf":
        return str(entrada.desde)
    return f"{entrada.desde // 60:02d}:{entrada.desde % 60:02d}"


def texto_de(recurso):
    return "\n".join(" | ".join(x for x in (e.tema, e.detalle, _lugar(e)) if x) for e in recurso.entradas)


def guardar(recurso, entradas):
    recurso.entradas.clear()
    recurso.entradas.extend(EntradaTema(orden=n, **e) for n, e in enumerate(entradas, 1))


def temas_de(curso, clases):
    """Temas en el orden en que aparecen, juntando las entradas de todos los recursos."""
    temas = {}
    for clase in clases:
        for recurso in clase.recursos:
            for entrada in recurso.entradas:
                clave = " ".join(entrada.tema.split()).casefold()
                tema = temas.setdefault(clave, SimpleNamespace(nombre=entrada.tema, entradas=[]))
                lugar = _lugar(entrada)
                tema.entradas.append(SimpleNamespace(
                    titulo=entrada.detalle or recurso.titulo,
                    recurso=recurso, clase=clase,
                    lugar=(f"Página {lugar}" if recurso.tipo == "pdf" else f"Minuto {lugar}") if lugar else None,
                    url=url_for("aula.ver_clase", curso_id=curso.id, clase_id=clase.id, recurso=recurso.id,
                                desde=entrada.desde or None),
                ))
    return list(temas.values())


@bp.get("/curso/<int:curso_id>/indice")
@login_required
def ver(curso_id):
    curso = db.session.get(Curso, curso_id)
    editor = curso is not None and puede_editar_curso(current_user, curso)
    if curso is None or (not curso.publicada and not editor):
        abort(404)
    if not tiene_acceso_curso(current_user, curso):
        abort(403)
    clases = [c for c in curso.clases if (c.publicada or editor) and acceso_a_clase(current_user, c)[0]]
    temas = temas_de(curso, clases)
    if not temas:
        return redirect(url_for("ver_curso", curso_id=curso.id))
    return render_template("indice.html", curso=curso, temas=temas)
