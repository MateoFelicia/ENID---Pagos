"""Libro de regalo en PDF: se sube en el pack y lo lee, protegido, quien pagó el pack."""
from io import BytesIO

from conftest import ctx, pago_mp
from db import db
from models import Curso, Pack
from test_flujo import enviar_webhook
from test_pdf_protegido import pdf_de_prueba

VISOR = {"X-ENID-Visor": "1"}


def _pack_con_libro(cliente_admin, curso):
    with ctx():
        pack = Pack(nombre="Cuatrimestre test", precio=350000, publicada=True, cursos=[db.session.get(Curso, curso)])
        db.session.add(pack)
        db.session.commit()
        pid = pack.id
    r = cliente_admin.post(f"/admin/packs/{pid}/editar", content_type="multipart/form-data", data={
        "nombre": "Cuatrimestre test", "precio": "350000", "orden": "1", "publicada": "on", "cursos": [str(curso)],
        "libro_regalo": "Equipos con identidad", "libro_pdf": (BytesIO(pdf_de_prueba(4)), "equipos.pdf"),
    })
    assert r.status_code == 302
    return pid


def test_admin_sube_el_libro_y_la_ficha_lo_anuncia(cliente_admin, cliente, curso):
    pid = _pack_con_libro(cliente_admin, curso)
    with ctx():
        pack = db.session.get(Pack, pid)
        assert pack.libro_archivo.paginas == 4 and pack.libro_archivo.nombre == "equipos.pdf"
    assert "«Equipos con identidad» en PDF" in cliente.get(f"/pack/{pid}").get_data(as_text=True)
    assert "Cargado: equipos.pdf (4 páginas)" in cliente_admin.get(f"/admin/packs/{pid}/editar").get_data(as_text=True)


def test_la_compra_va_directo_a_pagar_y_despues_se_lee_el_libro(cliente_admin, cliente_alumno, curso, mp):
    pid = _pack_con_libro(cliente_admin, curso)
    assert cliente_alumno.get(f"/mis-libros/{pid}").status_code == 404  # todavía no lo compró
    assert cliente_alumno.post(f"/comprar-pack/{pid}").status_code == 302 and len(mp.preferencias) == 1
    assert cliente_alumno.get(f"/mis-libros/{pid}").status_code == 404  # sin pagar
    mp.pagos["991"] = pago_mp(991, 1, 350000)
    assert enviar_webhook(cliente_alumno, 991).status_code == 200

    assert "Leer «Equipos con identidad»" in cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
    html = cliente_alumno.get(f"/mis-libros/{pid}").get_data(as_text=True)
    assert "4 páginas" in html and "no se puede descargar" in html and ".pdf" not in html
    r = cliente_alumno.get(f"/mis-libros/{pid}/pagina/1", headers=VISOR)
    assert r.status_code == 200 and r.headers["Content-Type"] == "image/jpeg"
    assert cliente_alumno.get(f"/mis-libros/{pid}/pagina/1").status_code == 404  # fuera del visor
    assert cliente_alumno.get(f"/mis-libros/{pid}/pagina/9", headers=VISOR).status_code == 404


def test_quitar_el_libro(cliente_admin, curso):
    pid = _pack_con_libro(cliente_admin, curso)
    cliente_admin.post(f"/admin/packs/{pid}/editar", data={
        "nombre": "Cuatrimestre test", "precio": "350000", "orden": "1", "publicada": "on", "cursos": [str(curso)],
        "libro_regalo": "Equipos con identidad", "quitar_libro": "on",
    })
    with ctx():
        assert db.session.get(Pack, pid).libro_archivo_id is None
    assert cliente_admin.get(f"/mis-libros/{pid}").status_code == 404


def test_pdf_invalido_no_rompe(cliente_admin, curso):
    pid = _pack_con_libro(cliente_admin, curso)
    r = cliente_admin.post(f"/admin/packs/{pid}/editar", content_type="multipart/form-data", data={
        "nombre": "Cuatrimestre test", "precio": "350000", "orden": "1", "cursos": [str(curso)],
        "libro_pdf": (BytesIO(b"no soy un pdf"), "x.pdf"),
    }, follow_redirects=True)
    assert "PDF del libro: El archivo no es un PDF." in r.get_data(as_text=True)
    with ctx():
        assert db.session.get(Pack, pid).libro_archivo.paginas == 4


