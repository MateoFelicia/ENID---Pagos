"""Panel de administración: rutas, roles y publicación de cursos."""
from conftest import crear_usuario, ctx
from db import db
from models import Curso, Usuario


def id_de(email):
    with ctx():
        return db.session.execute(db.select(Usuario).where(Usuario.email == email)).scalar_one().id


def test_panel_admin_y_rutas_de_gestion_existen(cliente_admin, cliente_alumno):
    assert cliente_admin.get("/admin").status_code == 200
    assert cliente_admin.get("/admin/cursos").status_code == 200
    assert cliente_admin.get("/admin/usuarios").status_code == 200
    assert cliente_alumno.get("/admin").status_code == 403


def test_admin_cambia_roles_sin_poder_quitarse_el_ultimo_acceso(cliente_admin):
    uid = crear_usuario("Ana", "ana@correo.com")
    respuesta = cliente_admin.post(f"/admin/usuarios/{uid}/rol", data={"rol": "profe"})
    assert respuesta.status_code == 302
    with ctx():
        ana = db.session.get(Usuario, uid)
        assert ana.es_profesor and not ana.es_admin

    respuesta = cliente_admin.post(f"/admin/usuarios/{uid}/rol", data={"rol": "admin"})
    assert respuesta.status_code == 302
    with ctx():
        ana = db.session.get(Usuario, uid)
        assert ana.es_admin and not ana.es_profesor

    uid_dueno = id_de("dueno@enid.com")
    respuesta = cliente_admin.post(f"/admin/usuarios/{uid_dueno}/rol", data={"rol": "alumno"}, follow_redirects=True)
    assert "No podés cambiar tu propio rol" in respuesta.get_data(as_text=True)
    with ctx():
        assert db.session.get(Usuario, uid_dueno).es_admin


def test_nuevo_curso_empieza_en_borrador_y_admin_puede_publicarlo(cliente_admin):
    cliente_admin.post("/admin/cursos/nuevo", data={
        "nombre": "Nuevo curso", "descripcion": "Prueba", "precio": "1000", "activo": "y",
    })
    with ctx():
        curso = db.session.execute(db.select(Curso).where(Curso.nombre == "Nuevo curso")).scalar_one()
        cid = curso.id
        assert not curso.publicada
    cliente_admin.post(f"/admin/cursos/{cid}/editar", data={
        "nombre": "Nuevo curso", "descripcion": "Prueba", "precio": "1000", "activo": "y", "publicada": "y",
    })
    with ctx():
        assert db.session.get(Curso, cid).publicada
