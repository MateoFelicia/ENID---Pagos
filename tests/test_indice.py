"""Índice interactivo: tocar un tema lleva a la página del PDF o al minuto del video."""
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Link
from pypdf.generic import Fit

import pdf_protegido
from conftest import ctx
from db import db
from indice import entradas_desde_texto
from models import Clase, Curso, Recurso
from test_pdf_protegido import pdf_de_prueba


def _pdf_con_indice():
    escritor = PdfWriter(clone_from=PdfReader(BytesIO(pdf_de_prueba(4))))
    tema = escritor.add_outline_item("Estructura", 1)
    escritor.add_outline_item("Bloque medio", 2, parent=tema)
    escritor.add_annotation(0, Link(rect=(59.5, 421, 297.5, 842), target_page_index=2, fit=Fit.fit()))
    salida = BytesIO()
    escritor.write(salida)
    return salida.getvalue()


def _material(publicada=True):
    pdf_protegido.limpiar_cache()
    with ctx():
        c = Curso(nombre="Metodología", precio=50000, modalidad="capsula", destacada=True, publicada=publicada)
        c.clases = [Clase(titulo="Material", orden=1)]
        c.clases[0].recursos = [
            Recurso(tipo="pdf", titulo="Manual", orden=1, archivo_nombre="m.pdf",
                    archivo_mimetype="application/pdf", archivo_datos=_pdf_con_indice()),
            Recurso(tipo="video", titulo="Charla", orden=2, url="https://youtu.be/dQw4w9WgXcQ")]
        db.session.add(c)
        db.session.commit()
        return c.id, c.clases[0].id, [r.id for r in c.clases[0].recursos]


def test_lineas_del_editor():
    bien, errores = entradas_desde_texto("Estructura | 12\nEstructura | Bloque medio | 3\nTareas\n", "pdf")
    assert not errores
    assert [(e["tema"], e["detalle"], e["desde"]) for e in bien] == [
        ("Estructura", None, 12), ("Estructura", "Bloque medio", 3), ("Tareas", None, 0)]
    assert entradas_desde_texto("Estructura | 01:25", "video")[0][0]["desde"] == 85
    for texto, tipo in (("Estructura | 01:25", "pdf"), ("Estructura | 12", "video"), (" | 3", "pdf"), ("a|b|c|3", "pdf")):
        assert entradas_desde_texto(texto, tipo)[1], texto


def test_marcadores_y_enlaces_del_pdf():
    _, _, (pdf, _) = _material()
    assert pdf_protegido.marcadores(_pdf_con_indice()) == [
        {"tema": "Estructura", "detalle": None, "desde": 2}, {"tema": "Estructura", "detalle": "Bloque medio", "desde": 3}]
    with ctx():
        assert pdf_protegido.enlaces_internos(pdf) == {1: [(3, 10.0, 0.0, 40.0, 50.0)]}


def test_el_indice_junta_pdf_y_video_y_lleva_al_lugar(cliente_admin):
    cid, clase, (pdf, video) = _material(publicada=False)
    for rid, titulo, url, texto in ((pdf, "Manual", "", "Estructura | 2\nTareas | 4"),
                                    (video, "Charla", "https://youtu.be/dQw4w9WgXcQ", "ESTRUCTURA | 01:25")):
        cliente_admin.post(f"/cursos/{cid}/recursos/{rid}/guardar", data={"titulo": titulo, "url": url, "indice": texto})
    html = cliente_admin.get(f"/curso/{cid}/indice").get_data(as_text=True)
    assert html.count('class="indice-tema"') == 2 and "2 lugares" in html
    assert "Página 2" in html and "Minuto 01:25" in html
    lector = cliente_admin.get(f"/curso/{cid}/clase/{clase}?recurso={pdf}&desde=2").get_data(as_text=True)
    assert 'data-desde="2"' in lector and 'class="visor-pdf-enlace" data-ir-pagina="3"' in lector
    assert "start=85" in cliente_admin.get(f"/curso/{cid}/clase/{clase}?recurso={video}&desde=85").get_data(as_text=True)
    assert "ESTRUCTURA | 01:25" in cliente_admin.get(f"/admin/cursos/{cid}/editor").get_data(as_text=True)


def test_subir_un_pdf_con_marcadores_arma_el_indice(cliente_admin):
    cid, clase, _ = _material()
    cliente_admin.post(f"/cursos/{cid}/clases/{clase}/recursos", data={
        "tipo": "pdf", "titulo": "Otro", "archivo": (BytesIO(_pdf_con_indice()), "otro.pdf")})
    with ctx():
        nuevo = db.session.query(Recurso).filter_by(titulo="Otro").one()
        assert [(e.tema, e.desde) for e in nuevo.entradas] == [("Estructura", 2), ("Estructura", 3)]


def test_sin_pagar_solo_se_ven_los_nombres_de_los_temas(app, cliente_alumno, cliente_admin):
    cid, _, (pdf, _) = _material()
    cliente_admin.post(f"/cursos/{cid}/recursos/{pdf}/guardar", data={"titulo": "Manual", "indice": "Estructura | 2"})
    assert cliente_alumno.get(f"/curso/{cid}/indice").status_code == 403
    ficha = app.test_client().get(f"/cursos/{cid}").get_data(as_text=True)
    assert "TOCÁS UN TEMA Y TE LLEVA" in ficha and "Estructura" in ficha and "desde=2" not in ficha
