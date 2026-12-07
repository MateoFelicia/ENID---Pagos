"""Editor de cursos: recursos y permisos de profesores."""
from io import BytesIO

from conftest import ctx
from db import db
from models import CapituloVideo, Clase, Curso, Recurso, Usuario


def hacer_profe(app, curso_id, email="profe@enid.com"):
    with ctx():
        profe = db.session.execute(db.select(Usuario).where(Usuario.email == email)).scalar_one_or_none()
        if profe is None:
            profe = Usuario(nombre="Profe", email=email)
            profe.establecer_password("password123")
            db.session.add(profe)
        profe.es_profesor = True
        profe.cursos_dictados = [db.session.get(Curso, curso_id)]
        db.session.commit()
    cliente = app.test_client()
    cliente.post("/iniciar-sesion", data={"email": email, "password": "password123"})
    return cliente


def test_editor_se_abre_y_guarda_video_con_capitulos(app, cliente_admin, curso):
    profe = hacer_profe(app, curso)
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()

    pantalla = profe.get(f"/profe/cursos/{curso}/editor")
    assert pantalla.status_code == 200
    assert "Agregar recurso" in pantalla.get_data(as_text=True)

    respuesta = profe.post(f"/cursos/{curso}/clases/{clase.id}/recursos", data={
        "tipo": "video", "titulo": "Táctica", "url": "https://youtu.be/dQw4w9WgXcQ",
        "capitulos": "Presión | 01:25\nDefinición | 03:40",
    }, follow_redirects=True)
    assert "Guardado ✓" in respuesta.get_data(as_text=True)
    with ctx():
        video = db.session.execute(db.select(Recurso).where(Recurso.titulo == "Táctica")).scalar_one()
        assert [capitulo.segundos for capitulo in video.capitulos] == [85, 220]


def test_editor_rechaza_link_y_capitulo_con_formato_invalido(app, cliente_admin, curso):
    profe = hacer_profe(app, curso)
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()
    respuesta = profe.post(f"/cursos/{curso}/clases/{clase.id}/recursos", data={
        "tipo": "video", "titulo": "Video", "url": "https://sitio-invalido.test/video",
    }, follow_redirects=True)
    assert "Ese enlace no parece ser de YouTube, Vimeo o Google Drive" in respuesta.get_data(as_text=True)

    respuesta = profe.post(f"/cursos/{curso}/clases/{clase.id}/recursos", data={
        "tipo": "video", "titulo": "Video", "url": "https://youtu.be/dQw4w9WgXcQ",
        "capitulos": "Inicio | 1:90",
    }, follow_redirects=True)
    assert "usá Título | mm:ss" in respuesta.get_data(as_text=True)
    with ctx():
        assert db.session.execute(db.select(db.func.count(Recurso.id))).scalar_one() == 0


def test_editor_valida_imagen_en_el_servidor(app, cliente_admin, curso):
    profe = hacer_profe(app, curso)
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()
    respuesta = profe.post(f"/cursos/{curso}/clases/{clase.id}/recursos", data={
        "tipo": "foto", "titulo": "Foto de prueba", "foto": (BytesIO(b"no es una imagen"), "foto.jpg"),
    }, content_type="multipart/form-data", follow_redirects=True)
    assert "no es una imagen válida" in respuesta.get_data(as_text=True)
    with ctx():
        assert db.session.execute(db.select(db.func.count(Recurso.id))).scalar_one() == 0


def test_profe_no_puede_abrir_ni_modificar_curso_ajeno(app, cliente_admin, curso):
    profe = hacer_profe(app, curso)
    with ctx():
        ajeno = Curso(nombre="Ajeno", precio=5000, activo=True)
        db.session.add(ajeno)
        db.session.flush()
        clase = Clase(curso=ajeno, titulo="Clase ajena", orden=1)
        db.session.add(clase)
        db.session.commit()
        curso_ajeno, clase_ajena = ajeno.id, clase.id

    assert profe.get(f"/admin/cursos/{curso_ajeno}/editor").status_code == 403
    assert profe.post(f"/cursos/{curso_ajeno}/clases/{clase_ajena}/recursos", data={
        "tipo": "texto", "titulo": "Intruso", "texto": "No autorizado",
    }).status_code == 403
    with ctx():
        assert db.session.execute(db.select(db.func.count(Recurso.id))).scalar_one() == 0


def test_ordenar_clases_con_orden_duplicado(app, curso):
    profe = hacer_profe(app, curso)
    with ctx():
        clases = db.session.execute(
            db.select(Clase).where(Clase.curso_id == curso).order_by(Clase.id)
        ).scalars().all()
        clases[0].orden = clases[1].orden = 1
        primera_id, segunda_id = clases[0].id, clases[1].id
        db.session.commit()

    respuesta = profe.post(f"/cursos/{curso}/ordenar", data={
        "tipo": "clase", "id": segunda_id, "direccion": "arriba",
    })
    assert respuesta.status_code == 302
    with ctx():
        clases = db.session.execute(
            db.select(Clase).where(Clase.curso_id == curso).order_by(Clase.orden, Clase.id)
        ).scalars().all()
        assert [clase.id for clase in clases] == [segunda_id, primera_id]
        assert [clase.orden for clase in clases] == [1, 2]


def test_profe_no_puede_reordenar_curso_ajeno_y_id_ajeno_da_404(app, curso):
    profe = hacer_profe(app, curso)
    with ctx():
        ajeno = Curso(nombre="Ajeno", precio=5000, activo=True)
        db.session.add(ajeno)
        db.session.flush()
        clase_ajena = Clase(curso=ajeno, titulo="Clase ajena", orden=1)
        db.session.add(clase_ajena)
        db.session.commit()
        curso_ajeno_id, clase_ajena_id = ajeno.id, clase_ajena.id

    assert profe.post(f"/cursos/{curso_ajeno_id}/ordenar", data={
        "tipo": "clase", "id": clase_ajena_id, "direccion": "arriba",
    }).status_code == 403
    assert profe.post(f"/cursos/{curso}/ordenar", data={
        "tipo": "clase", "id": clase_ajena_id, "direccion": "arriba",
    }).status_code == 404
