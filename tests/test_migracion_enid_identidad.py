import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_migracion_actualiza_solo_los_textos_que_siguen_con_el_valor_anterior():
    ruta = Path(__file__).parents[1] / "migrations" / "versions" / "20261212_enid_identidad_clases_gratis.py"
    spec = importlib.util.spec_from_file_location("migracion_enid_identidad", ruta)
    migracion = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migracion)

    engine = sa.create_engine("sqlite://")
    with engine.begin() as conexion:
        conexion.execute(sa.text("CREATE TABLE cursos (id INTEGER PRIMARY KEY)"))
        conexion.execute(sa.text("CREATE TABLE clases (id INTEGER PRIMARY KEY)"))
        conexion.execute(sa.text("CREATE TABLE contenido_sitio (seccion TEXT, clave TEXT, valor TEXT)"))
        conexion.execute(sa.text("INSERT INTO contenido_sitio VALUES ('inicio', 'etiqueta', 'CAPACITACIÓN PARA ENTRENADORES')"))
        conexion.execute(sa.text("INSERT INTO contenido_sitio VALUES ('meta', 'titulo', 'Cursos de fútbol | Escuela de fútbol')"))
        conexion.execute(sa.text("INSERT INTO contenido_sitio VALUES ('inicio', 'titulo_linea1', 'Texto personalizado')"))
        migracion.op = Operations(MigrationContext.configure(conexion))

        migracion.upgrade()

        textos = conexion.execute(sa.text("SELECT seccion, clave, valor FROM contenido_sitio")).all()
        assert ("inicio", "etiqueta", "ENID · ENTRENADORES CON IDENTIDAD") in textos
        assert ("meta", "titulo", "ENID | Entrenadores con Identidad") in textos
        assert ("inicio", "titulo_linea1", "Texto personalizado") in textos
        assert {c["name"] for c in sa.inspect(conexion).get_columns("cursos")} >= {"minutos_por_clase"}
        assert {c["name"] for c in sa.inspect(conexion).get_columns("clases")} >= {"gratis"}

        migracion.downgrade()
        valores = dict(conexion.execute(sa.text("SELECT clave, valor FROM contenido_sitio WHERE seccion='inicio'")).all())
        assert valores["etiqueta"] == "CAPACITACIÓN PARA ENTRENADORES"
        assert valores["titulo_linea1"] == "Texto personalizado"
