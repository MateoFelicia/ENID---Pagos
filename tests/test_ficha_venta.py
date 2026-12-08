"""Página del curso antes de pagar, dossier y muestra gratis, interesados y cápsulas de 4 meses."""
import re
from datetime import datetime, timedelta
from io import BytesIO

from pypdf import PdfReader, PdfWriter

from conftest import ctx
from db import db
from models import (
    Archivo, Curso, FichaVenta, Inscripcion, Interesado, Modulo, Clase, Pack, Usuario, ahora_argentina, sumar_meses,
)


def pdf_de(paginas):
    escritor = PdfWriter()
    for _ in range(paginas):
        escritor.add_blank_page(width=200, height=200)
    salida = BytesIO()
    escritor.write(salida)
    return salida.getvalue()


def crear_curso_con_ficha(**extra):
    with ctx():
        c = Curso(nombre="Juego de superioridades", descripcion="Cómo generar ventajas", precio=80000,
                  modalidad="vivo", numero=3, fecha=datetime(2027, 5, 4), **extra)
        db.session.add(c)
        db.session.flush()
        m = Modulo(curso_id=c.id, titulo="Salida de balón", orden=1)
        db.session.add(m)
        db.session.flush()
        db.session.add(Clase(curso_id=c.id, modulo_id=m.id, titulo="Superioridad numérica", orden=1))
        db.session.add(Clase(curso_id=c.id, modulo_id=m.id, titulo="Clase en borrador", orden=2, publicada=False))
        db.session.add(FichaVenta(curso=c, objetivos="Leer el bloque rival\n- Atraer para liberar",
                                  dirigido_a="Entrenadores de inferiores", certificado=True))
        db.session.commit()
        return c.id


def token_de(respuesta):
    return re.search(r"/material/([^/?#]+)$", respuesta.headers["Location"]).group(1)


def test_ficha_publica_muestra_temario_objetivos_y_formulario(cliente):
    cid = crear_curso_con_ficha()
    html = cliente.get(f"/cursos/{cid}").get_data(as_text=True)
    for texto in ("Juego de superioridades", "MÓDULO 3 · EN VIVO", "Leer el bloque rival", "Atraer para liberar",
                  "Entrenadores de inferiores", "Superioridad numérica", "CERTIFICADO INCLUIDO",
                  "DESCARGAR DOSSIER", 'name="telefono"', "INSCRIBIRME AHORA", "PREGUNTAS FRECUENTES"):
        assert texto in html, texto
    assert "Clase en borrador" not in html


def test_ficha_sin_cargar_igual_se_ve_y_borradores_no(cliente):
    with ctx():
        db.session.add_all([Curso(nombre="Cápsula sola", precio=1000, modalidad="capsula"),
                            Curso(nombre="Borrador", precio=1000, publicada=False)])
        db.session.commit()
    html = cliente.get("/cursos/1").get_data(as_text=True)
    assert "4 meses desde que pagás" in html and "CERTIFICADO INCLUIDO" not in html
    assert cliente.get("/cursos/2").status_code == 404
    assert cliente.get("/cursos/99").status_code == 404


def test_portada_lleva_a_la_ficha_antes_de_pagar(cliente):
    cid = crear_curso_con_ficha()
    html = cliente.get("/").get_data(as_text=True)
    assert f'href="/cursos/{cid}"' in html and "VER PROGRAMA E INSCRIBIRME" in html
    assert f'action="/comprar/{cid}"' not in html


def test_pedir_material_guarda_interesado_y_da_dossier(cliente, correo):
    cid = crear_curso_con_ficha()
    r = cliente.post(f"/material/curso/{cid}", data={"nombre": "Pepe DT", "email": "Pepe@Club.com",
                                                    "telefono": "+54 9 351 555-1234"})
    assert r.status_code == 302
    token = token_de(r)
    with ctx():
        i = db.session.query(Interesado).one()
        assert (i.email, i.curso_id) == ("pepe@club.com", cid)
    assert len(correo) == 1 and token in correo[0].html
    html = cliente.get(f"/material/{token}").get_data(as_text=True)
    assert "TU MATERIAL ESTÁ ACÁ" in html and f"/material/{token}/dossier" in html
    dossier = cliente.get(f"/material/{token}/dossier").get_data(as_text=True)
    assert "Superioridad numérica" in dossier and "Guardar como PDF" in dossier


def test_pedir_material_valida_los_datos(cliente):
    cid = crear_curso_con_ficha()
    r = cliente.post(f"/material/curso/{cid}", data={"nombre": "Pepe", "email": "no-es-mail", "telefono": "12"})
    assert r.status_code == 302 and r.headers["Location"].endswith("#dossier")
    with ctx():
        assert db.session.query(Interesado).count() == 0


def test_token_falso_no_da_material(cliente):
    r = cliente.get("/material/cualquiera/muestra.pdf")
    assert r.status_code == 302
    assert cliente.get("/material/cualquiera").status_code == 302


