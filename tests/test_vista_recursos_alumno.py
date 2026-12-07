"""Vista de recursos protegidos y capítulos para alumnos con acceso."""
from conftest import ctx
from db import db
from models import CapituloVideo, Clase, Curso, Inscripcion, Recurso, Usuario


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
        video = Recurso(clase=clase, tipo="video", titulo="Táctica", orden=1,
                        url="https://youtu.be/dQw4w9WgXcQ")
        video.capitulos = [
            CapituloVideo(titulo="Presión", segundos=85, orden=1),
            CapituloVideo(titulo="Salida", segundos=220, orden=2),
        ]
        db.session.add(video)
        db.session.add(Recurso(clase=clase, tipo="texto", titulo="Apunte", texto="Leé la consigna.", orden=2))
        db.session.commit()
        clase_id, video_id, capitulo_id = clase.id, video.id, video.capitulos[0].id
    dar_acceso("ana@correo.com", curso)

    respuesta = cliente_alumno.get(
        f"/curso/{curso}/clase/{clase_id}?recurso={video_id}&capitulo={capitulo_id}"
    )
    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert "Presión" in html and "Apunte" in html
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ?start=85" in html, [line.strip() for line in html.splitlines() if "iframe" in line]
    assert "01:25" in html


def test_alumno_descarga_archivo_solo_con_acceso(app, cliente_alumno, curso):
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()
        archivo = Recurso(clase=clase, tipo="archivo", titulo="Guía", orden=1,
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
