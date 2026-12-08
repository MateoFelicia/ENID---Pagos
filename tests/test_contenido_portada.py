"""Contenido de la portada administrado desde la web."""
from contenido_web import CONTENIDO_INICIAL
from conftest import ctx
from db import db
from models import ContenidoSitio


def test_admin_puede_actualizar_un_titulo_y_verlo_en_la_portada(cliente_admin, cliente):
    datos = dict(CONTENIDO_INICIAL["inicio"])
    datos["titulo_linea1"] = "FORMÁ TU EQUIPO DESDE HOY."
    respuesta = cliente_admin.post("/admin/sitio/textos", data={"seccion": "inicio", **datos}, follow_redirects=True)
    assert "Guardado ✓" in respuesta.get_data(as_text=True)
    portada = cliente.get("/").get_data(as_text=True)
    assert "FORMÁ TU EQUIPO DESDE HOY." in portada
    assert "CRECÉ EN EL JUEGO." not in portada
    with ctx():
        fila = db.session.execute(db.select(ContenidoSitio).where(
            ContenidoSitio.seccion == "inicio", ContenidoSitio.clave == "titulo_linea1"
        )).scalar_one()
        assert fila.valor == "FORMÁ TU EQUIPO DESDE HOY."


def test_panel_de_textos_muestra_valores_originales_y_rechaza_alumnos(cliente_admin, cliente_alumno):
    admin = cliente_admin.get("/admin/sitio/textos").get_data(as_text=True)
    assert "Textos de la página principal" in admin
    assert "CRECÉ EN EL JUEGO." in admin
    assert "Vista previa" in admin
    assert cliente_alumno.get("/admin/sitio/textos").status_code == 403


def test_texto_excesivo_no_se_guarda(cliente_admin, cliente):
    datos = dict(CONTENIDO_INICIAL["inicio"])
    datos["descripcion"] = "x" * 301
    respuesta = cliente_admin.post("/admin/sitio/textos", data={"seccion": "inicio", **datos}, follow_redirects=True)
    assert "usá hasta 300 caracteres" in respuesta.get_data(as_text=True)
    assert "Cursos y capacitaciones para entrenadores" in cliente.get("/").get_data(as_text=True)
