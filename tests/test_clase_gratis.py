from conftest import ctx
from db import db
from models import Clase, Curso, Parte, Recurso, Usuario
from utils import acceso_a_clase


def crear_clase(curso_publicado=True, gratis=True, publicada=True):
    with ctx():
        curso = Curso(nombre="Curso pagado privado", precio=12000, publicada=curso_publicado)
        db.session.add(curso)
        db.session.flush()
        clase = Clase(curso_id=curso.id, titulo="Clase de prueba gratis", descripcion="Descripción abierta",
                      gratis=gratis, publicada=publicada, orden=1)
        db.session.add(clase)
        db.session.flush()
        db.session.add(Parte(clase_id=clase.id, titulo="Video abierto", orden=1,
                             video_url="https://youtu.be/dQw4w9WgXcQ"))
        db.session.add(Recurso(clase_id=clase.id, tipo="archivo", titulo="Archivo privado",
                               archivo_nombre="secreto.pdf", archivo_datos=b"privado"))
        db.session.add(Clase(curso_id=curso.id, titulo="Clase paga secreta", descripcion="Contenido pago",
                             gratis=False, publicada=True, orden=2))
        db.session.commit()
        return curso.id, clase.id


def test_clase_gratis_publica_sin_login_muestra_partes_y_no_filtra_recursos(cliente):
    _, clase_id = crear_clase()

    response = cliente.get("/clase-gratis")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Clase de prueba gratis" in html
    assert "Descripción abierta" in html
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ" in html
    assert "¿Te gustó? Inscribite" in html
    assert "Archivo privado" not in html
    assert "secreto.pdf" not in html
    assert "Clase paga secreta" not in html
    assert "Contenido pago" not in html
    assert cliente.get(f"/clase-gratis/{clase_id}").status_code == 200


def test_clase_gratis_da_404_si_no_es_gratis_o_no_esta_publicada(cliente):
    _, clase_no_gratis = crear_clase(gratis=False)
    _, clase_oculta = crear_clase(gratis=True, publicada=False)
    _, curso_oculto_clase = crear_clase(curso_publicado=False)

    assert cliente.get("/clase-gratis").status_code == 404
    assert cliente.get(f"/clase-gratis/{clase_no_gratis}").status_code == 404
    assert cliente.get(f"/clase-gratis/{clase_oculta}").status_code == 404
    assert cliente.get(f"/clase-gratis/{curso_oculto_clase}").status_code == 404


def test_acceso_a_clase_reconoce_clase_gratis_publicada(cliente_alumno):
    curso_id, clase_id = crear_clase()
    with ctx():
        alumno = db.session.execute(
            db.select(Usuario).where(Usuario.email == "ana@correo.com")
        ).scalar_one()
        clase = db.session.get(Clase, clase_id)
        assert acceso_a_clase(alumno, clase) == (True, "gratis", None)

    assert cliente_alumno.get(f"/curso/{curso_id}/clase/{clase_id}").status_code == 200
