"""PDF completo de la clase: se lee solo en el aula, sin descarga y con marca de agua."""
from io import BytesIO

from PIL import Image
from pypdf import PdfWriter

import pdf_protegido
from conftest import ctx
from db import db
from models import Clase, Recurso
from test_editor import hacer_profe
from test_vista_recursos_alumno import dar_acceso

VISOR = {"X-ENID-Visor": "1"}


def pdf_de_prueba(paginas=3):
    escritor = PdfWriter()
    for _ in range(paginas):
        escritor.add_blank_page(width=595, height=842)  # A4 vertical, en blanco
    salida = BytesIO()
    escritor.write(salida)
    return salida.getvalue()


def crear_pdf(curso_id, paginas=3):
    pdf_protegido.limpiar_cache()
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso_id)).scalars().first()
        recurso = Recurso(clase=clase, tipo="pdf", titulo="Apunte completo", orden=1,
                          archivo_nombre="clase.pdf", archivo_mimetype="application/pdf",
                          archivo_datos=pdf_de_prueba(paginas))
        db.session.add(recurso)
        db.session.commit()
        return clase.id, recurso.id


def test_alumno_con_acceso_ve_el_visor_sin_enlace_al_pdf(app, cliente_alumno, curso):
    clase_id, recurso_id = crear_pdf(curso)
    dar_acceso("ana@correo.com", curso)

    html = cliente_alumno.get(f"/curso/{curso}/clase/{clase_id}?recurso={recurso_id}").get_data(as_text=True)
    assert "data-visor-pdf" in html
    assert html.count('data-pagina="') == 3
    assert "visor_pdf.js" in html
    # Ni descarga ni dirección del archivo original
    assert f"/recurso/{recurso_id}/archivo" not in html
    assert "clase.pdf" not in html
    assert "Descargar" not in html


def test_la_pagina_sale_como_imagen_con_el_logo_encima(app, cliente_alumno, curso):
    _, recurso_id = crear_pdf(curso)
    dar_acceso("ana@correo.com", curso)

    respuesta = cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/pagina/1", headers=VISOR)
    assert respuesta.status_code == 200
    assert respuesta.headers["Content-Type"] == "image/jpeg"
    assert "no-store" in respuesta.headers["Cache-Control"]
    imagen = Image.open(BytesIO(respuesta.data)).convert("RGB")
    assert imagen.width == pdf_protegido.ANCHO_PAGINA
    # La hoja es blanca: el centro tiene que quedar teñido por el escudo, el borde no
    ancho, alto = imagen.size
    assert imagen.getpixel((5, 5)) >= (250, 250, 250)
    centro = [imagen.getpixel((ancho // 2 + dx, alto // 2 + dy)) for dx in range(-150, 151, 30) for dy in range(-150, 151, 30)]
    assert any(sum(pixel) < 740 for pixel in centro)
    assert all(sum(pixel) > 300 for pixel in centro), "el logo tiene que ser semitransparente"


def test_sin_acceso_o_sin_el_visor_no_hay_paginas(app, cliente_alumno, cliente, curso):
    clase_id, recurso_id = crear_pdf(curso)
    url = f"/curso/{curso}/recurso/{recurso_id}/pagina/1"

    assert cliente.get(url, headers=VISOR).status_code in (302, 401)   # sin sesión
    assert cliente_alumno.get(url, headers=VISOR).status_code == 403    # sin inscripción

    dar_acceso("ana@correo.com", curso)
    assert cliente_alumno.get(url).status_code == 404                   # abierta en otra pestaña
    assert cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/pagina/9", headers=VISOR).status_code == 404
    assert cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/pagina/0", headers=VISOR).status_code == 404
    # El PDF original tampoco sale por la ruta de archivos descargables
    assert cliente_alumno.get(f"/curso/{curso}/recurso/{recurso_id}/archivo").status_code == 404


def test_profe_sube_el_pdf_protegido_desde_el_editor(app, cliente_admin, curso):
    profe = hacer_profe(app, curso)
    with ctx():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()

    pantalla = profe.get(f"/profe/cursos/{curso}/editor").get_data(as_text=True)
    assert "+ PDF protegido" in pantalla

    respuesta = profe.post(f"/cursos/{curso}/clases/{clase.id}/recursos", data={
        "tipo": "pdf", "titulo": "Apunte de la clase",
        "archivo": (BytesIO(pdf_de_prueba(2)), "apunte.pdf"),
    }, content_type="multipart/form-data", follow_redirects=True)
    assert "Guardado ✓" in respuesta.get_data(as_text=True)
    with ctx():
        recurso = db.session.execute(db.select(Recurso).where(Recurso.titulo == "Apunte de la clase")).scalar_one()
        assert recurso.tipo == "pdf" and recurso.archivo_datos.startswith(b"%PDF")

    respuesta = profe.post(f"/cursos/{curso}/clases/{clase.id}/recursos", data={
        "tipo": "pdf", "titulo": "Trucho",
        "archivo": (BytesIO(b"no soy un pdf"), "trucho.pdf"),
    }, content_type="multipart/form-data", follow_redirects=True)
    assert "El archivo no es un PDF." in respuesta.get_data(as_text=True)


def test_al_reemplazar_el_pdf_se_ven_las_paginas_nuevas(app, cliente_admin, cliente_alumno, curso):
    clase_id, recurso_id = crear_pdf(curso, paginas=3)
    dar_acceso("ana@correo.com", curso)
    assert cliente_alumno.get(f"/curso/{curso}/clase/{clase_id}?recurso={recurso_id}").get_data(as_text=True).count('data-pagina="') == 3

    cliente_admin.post(f"/cursos/{curso}/recursos/{recurso_id}/guardar", data={
        "titulo": "Apunte completo", "archivo": (BytesIO(pdf_de_prueba(5)), "nuevo.pdf"),
    }, content_type="multipart/form-data")
    html = cliente_alumno.get(f"/curso/{curso}/clase/{clase_id}?recurso={recurso_id}").get_data(as_text=True)
    assert html.count('data-pagina="') == 5
