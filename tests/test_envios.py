"""Libro de regalo: dirección de envío antes de pagar y lista de envíos en el panel."""
from conftest import ctx, pago_mp
from db import db
from models import Curso, Inscripcion, Pack
from test_flujo import enviar_webhook

ENVIO = {"envio_nombre": "Juan Pérez", "envio_telefono": "351 555-1234", "envio_direccion": "San Martín 123, 2.º B",
         "envio_localidad": "Villa María", "envio_provincia": "Córdoba", "envio_cp": "X5900"}


def _pack(curso, libro="Equipos con identidad"):
    with ctx():
        pack = Pack(nombre="Cuatrimestre test", precio=350000, publicada=True, libro_regalo=libro,
                    cursos=[db.session.get(Curso, curso)])
        db.session.add(pack)
        db.session.commit()
        return pack.id


def test_pack_con_libro_pide_direccion_antes_de_pagar(cliente_alumno, curso, mp):
    pid = _pack(curso)
    r = cliente_alumno.post(f"/comprar-pack/{pid}")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "¿A DÓNDE TE MANDAMOS EL LIBRO?" in html and "«Equipos con identidad»" in html
    assert not mp.preferencias

    r = cliente_alumno.post(f"/comprar-pack/{pid}", data={**ENVIO, "envio_cp": "abc", "envio_provincia": "Narnia"})
    html = r.get_data(as_text=True)
    assert "código postal no parece válido" in html and "Elegí una provincia" in html and not mp.preferencias

    r = cliente_alumno.post(f"/comprar-pack/{pid}", data=ENVIO)
    assert r.status_code == 302 and len(mp.preferencias) == 1
    with ctx():
        ins = db.session.query(Inscripcion).one()
        assert (ins.envio_localidad, ins.envio_cp, ins.enviado_en) == ("Villa María", "X5900", None)

    # Si vuelve a intentar pagar, los datos ya aparecen completos
    assert "San Martín 123" in cliente_alumno.post(f"/comprar-pack/{pid}").get_data(as_text=True)


def test_pack_sin_libro_va_directo_a_pagar(cliente_alumno, curso, mp):
    pid = _pack(curso, libro=None)
    assert cliente_alumno.post(f"/comprar-pack/{pid}").status_code == 302 and len(mp.preferencias) == 1


def test_lista_de_envios_y_marcar_enviado(cliente_alumno, cliente_admin, curso, mp):
    pid = _pack(curso)
    cliente_alumno.post(f"/comprar-pack/{pid}", data=ENVIO)
    assert "Juan Pérez" not in cliente_admin.get("/admin/envios").get_data(as_text=True)  # todavía sin pagar
    mp.pagos["991"] = pago_mp(991, 1, 350000)
    assert enviar_webhook(cliente_alumno, 991).status_code == 200
    html = cliente_admin.get("/admin/envios").get_data(as_text=True)
    assert "Juan Pérez" in html and "(1 pendiente)" in html and "Villa María, Córdoba (X5900)" in html
    assert "lo preparamos para mandarlo a Villa María" in cliente_alumno.get("/mis-inscripciones").get_data(as_text=True)
    cliente_admin.post("/admin/envios/1/enviado")
    with ctx():
        assert db.session.get(Inscripcion, 1).enviado_en is not None
    assert "(0 pendientes)" in cliente_admin.get("/admin/envios").get_data(as_text=True)
    assert cliente_alumno.get("/admin/envios").status_code in (302, 403)


def test_ficha_del_pack_muestra_el_regalo(cliente, curso):
    pid = _pack(curso)
    assert "Libro «Equipos con identidad», con envío a domicilio" in cliente.get(f"/pack/{pid}").get_data(as_text=True)