def test_admin_sube_muestra_y_se_guardan_solo_las_paginas_gratis(cliente_admin, cliente):
    cid = crear_curso_con_ficha()
    r = cliente_admin.post(f"/admin/ficha/curso/{cid}", data={
        "objetivos": "Uno\nDos", "certificado": "on", "muestra_paginas": "15", "muestra_titulo": "Clase 1 en PDF",
        "muestra": (BytesIO(pdf_de(40)), "clase1.pdf"),
    }, content_type="multipart/form-data")
    assert r.status_code == 302
    with ctx():
        ficha = db.session.get(Curso, cid).ficha
        assert ficha.muestra.paginas == 15 and len(PdfReader(BytesIO(ficha.muestra.datos)).pages) == 15
    token = token_de(cliente.post(f"/material/curso/{cid}", data={
        "nombre": "Ana", "email": "ana@x.com", "telefono": "3515551234"}))
    pdf = cliente.get(f"/material/{token}/muestra.pdf")
    assert pdf.status_code == 200 and pdf.mimetype == "application/pdf"
    assert len(PdfReader(BytesIO(pdf.data)).pages) == 15


def test_admin_rechaza_archivos_que_no_son_pdf_y_borra_los_quitados(cliente_admin):
    cid = crear_curso_con_ficha()
    cliente_admin.post(f"/admin/ficha/curso/{cid}", data={"dossier": (BytesIO(b"hola"), "x.pdf")},
                       content_type="multipart/form-data")
    with ctx():
        assert db.session.get(Curso, cid).ficha.dossier is None
    cliente_admin.post(f"/admin/ficha/curso/{cid}", data={"dossier": (BytesIO(pdf_de(3)), "d.pdf")},
                       content_type="multipart/form-data")
    with ctx():
        assert db.session.query(Archivo).count() == 1
    cliente_admin.post(f"/admin/ficha/curso/{cid}", data={"quitar_dossier": "on"}, content_type="multipart/form-data")
    with ctx():
        assert db.session.query(Archivo).count() == 0


def test_solo_admin_edita_fichas_y_ve_interesados(cliente_alumno):
    cid = crear_curso_con_ficha()
    assert cliente_alumno.get(f"/admin/ficha/curso/{cid}").status_code in (302, 403)
    assert cliente_alumno.get("/admin/interesados").status_code in (302, 403)


def test_csv_de_interesados_neutraliza_formulas(cliente_admin):
    with ctx():
        db.session.add(Interesado(nombre="=HYPERLINK(1)", email="a@b.com", telefono="+5493515551234"))
        db.session.commit()
    texto = cliente_admin.get("/admin/interesados.csv").get_data(as_text=True)
    assert "'=HYPERLINK(1)" in texto and "'+5493515551234" in texto


def test_pack_muestra_ficha_y_ahorro(cliente):
    with ctx():
        a = Curso(nombre="Módulo A", precio=80000, numero=1)
        b = Curso(nombre="Módulo B", precio=80000, numero=2)
        db.session.add(Pack(nombre="Semestre 1", precio=130000, publicada=True, cursos=[a, b]))
        db.session.commit()
    html = cliente.get("/pack/1").get_data(as_text=True)
    assert "PROGRAMA EN VIVO" in html and "Módulo 1 · Módulo A" in html and "Ahorrás ARS 30.000" in html


# ---------------------------------------------------------------- cápsulas de 4 meses

def test_sumar_meses_respeta_fin_de_mes():
    assert sumar_meses(datetime(2026, 10, 31, 9), 4) == datetime(2027, 2, 28, 9)
    assert sumar_meses(datetime(2026, 8, 15), 4) == datetime(2026, 12, 15)
    assert sumar_meses(datetime(2026, 11, 30), 1) == datetime(2026, 12, 30)


def test_capsula_vence_a_los_4_meses_y_se_puede_volver_a_comprar(cliente_alumno, mp):
    with ctx():
        c = Curso(nombre="Cápsula", precio=1000, modalidad="capsula")
        db.session.add(c)
        db.session.flush()
        alumno = db.session.query(Usuario).filter_by(email="ana@correo.com").one()
        pagada = ahora_argentina() - timedelta(days=130)
        db.session.add(Inscripcion(curso_id=c.id, usuario_id=alumno.id, alumno_nombre="Ana", monto=1000,
                                   estado="pagada", pagado_en=pagada))
        db.session.commit()
        cid = c.id
        ins = db.session.query(Inscripcion).one()
        assert ins.vence_el == sumar_meses(pagada, 4) and not ins.tiene_acceso()
        assert ins.tiene_acceso(pagada + timedelta(days=100))
    assert cliente_alumno.get(f"/curso/{cid}").status_code == 302
    assert "Acceso vencido" in cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
    cliente_alumno.post(f"/comprar/{cid}")
    assert mp.preferencias, "con el acceso vencido tiene que poder comprarla de nuevo"


def test_capsula_vigente_muestra_hasta_cuando(cliente_alumno):
    with ctx():
        c = Curso(nombre="Cápsula", precio=1000, modalidad="capsula")
        db.session.add(c)
        db.session.flush()
        alumno = db.session.query(Usuario).filter_by(email="ana@correo.com").one()
        db.session.add(Inscripcion(curso_id=c.id, usuario_id=alumno.id, alumno_nombre="Ana", monto=1000,
                                   estado="pagada", pagado_en=ahora_argentina() - timedelta(days=7)))
        db.session.commit()
        cid = c.id
        vence = db.session.query(Inscripcion).one().vence_el.strftime("%d/%m/%Y")
    assert cliente_alumno.get(f"/curso/{cid}").status_code == 200
    assert f"Acceso hasta el <strong>{vence}</strong>" in cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
