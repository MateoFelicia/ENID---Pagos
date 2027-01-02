"""«Nuestra última adición»: material pregrabado destacado en la portada, oculto hasta publicarlo."""
from conftest import crear_usuario, ctx
from db import db
from models import Curso, Inscripcion, Usuario

CAJA = 'id="adicion"'


def _material(**kw):
    with ctx():
        c = Curso(**{"nombre": "Metodología de entrenamiento", "precio": 50000, "modalidad": "capsula",
                     "destacada": True, "publicada": False, **kw})
        db.session.add(c)
        db.session.commit()
        return c.id


def test_borrador_solo_lo_ve_el_admin(app, cliente_admin):
    client, cid = app.test_client(), _material()
    for ruta in ("/", "/?vista=adicion"):
        html = client.get(ruta).get_data(as_text=True)
        assert CAJA not in html and "Metodología de entrenamiento" not in html
    assert client.get(f"/cursos/{cid}").status_code == 404
    assert CAJA not in cliente_admin.get("/").get_data(as_text=True)
    previa = cliente_admin.get("/?vista=adicion").get_data(as_text=True)
    assert CAJA in previa and "Vista previa" in previa


def test_borrador_no_se_puede_comprar(cliente_alumno, mp):
    cid = _material()
    cliente_alumno.post(f"/comprar/{cid}")
    with ctx():
        assert db.session.query(Inscripcion).count() == 0


def test_publicada_sale_una_sola_vez_y_con_su_ficha(app):
    client, cid = app.test_client(), _material(publicada=True)
    html = client.get("/").get_data(as_text=True)
    assert html.count(CAJA) == 1 and "Vista previa" not in html
    assert html.count("Metodología de entrenamiento") == 2  # el botón de arriba y el bloque; no en las cápsulas
    assert "MATERIAL · VIDEOS Y PDF" in client.get(f"/cursos/{cid}").get_data(as_text=True)


def test_la_casilla_se_guarda_solo_en_capsulas(cliente_admin):
    datos = {"nombre": "Material", "precio": "50000", "destacada": "y", "activo": "y"}
    cliente_admin.post("/admin/cursos/nuevo", data={**datos, "modalidad": "capsula"})
    cliente_admin.post("/admin/cursos/nuevo", data={**datos, "nombre": "En vivo", "modalidad": "vivo"})
    with ctx():
        assert {c.nombre: c.destacada for c in db.session.query(Curso)} == {"Material": True, "En vivo": False}


def test_la_ficha_del_material_no_promete_clases_en_vivo(app):
    cid = _material(publicada=True)
    html = app.test_client().get(f"/cursos/{cid}").get_data(as_text=True)
    assert "COMPRAR EL MATERIAL" in html
    assert "Con el profe en vivo" not in html and "INSCRIBIRME AHORA" not in html


def test_el_borrador_no_se_filtra_en_la_pagina_de_profes(app):
    cid = _material()
    with ctx():
        profe = db.session.get(Usuario, crear_usuario("Leo", "leo@enid.com"))
        profe.es_profesor = True
        profe.cursos_dictados = [db.session.get(Curso, cid)]
        db.session.commit()
    html = app.test_client().get("/profesores").get_data(as_text=True)
    assert "Leo" in html and "Metodología de entrenamiento" not in html
