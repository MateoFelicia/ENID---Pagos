"""Versión de prueba para mostrar ENID a colegas.

Con DEMO=1: cartel «Versión de prueba» arriba de todo, la web no se indexa en Google,
y hay un formulario corto de opiniones. `flask cargar-demo` llena la base con contenido
de ejemplo (8 módulos con temario, cápsulas, packs, libros, un PDF gratis y un alumno
de prueba). Todo lo de ejemplo se puede editar o borrar desde el panel.
"""
import os
from datetime import datetime
from decimal import Decimal
from io import BytesIO

import click
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from PIL import Image, ImageDraw, ImageFont

from db import db
from extensions import limiter
from models import (
    Archivo, Clase, Curso, FichaVenta, Imagen, Inscripcion, Libro, Modulo, Opinion, Pack, Usuario,
)
from utils import admin_required

bp = Blueprint("demo", __name__)

ALUMNO_EMAIL = "alumno@demo.enid"
ALUMNO_PASSWORD = "demo1234"


def activo():
    return bool(current_app.config.get("DEMO"))


@bp.app_context_processor
def inyectar_demo():
    return {"modo_demo": activo(), "demo_alumno": (ALUMNO_EMAIL, ALUMNO_PASSWORD)}


@bp.after_app_request
def no_indexar(respuesta):
    if activo():
        respuesta.headers["X-Robots-Tag"] = "noindex, nofollow"
    return respuesta


# ---------------------------------------------------------------- opiniones