def test_el_pack_anual_trae_los_regalos_de_los_packs_que_incluye(cliente_admin, cliente_alumno, cliente, curso, mp):
    regalo_id = _pack_con_libro(cliente_admin, curso)  # «Equipos con identidad», solo con `curso`
    with ctx():
        otro = Curso(nombre="Curso 2", precio=12000, activo=True)
        sin_pdf = Pack(nombre="Segunda mitad", precio=1, publicada=True, cursos=[otro], libro_regalo="Otro libro")
        anual = Pack(nombre="Anual test", precio=500000, publicada=True,
                     cursos=[db.session.get(Curso, curso), otro])
        db.session.add_all([otro, sin_pdf, anual])
        db.session.commit()
        anual_id = anual.id
        assert [p.libro_regalo for p in anual.regalos()] == ["Equipos con identidad", "Otro libro"]
        assert db.session.get(Pack, regalo_id).regalos() == [db.session.get(Pack, regalo_id)]
    assert "Regalos" in cliente.get(f"/pack/{anual_id}").get_data(as_text=True)
    assert "«Equipos con identidad» y «Otro libro» en PDF" in cliente.get(f"/pack/{anual_id}").get_data(as_text=True)

    assert cliente_alumno.post(f"/comprar-pack/{anual_id}").status_code == 302
    mp.pagos["992"] = pago_mp(992, 1, 500000)
    assert enviar_webhook(cliente_alumno, 992).status_code == 200
    html = cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
    assert "Leer «Equipos con identidad»" in html and "Leer «Otro libro»" not in html  # sin PDF todavía
    assert cliente_alumno.get(f"/mis-libros/{regalo_id}").status_code == 200
    assert cliente_alumno.get(f"/mis-libros/{regalo_id}/pagina/1", headers=VISOR).status_code == 200


def test_quien_compro_antes_ve_el_regalo_en_preparacion_y_recibe_el_aviso(
        cliente_admin, cliente_alumno, cliente, curso, mp, correo):
    with ctx():
        pack = Pack(nombre="Cuatrimestre test", precio=350000, publicada=True,
                    cursos=[db.session.get(Curso, curso)], libro_regalo="Acompañando al líder")
        db.session.add(pack)
        db.session.commit()
        pid = pack.id
    assert "en preparación" in cliente.get(f"/pack/{pid}").get_data(as_text=True)
    cliente_alumno.post(f"/comprar-pack/{pid}")
    mp.pagos["993"] = pago_mp(993, 1, 350000)
    assert enviar_webhook(cliente_alumno, 993).status_code == 200
    html = cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
    assert "«Acompañando al líder»: en preparación" in html and "Leer «" not in html

    correo.clear()
    r = cliente_admin.post(f"/admin/packs/{pid}/editar", content_type="multipart/form-data", data={
        "nombre": "Cuatrimestre test", "precio": "350000", "orden": "1", "publicada": "on", "cursos": [str(curso)],
        "libro_regalo": "Acompañando al líder", "libro_pdf": (BytesIO(pdf_de_prueba(2)), "libro.pdf"),
    }, follow_redirects=True)
    assert "Avisamos por mail a 1 alumno(s)" in r.get_data(as_text=True)
    assert [m.subject for m in correo] == ["Ya podés leer «Acompañando al líder»"]
    assert f"/mis-libros/{pid}" in correo[0].html
    assert "Leer «Acompañando al líder»" in cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
    assert "en preparación" not in cliente.get(f"/pack/{pid}").get_data(as_text=True)

    correo.clear()  # reemplazar el PDF no vuelve a avisar
    cliente_admin.post(f"/admin/packs/{pid}/editar", content_type="multipart/form-data", data={
        "nombre": "Cuatrimestre test", "precio": "350000", "orden": "1", "publicada": "on", "cursos": [str(curso)],
        "libro_regalo": "Acompañando al líder", "libro_pdf": (BytesIO(pdf_de_prueba(3)), "libro2.pdf"),
    })
    assert len(correo) == 0
