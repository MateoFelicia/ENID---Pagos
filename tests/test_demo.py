"""Versión de prueba: cartel, sin indexar, opiniones y contenido de ejemplo."""
from conftest import ctx
from db import db
from models import Curso, FichaVenta, Inscripcion, Libro, Opinion, Pack, Usuario


def test_sin_demo_no_hay_cartel_ni_noindex(cliente):
    r = cliente.get("/")
    assert "VERSIÓN DE PRUEBA" not in r.get_data(as_text=True) and "X-Robots-Tag" not in r.headers


def test_con_demo_cartel_noindex_y_robots(app, cliente, monkeypatch):
    monkeypatch.setitem(app.config, "DEMO", True)
    r = cliente.get("/")
    html = r.get_data(as_text=True)
    assert "VERSIÓN DE PRUEBA" in html and "alumno@demo.enid" in html and 'content="noindex, nofollow"' in html
    assert r.headers["X-Robots-Tag"] == "noindex, nofollow"
    assert cliente.get("/robots.txt").get_data(as_text=True) == "User-agent: *\nDisallow: /\n"


def test_opinion_se_guarda_y_la_ve_el_admin(cliente, cliente_admin):
    r = cliente.post("/opinion", data={"texto": "Muy clara la página del curso", "puntaje": "5",
                                       "nombre": "Colega", "pagina": "/cursos/2"})
    assert r.status_code == 302
    with ctx():
        o = db.session.query(Opinion).one()
        assert (o.puntaje, o.pagina) == (5, "/cursos/2")
    assert "Muy clara la página del curso" in cliente_admin.get("/admin/opiniones").get_data(as_text=True)
    cliente.post("/opinion", data={"texto": ""})
    with ctx():
        assert db.session.query(Opinion).count() == 1


def test_cargar_demo_es_idempotente_y_crea_todo(app, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "Mateo@Test.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "password123")
    runner = app.test_cli_runner()
    assert "cargado" in runner.invoke(args=["demo", "cargar"]).output
    assert "ya estaba" in runner.invoke(args=["demo", "cargar"]).output
    with ctx():
        vivos = db.session.query(Curso).filter_by(modalidad="vivo").all()
        assert len(vivos) == 8 and {float(c.precio) for c in vivos} == {100000.0}
        assert db.session.query(Curso).filter_by(modalidad="capsula").count() == 3
        assert sorted(float(p.precio) for p in db.session.query(Pack)) == [350000.0, 350000.0, 500000.0]
        assert db.session.query(FichaVenta).filter(FichaVenta.muestra_id.isnot(None)).count() == 8
        assert db.session.query(Libro).filter_by(del_entrenador=True).count() == 2
        assert db.session.query(Usuario).filter_by(email="mateo@test.com").one().es_admin
        alumno = db.session.query(Usuario).filter_by(email="alumno@demo.enid").one()
        assert alumno.verificar_password("demo1234")
        assert db.session.query(Inscripcion).filter_by(usuario_id=alumno.id).one().tiene_acceso()


def test_paginas_con_contenido_de_ejemplo(app, cliente):
    app.test_cli_runner().invoke(args=["demo", "cargar"])
    for url in ("/", "/cursos/2", "/pack/1", "/cursos/9"):
        assert cliente.get(url).status_code == 200, url
    assert "Los 5 acuerdos de la identidad ofensiva" in cliente.get("/cursos/2").get_data(as_text=True)