@bp.route("/opinion", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def opinion():
    if request.method == "POST":
        texto = (request.form.get("texto") or "").strip()[:3000]
        if len(texto) < 3:
            flash("Contanos qué te pareció (aunque sea una línea).", "warning")
            return redirect(url_for("demo.opinion"))
        try:
            puntaje = int(request.form.get("puntaje") or 0)
        except ValueError:
            puntaje = 0
        db.session.add(Opinion(
            nombre=(request.form.get("nombre") or "").strip()[:120] or None,
            contacto=(request.form.get("contacto") or "").strip()[:120] or None,
            puntaje=puntaje if 1 <= puntaje <= 5 else None,
            texto=texto,
            pagina=(request.form.get("pagina") or "").strip()[:200] or None,
        ))
        db.session.commit()
        flash("¡Gracias! Tu opinión nos ayuda a mejorar ENID.", "success")
        return redirect(url_for("inicio"))
    return render_template("demo/opinion.html", pagina=request.args.get("desde", "")[:200])


@bp.get("/admin/opiniones")
@admin_required
def opiniones():
    filas = db.session.execute(db.select(Opinion).order_by(Opinion.creado_en.desc(), Opinion.id.desc())).scalars().all()
    return render_template("demo/opiniones.html", opiniones=filas)


# ---------------------------------------------------------------- contenido de ejemplo

MODULOS = [
    ("Modelo de juego", "Construí la identidad de tu equipo y sus principios.",
     ["Qué es un modelo de juego", "Los cuatro momentos del juego", "Principios, subprincipios y sub-subprincipios",
      "Del modelo a la sesión de entrenamiento"]),
    ("Juego de superioridades", "Cómo generar y aprovechar ventajas numéricas, posicionales y cualitativas.", None),
    ("Salida de balón", "Salir jugando desde el arco con criterio.",
     ["Estructuras de salida: 3+1, 4+2, 2+3", "Atraer la presión para superarla", "El arquero como jugador de campo",
      "Plan B: salida directa y segunda jugada"]),
    ("Presión y recuperación", "Bloques, alturas y disparadores de presión.",
     ["Bloque alto, medio y bajo", "Disparadores: cuándo saltar", "Orientar la presión hacia afuera",
      "Tareas para entrenar la presión tras pérdida"]),
    ("Transiciones", "Los segundos que deciden partidos.",
     ["Transición ataque-defensa", "Transición defensa-ataque", "Vigilancias y coberturas", "Contraataque y ataque rápido"]),
    ("Táctica fija", "Pelota parada ofensiva y defensiva.",
     ["Córners ofensivos", "Defensa zonal, individual y mixta", "Tiros libres indirectos", "Laterales en campo rival"]),
    ("Diseño de tareas", "Tareas que trasladan tu modelo a la cancha.",
     ["Objetivos de la tarea", "Espacio, número y reglas", "Juegos reducidos y de posición", "Progresiones y variantes"]),
    ("Planificación de la temporada", "Microciclo, cargas y periodización táctica.",
     ["La temporada en bloques", "El microciclo semanal", "Cargas y recuperación", "Evaluar y ajustar el plan"]),
]

SUPERIORIDADES = {
    "Superioridad numérica": ["El 3 contra 2 en salida", "Atraer para liberar", "El tercer hombre"],
    "Superioridad posicional": ["Ocupar los intervalos", "Juego de posición: ideas de Guardiola", "Amplitud y profundidad"],
    "Superioridad cualitativa": ["Aislar al mejor en el 1 contra 1", "Cambios de orientación", "Armar tu plan de partido"],
}

CAPSULAS = [
    ("Rondos con sentido", "Del rondo de calentamiento al rondo con objetivo táctico.", 35000,
     ["Rondos de conservación", "Rondos con transición", "Rondos orientados al modelo"]),
    ("Análisis de video para DTs", "Cortá, marcá y mostrale a tu equipo lo que importa.", 35000,
     ["Qué grabar y desde dónde", "Cortar y etiquetar jugadas", "La charla de video con el plantel"]),
    ("Charla técnica de 10 minutos", "Cómo preparar la charla previa al partido.", 25000,
     ["Una idea por partido", "Pizarra y video", "Errores comunes"]),
]

DIRIGIDO = ("Entrenadores de fútbol infantil, juvenil y mayor, ayudantes de campo y aspirantes a DT "
            "que quieren darle una idea clara a su equipo.")


def _fuente(tam):
    for ruta in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(ruta, tam)
        except OSError:
            continue
    return ImageFont.load_default()


def pdf_muestra(titulo, paginas=15):
    """PDF de ejemplo con N páginas numeradas (en la versión real se sube el de la clase)."""
    hojas = []
    for n in range(1, paginas + 1):
        hoja = Image.new("RGB", (1240, 1754), "white")
        d = ImageDraw.Draw(hoja)
        d.rectangle((0, 0, 1240, 140), fill=(10, 10, 10))
        d.text((80, 45), "ENID · Capacitación para entrenadores", font=_fuente(40), fill="white")
        d.text((80, 260), titulo, font=_fuente(60), fill=(217, 4, 41))
        d.text((80, 360), f"Página {n} de {paginas} · muestra gratis", font=_fuente(36), fill=(60, 60, 60))
        for i in range(12):
            d.rectangle((80, 480 + i * 80, 1160 - (i % 3) * 180, 505 + i * 80), fill=(230, 230, 230))
        d.text((80, 1650), "Versión de prueba: contenido de ejemplo", font=_fuente(28), fill=(150, 150, 150))
        hojas.append(hoja)
    salida = BytesIO()
    hojas[0].save(salida, format="PDF", save_all=True, append_images=hojas[1:], resolution=150)
    return salida.getvalue()


def _tapas_libros():
    """Recorta las dos tapas de la imagen promocional de los libros."""
    ruta = os.path.join(current_app.static_folder, "img", "libros-leonardo-felicia.jpg")
    imagen = Image.open(ruta).convert("RGB")
    ancho, alto = imagen.size
    cajas = [(0.05, 0.39, 0.49, 0.875), (0.51, 0.39, 0.95, 0.875)]
    tapas = []
    for x0, y0, x1, y1 in cajas:
        tapa = imagen.crop((int(x0 * ancho), int(y0 * alto), int(x1 * ancho), int(y1 * alto)))
        salida = BytesIO()
        tapa.save(salida, format="JPEG", quality=85)
        tapas.append(Imagen(nombre="tapa.jpg", mimetype="image/jpeg", datos=salida.getvalue(),
                            ancho=tapa.width, alto=tapa.height))
    return tapas


def cargar_contenido():
    """Carga el contenido de ejemplo una sola vez. Devuelve False si ya estaba."""
    if db.session.execute(db.select(Curso).where(Curso.nombre == MODULOS[0][0])).scalar_one_or_none():
        return False

    profe = db.session.execute(db.select(Usuario).where(Usuario.email == "leonardo@demo.enid")).scalar_one_or_none()
    if profe is None:
        profe = Usuario(nombre="Leonardo Felicia", email="leonardo@demo.enid", es_profesor=True,
                        titulo_profesional="Director de ENID · Autor de «Equipos con identidad»",
                        bio="Entrenador y formador de entrenadores. Autor de «Equipos con identidad» "
                            "y «Juego de superioridades».")
        profe.establecer_password(os.urandom(16).hex())
        db.session.add(profe)

    modulos = []
    for numero, (nombre, descripcion, clases) in enumerate(MODULOS, 1):
        curso = Curso(nombre=nombre, descripcion=descripcion, precio=Decimal("100000"), modalidad="vivo",
                      numero=numero, fecha=datetime(2027, 2 + numero, 4, 19))
        curso.profesores = [profe]
        db.session.add(curso)
        db.session.flush()
        if clases:
            for orden, titulo in enumerate(clases, 1):
                db.session.add(Clase(curso_id=curso.id, titulo=titulo, orden=orden))
        else:
            for k, (titulo_modulo, titulos) in enumerate(SUPERIORIDADES.items(), 1):
                modulo = Modulo(curso_id=curso.id, titulo=titulo_modulo, orden=k)
                db.session.add(modulo)
                db.session.flush()
                for j, titulo in enumerate(titulos, 1):
                    db.session.add(Clase(curso_id=curso.id, modulo_id=modulo.id, titulo=titulo, orden=k * 10 + j))
        objetivos = (clases or [c for lista in SUPERIORIDADES.values() for c in lista][:6])
        db.session.add(FichaVenta(
            curso=curso, dirigido_a=DIRIGIDO, certificado=True,
            presentacion=f"{descripcion}\nTeoría aplicada, ejemplos de partido y tareas listas para tu próximo "
                         "entrenamiento. (Contenido de ejemplo: el temario real se carga desde el panel.)",
            objetivos="\n".join(f"Dominar: {o.lower()}" for o in objetivos),
            muestra=Archivo(nombre="clase-1-muestra.pdf", datos=pdf_muestra(f"{nombre} · Clase 1"), paginas=15),
            muestra_titulo="Clase 1 en PDF",
        ))
        modulos.append(curso)

    for nombre, descripcion, precio, clases in CAPSULAS:
        curso = Curso(nombre=nombre, descripcion=descripcion, precio=Decimal(precio), modalidad="capsula")
        curso.profesores = [profe]
        db.session.add(curso)
        db.session.flush()
        for orden, titulo in enumerate(clases, 1):
            db.session.add(Clase(curso_id=curso.id, titulo=titulo, orden=orden))
        db.session.add(FichaVenta(curso=curso, dirigido_a=DIRIGIDO, objetivos="\n".join(clases)))

    completo = Pack(nombre="Programa completo", descripcion="Los 8 módulos en vivo, de marzo a octubre.",
                    precio=Decimal("500000"), publicada=True, orden=1, cursos=modulos,
                    acceso_hasta=datetime(2027, 12, 31, 23, 59))
    db.session.add(completo)
    for orden, (nombre, desde) in enumerate([("Bimestre 1", 0), ("Bimestre 2", 4)], 2):
        db.session.add(Pack(nombre=nombre, descripcion=f"Módulos {desde + 1} al {desde + 4}.",
                            precio=Decimal("300000"), publicada=True, orden=orden,
                            cursos=modulos[desde:desde + 4], acceso_hasta=datetime(2027, 12, 31, 23, 59)))
    db.session.add(FichaVenta(pack=completo, dirigido_a=DIRIGIDO, certificado=True,
                              presentacion="El programa completo de ENID: ocho módulos en vivo, uno por mes, "
                                           "del modelo de juego a la planificación de la temporada."))

    tapas = _tapas_libros()
    db.session.add_all(tapas)
    db.session.flush()
    db.session.add_all([
        Libro(titulo="Equipos con identidad", autor="Leonardo Felicia", tema="Táctica",
              descripcion="Principios del juego y su aplicación práctica.", del_entrenador=True, orden=1,
              url="https://listado.mercadolibre.com.ar/equipos-con-identidad-leonardo-felicia", imagen_id=tapas[0].id),
        Libro(titulo="Juego de superioridades", autor="Leonardo Felicia", tema="Táctica",
              descripcion="¿Cómo lo logra Guardiola?", del_entrenador=True, orden=2,
              url="https://listado.mercadolibre.com.ar/juego-de-superioridades-leonardo-felicia", imagen_id=tapas[1].id),
    ])

    alumno = db.session.execute(db.select(Usuario).where(Usuario.email == ALUMNO_EMAIL)).scalar_one_or_none()
    if alumno is None:
        alumno = Usuario(nombre="Alumno de prueba", email=ALUMNO_EMAIL)
        alumno.establecer_password(ALUMNO_PASSWORD)
        db.session.add(alumno)
        db.session.flush()
    db.session.add(Inscripcion(pack=completo, usuario_id=alumno.id, alumno_nombre=alumno.nombre,
                               monto=Decimal("0"), estado="pagada", origen="manual", medio="otro",
                               nota="Alumno de la versión de prueba"))
    db.session.commit()
    return True


def _crear_admin_desde_entorno():
    email = (os.getenv("ADMIN_EMAIL") or "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD") or ""
    if not email or len(password) < 8:
        return None
    usuario = db.session.execute(db.select(Usuario).where(db.func.lower(Usuario.email) == email)).scalar_one_or_none()
    if usuario is None:
        usuario = Usuario(nombre=os.getenv("ADMIN_NOMBRE", "Administrador"), email=email)
        usuario.establecer_password(password)
        db.session.add(usuario)
    usuario.es_admin = True
    db.session.commit()
    return email


@bp.cli.command("cargar")
def cargar_demo():
    """Carga el contenido de ejemplo (una sola vez) y crea el admin de ADMIN_EMAIL/ADMIN_PASSWORD."""
    click.echo("Contenido de ejemplo cargado." if cargar_contenido() else "El contenido de ejemplo ya estaba.")
    email = _crear_admin_desde_entorno()
    if email:
        click.echo(f"Administrador listo: {email}")
    click.echo(f"Alumno de prueba: {ALUMNO_EMAIL} / {ALUMNO_PASSWORD}")
