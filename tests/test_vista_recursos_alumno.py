"""Vista de recursos protegidos y capÃ­tulos para alumnos con acceso."""
from conftest import ctx
from db import db
from models import CapituloVideo, Clase, Curso, Imagen, Inscripcion, Recurso, Usuario


def dar_acceso(email, curso_id):
    with ctx():
        usuario = db.session.execute(db.select(Usuario).where(Usuario.email == email)).scalar_one()
        curso = db.session.get(Curso, curso_id)
        db.session.add(Inscripcion(
            usuario_id=usuario.id, curso_id=curso.id, alumno_nombre=usuario.nombre,
            monto=curso.precio, estado="pagada", origen="manual", medio="beca",
        ))
        db.session.commit()


def test_alumno_ve_recursos_y_los_capitulos_saltan_al_minuto(app, cliente_alumno, curso):
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()
        video = Recurso(clase=clase, tipo="video", titulo="TÃ¡ctica", orden=1,
                        url="https://youtu.be/dQw4w9WgXcQ")
        video.capitulos = [
            CapituloVideo(titulo="PresiÃ³n", segundos=85, orden=1),
            CapituloVideo(titulo="Salida", segundos=220, orden=2),
        ]
        db.session.add(video)
        db.session.add(Recurso(clase=clase, tipo="texto", titulo="Apunte", texto="LeÃ© la consigna.", orden=2))
        db.session.commit()
        clase_id, video_id, capitulo_id = clase.id, video.id, video.capitulos[0].id
    dar_acceso("ana@correo.com", curso)

    respuesta = cliente_alumno.get(
        f"/curso/{curso}/clase/{clase_id}?recurso={video_id}&capitulo={capitulo_id}"
    )
    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert "PresiÃ³n" in html and "Apunte" in html
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ?start=85" in html, [line.strip() for line in html.splitlines() if "iframe" in line]
    assert "01:25" in html


def test_alumno_descarga_archivo_solo_con_acceso(app, cliente_alumno, curso):
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()
        archivo = Recurso(clase=clase, tipo="archivo", titulo="GuÃ­a", orden=1,
                          archivo_nombre="guia.pdf", archivo_mimetype="application/pdf",
                          archivo_datos=b"contenido de prueba")
        db.session.add(archivo)
        db.session.commit()
        recurso_id, clase_id = archivo.id, clase.id

    assert cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/archivo").status_code == 403
    dar_acceso("ana@correo.com", curso)
    respuesta = cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/archivo")
    assert respuesta.status_code == 200
    assert respuesta.data == b"contenido de prueba"
    assert "attachment" in respuesta.headers["Content-Disposition"]
    assert cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id + 1}/archivo").status_code == 404


def test_foto_de_recurso_solo_se_sirve_por_ruta_protegida(app, cliente_alumno, curso):
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()
        imagen = Imagen(nombre="recurso.png", mimetype="image/png", datos=b"foto")
        recurso = Recurso(clase=clase, tipo="foto", titulo="Foto", orden=1, imagen=imagen)
        db.session.add(recurso)
        db.session.commit()
        imagen_id, recurso_id = imagen.id, recurso.id

    assert cliente_alumno.get(f"/media/{imagen_id}").status_code == 404
    assert cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/imagen").status_code == 403

    dar_acceso("ana@correo.com", curso)
    respuesta = cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/imagen")
    assert respuesta.status_code == 200
    assert respuesta.data == b"foto"


def test_media_sigue_sirviendo_imagenes_no_asociadas_a_recursos(cliente_alumno):
    with ctx():
        imagen = Imagen(nombre="sitio.png", mimetype="image/png", datos=b"foto del sitio")
        db.session.add(imagen)
        db.session.commit()
        imagen_id = imagen.id

    respuesta = cliente_alumno.get(f"/media/{imagen_id}")
    assert respuesta.status_code == 200
    assert respuesta.data == b"foto del sitio"


def test_borrador_no_aparece_en_portada_ni_se_abre_por_url(app, cliente_alumno, curso):
    with ctx():
        db.session.get(Curso, curso).publicada = False
        clase_id = db.session.execute(db.select(Clase.id).where(Clase.curso_id == curso).order_by(Clase.id)).scalars().first()
        db.session.commit()
    dar_acceso("ana@correo.com", curso)

    assert f"/curso/{curso}" not in app.test_client().get("/").get_data(as_text=True)
    assert cliente_alumno.get(f"/curso/{curso}").status_code == 404
    assert cliente_alumno.get(f"/curso/{curso}/clase/{clase_id}").status_code == 404
    assert cliente_alumno.post(f"/comprar/{curso}").status_code == 404
    assert "Curso Pro" not in cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
