"""Programa real 2027: `flask programa cargar` (módulos, temario, fechas, packs y datos legales)."""
from datetime import datetime
from decimal import Decimal

from ajustes import ajustes_sitio, guardar_ajustes
from conftest import ctx
from db import db
from models import Clase, Curso, Pack
import programa


def _cargar(app, *args):
    salida = app.test_cli_runner().invoke(args=["programa", "cargar", *args])
    assert salida.exit_code == 0, salida.output
    return salida.output


def test_carga_8_modulos_con_temario_fechas_y_packs(app):
    assert "Módulos listos: 8 (del 03/02/2027 al 22/09/2027)" in _cargar(app)
    with ctx():
        modulos = db.session.query(Curso).filter_by(modalidad="vivo").order_by(Curso.numero).all()
        assert [m.numero for m in modulos] == list(range(1, 9))
        assert all(m.minutos_por_clase == 60 and m.precio == Decimal("100000") for m in modulos)
        assert modulos[0].nombre == "¿Cómo generar acuerdos? ¿Cómo liderar en los diferentes contextos?"
        primera = modulos[0].clases[0]
        assert primera.titulo == "Clase 1 · Acompañar al líder que es DT"
        assert primera.fecha == datetime(2027, 2, 3, 21) and "Reina Roja" in primera.descripcion
        assert all(len(m.clases) == 4 and m.clases[0].fecha.weekday() == 2 for m in modulos)
        assert modulos[2].clases[3].titulo == "Clase 4 · Las soluciones individuales"
        assert all(len(c.descripcion or "") <= 500 for c in db.session.query(Clase))
        packs = {p.nombre: p for p in db.session.query(Pack)}
        assert packs["Primer cuatrimestre"].precio == Decimal("350000")
        assert packs["Primer cuatrimestre"].libro_regalo == "100 sesiones de entrenamiento"
        assert packs["Segundo cuatrimestre"].libro_regalo == "Acompañando al líder"
        assert packs["Programa completo"].libro_regalo is None
        assert [c.numero for c in packs["Segundo cuatrimestre"].cursos] == [5, 6, 7, 8]
        assert packs["Programa completo"].vendible_hasta is None  # se vende todo el año
        sitio = ajustes_sitio()
        assert sitio["legal_cuit"] == "20-31742493-1"
        assert sitio["email_contacto"] == "entrenadoresconidentidad@gmail.com"


def test_es_idempotente_y_no_pisa_lo_editado(app):
    _cargar(app)
    with ctx():
        modulo = db.session.query(Curso).filter_by(numero=1).one()
        modulo.precio = Decimal("120000")
        db.session.query(Pack).filter_by(nombre="Primer cuatrimestre").one().precio = Decimal("1")
        db.session.commit()
        guardar_ajustes({"legal_domicilio": "Otra calle 1, Córdoba"})
    assert "ninguno (ya estaban)" in _cargar(app)
    with ctx():
        assert db.session.query(Curso).filter_by(modalidad="vivo").count() == 8
        assert db.session.query(Clase).count() == 32 and db.session.query(Pack).count() == 3
        assert db.session.query(Curso).filter_by(numero=1).one().precio == Decimal("120000")
        assert db.session.query(Pack).filter_by(nombre="Primer cuatrimestre").one().precio == Decimal("1")
        assert ajustes_sitio()["legal_domicilio"] == "Otra calle 1, Córdoba"
    _cargar(app, "--pisar-datos")
    with ctx():
        assert ajustes_sitio()["legal_domicilio"] == programa.DATOS_SITIO["legal_domicilio"]


def test_la_ficha_muestra_los_temas_de_cada_clase(app, cliente):
    _cargar(app, "--sin-packs")
    with ctx():
        assert db.session.query(Pack).count() == 0
        curso_id = db.session.query(Curso).filter_by(numero=5).one().id
    html = cliente.get(f"/cursos/{curso_id}").get_data(as_text=True)
    assert "Clase 1 · Delanteros, contextos y el pentágono del gol" in html
    assert "miércoles 2/6 · 21 h" in html and "60 min en vivo" in html
    assert "Los 7 momentos de un 1 contra 1" in html


def test_textos_legales_con_los_datos_del_titular(app, cliente):
    _cargar(app)
    html = cliente.get("/terminos").get_data(as_text=True)
    assert "Leonardo Maximiliano Felicia" in html and "20-31742493-1" in html


def test_modulo_8_sin_reparto_inventado(app):
    _cargar(app)
    with ctx():
        modulo = db.session.query(Curso).filter_by(numero=8).one()
        assert [c.titulo for c in modulo.clases] == ["Clase 1", "Clase 2", "Clase 3", "Clase 4"]
        assert "Las 7 charlas de un DT" in modulo.ficha.objetivos


def test_completa_la_ficha_del_profe_sin_pisar_lo_editado(app):
    from models import Usuario
    with ctx():
        leo = Usuario(nombre="Leonardo Felicia", email="leo@enid.test", es_profesor=True)
        otro = Usuario(nombre="Leonardo Felicia ", email="leo2@enid.test", es_profesor=False)
        leo.establecer_password("x" * 12)
        otro.establecer_password("x" * 12)
        db.session.add_all([leo, otro])
        db.session.commit()
    _cargar(app)
    with ctx():
        leo = db.session.query(Usuario).filter_by(email="leo@enid.test").one()
        assert leo.titulo_profesional == programa.PROFE_TITULO
        assert "Selección de Nicaragua" in leo.bio and len(leo.bio) <= 1500
        assert db.session.query(Usuario).filter_by(email="leo2@enid.test").one().bio is None
        leo.bio = "Editada desde el panel"
        db.session.commit()
    _cargar(app)
    with ctx():
        assert db.session.query(Usuario).filter_by(email="leo@enid.test").one().bio == "Editada desde el panel"


def test_carga_los_cuatro_libros_una_sola_vez(app, cliente, cliente_admin):
    from models import Libro
    guardar = lambda: guardar_ajustes({"whatsapp": "5493510000000"})  # noqa: E731
    with ctx():
        guardar()
    _cargar(app)
    html = cliente.get("/").get_data(as_text=True)
    assert html.count('class="libro-autor"') == 4 and html.count('alt="Tapa de ') == 3
    apartado = html[html.index('id="libros-entrenador"'):]
    apartado = apartado[:apartado.index("</section>")]
    assert apartado.count("Consultar por WhatsApp") == 3  # sin link de compra todavía
    assert apartado.count("Ver los planes") == 1          # el que viene de regalo
    assert "#libros-entrenador" in html and "que recomendamos" not in html
    assert cliente.get("/biblioteca").status_code == 200

    # Con el link cargado desde el panel aparece el botón de compra, y otro deploy no lo pisa
    with ctx():
        libro = db.session.query(Libro).filter_by(titulo="Equipos con identidad").one()
        lid, otro = libro.id, db.session.query(Libro).filter_by(titulo="Juego de superioridades").one().id
    r = cliente_admin.post(f"/admin/biblioteca/{lid}/editar", data={
        "titulo": "Equipos con identidad", "url": "https://articulo.mercadolibre.com.ar/MLA-1", "visible": "y",
        "del_entrenador": "y", "orden": "3"})
    assert r.status_code == 302
    cliente_admin.post(f"/admin/biblioteca/{otro}/eliminar")
    _cargar(app)
    with ctx():
        assert db.session.query(Libro).count() == 3
    assert "Comprar en Mercado Libre" in cliente.get("/").get_data(as_text=True)
