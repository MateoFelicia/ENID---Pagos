from datetime import datetime

from conftest import ctx
from db import db
from models import Clase, Curso, Inscripcion, Libro, Modulo, Usuario


def test_portada_separa_modalidades_y_ordena_indice(cliente):
    with ctx():
        cursos = [
            Curso(nombre="Sin número", descripcion="Cierre del programa", precio=1000, numero=None,
                  fecha=datetime(2027, 11, 1)),
            Curso(nombre="Módulo dos", descripcion="Trabajo táctico", precio=1000, numero=2,
                  fecha=datetime(2027, 5, 1)),
            Curso(nombre="Módulo uno", descripcion="Inicio", precio=1000, numero=1,
                  fecha=datetime(2027, 3, 1)),
            Curso(nombre="Cápsula táctica", descripcion="A tu ritmo", precio=1000, modalidad="capsula"),
            Curso(nombre="Borrador", precio=1000, publicada=False),
            Curso(nombre="Inactivo", precio=1000, activo=False),
        ]
        db.session.add_all(cursos)
        db.session.commit()

    html = cliente.get("/").get_data(as_text=True)
    assert html.index("Módulo uno") < html.index("Módulo dos") < html.index("Sin número")
    assert html.index("&#205;ndice de m&#243;dulos en vivo") < html.index("CÁPSULAS PREGRABADAS.")
    assert "CÁPSULA · 4 MESES DE ACCESO" in html
    assert "Borrador" not in html
    assert "Inactivo" not in html
    assert 'href="#precio"' in html
    assert "Marzo 2027" in html
    assert 'href="/cursos/3"' in html


def test_portada_muestra_identidad_sin_escudo_en_hero_y_duracion_de_clases(cliente):
    with ctx():
        curso = Curso(nombre="Módulo duración", precio=1000, modalidad="vivo", minutos_por_clase=90)
        db.session.add(curso)
        db.session.flush()
        modulo = Modulo(curso_id=curso.id, titulo="Módulo de prueba", orden=1)
        db.session.add(modulo)
        db.session.flush()
        db.session.add_all(Clase(curso_id=curso.id, modulo_id=modulo.id, titulo=f"Clase {i}", orden=i) for i in range(1, 5))
        curso_id = curso.id
        db.session.commit()

    html = cliente.get("/").get_data(as_text=True)
    assert "ENID · ENTRENADORES CON IDENTIDAD" in html
    assert "ENTRENADORES CON IDENTIDAD." in html
    assert "4 clases en vivo de 90 min" in html
    portada = html.split("id=\"identidad\"", 1)[0]
    assert "portada-escudo" not in portada
    assert html.index('id="modalidades"') < html.index('id="identidad"')
    ficha = cliente.get(f"/cursos/{curso_id}").get_data(as_text=True)
    assert "4 clases en vivo de 90 min" in ficha


def test_portada_muestra_libros_visibles_del_entrenador_y_oculta_los_otros(cliente):
    with ctx():
        db.session.add_all([
            Libro(titulo="Libro del entrenador", descripcion="Una guía práctica", url="https://ejemplo.com/libro",
                  del_entrenador=True, visible=True),
            Libro(titulo="Libro recomendado", url="https://ejemplo.com/recomendado", del_entrenador=False, visible=True),
            Libro(titulo="Libro oculto", url="https://ejemplo.com/oculto", del_entrenador=True, visible=False),
        ])
        db.session.commit()

    html = cliente.get("/").get_data(as_text=True)
    assert "LIBROS DEL ENTRENADOR." in html
    assert "Libro del entrenador" in html
    assert "Una guía práctica" in html
    assert 'href="https://ejemplo.com/libro" target="_blank" rel="noopener"' in html
    assert "Libro recomendado" not in html
    assert "Libro oculto" not in html


def test_admin_guarda_modalidad_y_numero_de_modulo(cliente_admin):
    respuesta = cliente_admin.post("/admin/cursos/nuevo", data={
        "nombre": "Módulo nocturno", "descripcion": "Descripción", "precio": "1500",
        "activo": "y", "publicada": "y", "modalidad": "vivo", "numero": "4", "fecha": "2027-03-01",
        "enviar": "Guardar curso",
    })
    assert respuesta.status_code == 302
    with ctx():
        curso = db.session.execute(db.select(Curso).where(Curso.nombre == "Módulo nocturno")).scalar_one()
        assert curso.modalidad == "vivo"
        assert curso.numero == 4
        assert curso.minutos_por_clase == 90
        assert curso.fecha == datetime(2027, 3, 1)

    respuesta = cliente_admin.post("/admin/cursos/nuevo", data={
        "nombre": "Cápsula táctica", "descripcion": "Descripción", "precio": "1500",
        "activo": "y", "publicada": "y", "modalidad": "capsula", "numero": "4", "fecha": "2027-03-01",
        "enviar": "Guardar curso",
    })
    assert respuesta.status_code == 302
    with ctx():
        curso = db.session.execute(db.select(Curso).where(Curso.nombre == "Cápsula táctica")).scalar_one()
        assert curso.modalidad == "capsula"
        assert curso.numero is None
        assert curso.fecha is None


def test_detalle_de_curso_muestra_modalidad_modulo_y_fecha(cliente_alumno):
    with ctx():
        usuario = db.session.execute(db.select(Usuario).where(Usuario.email == "ana@correo.com")).scalar_one()
        curso = Curso(nombre="Módulo marzo", precio=1000, modalidad="vivo", numero=4,
                      fecha=datetime(2027, 3, 1))
        db.session.add(curso)
        db.session.flush()
        db.session.add(Inscripcion(curso_id=curso.id, usuario_id=usuario.id, alumno_nombre=usuario.nombre,
                                   monto=1000, estado="pagada"))
        curso_id = curso.id
        db.session.commit()

    html = cliente_alumno.get(f"/curso/{curso_id}").get_data(as_text=True)
    assert "Modalidad:</strong> En vivo" in html
    assert "Módulo 4" in html
    assert "Inicio: 01/03/2027" in html


def test_admin_puede_marcar_libro_como_escrito_por_el_entrenador(cliente_admin):
    respuesta = cliente_admin.post("/admin/biblioteca/nuevo", data={
        "titulo": "Libro propio", "url": "https://ejemplo.com/libro", "del_entrenador": "y",
        "visible": "y", "enviar": "Guardar libro",
    })
    assert respuesta.status_code == 302
    with ctx():
        libro = db.session.execute(db.select(Libro).where(Libro.titulo == "Libro propio")).scalar_one()
        assert libro.del_entrenador is True
