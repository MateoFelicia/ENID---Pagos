from datetime import timedelta

from conftest import crear_usuario, ctx, headers_firmados, pago_mp
from db import db
from models import Clase, Curso, Inscripcion, Pack, Recurso, ahora_argentina
from test_flujo import enviar_webhook


def test_compra_pack_prefiere_precio_pack_y_webhook_habilita_cursos(cliente_alumno, curso, mp):
    with ctx():
        original = db.session.get(Curso, curso)
        segundo = Curso(nombre="Segundo", precio=25000, modalidad="vivo", publicada=True)
        pack = Pack(nombre="Pack test", precio=30000, publicada=True, cursos=[original, segundo])
        db.session.add(pack)
        db.session.commit()
        pid = pack.id
    r = cliente_alumno.post(f"/comprar-pack/{pid}")
    assert r.status_code == 302
    assert mp.preferencias[-1]["items"][0]["unit_price"] == 30000.0
    assert mp.preferencias[-1]["external_reference"] == "1"
    mp.pagos["881"] = pago_mp(881, 1, 30000)
    assert enviar_webhook(cliente_alumno, 881).status_code == 200
    with ctx():
        assert db.session.query(Inscripcion).one().estado == "pagada"
        ids = [c.id for c in db.session.get(Pack, pid).cursos]
    assert all(cliente_alumno.get(f"/curso/{cid}").status_code == 200 for cid in ids)


def test_pack_vencido_no_se_puede_comprar_y_pack_aprobado_no_se_duplica(cliente_alumno, curso, mp):
    with ctx():
        c = db.session.get(Curso, curso)
        pack = Pack(nombre="Pack cerrado", precio=1000, publicada=True,
                    vendible_hasta=ahora_argentina() - timedelta(seconds=1), cursos=[c])
        db.session.add(pack)
        db.session.commit()
        pid = pack.id
    cliente_alumno.post(f"/comprar-pack/{pid}")
    assert not mp.preferencias
    with ctx():
        pack = db.session.get(Pack, pid)
        pack.vendible_hasta = None
        db.session.commit()
    cliente_alumno.post(f"/comprar-pack/{pid}")
    mp.pagos["882"] = pago_mp(882, 1, 1000)
    enviar_webhook(cliente_alumno, 882)
    total = len(mp.preferencias)
    cliente_alumno.post(f"/comprar-pack/{pid}")
    assert len(mp.preferencias) == total


def test_webhook_pack_con_monto_distinto_no_acredita(cliente_alumno, curso, mp):
    with ctx():
        pack = Pack(nombre="Pack precio controlado", precio=45000, publicada=True,
                    cursos=[db.session.get(Curso, curso)])
        db.session.add(pack)
        db.session.commit()
        pid = pack.id
    cliente_alumno.post(f"/comprar-pack/{pid}")
    mp.pagos["883"] = pago_mp(883, 1, 1)
    enviar_webhook(cliente_alumno, 883)
    with ctx():
        assert db.session.query(Inscripcion).one().estado == "pendiente"


def test_acceso_a_clase_suelta_vence_a_los_30_dias(cliente_alumno, curso):
    with ctx():
        user = db.session.query(__import__("models").Usuario).filter_by(email="ana@correo.com").one()
        c = db.session.get(Curso, curso)
        c.fecha = ahora_argentina() - timedelta(days=50)
        clase = c.clases[0]
        clase.fecha = ahora_argentina() - timedelta(days=31)
        db.session.add(Inscripcion(curso=c, usuario=user, alumno_nombre=user.nombre, monto=12000, estado="pagada",
                                   pagado_en=ahora_argentina() - timedelta(days=60)))
        db.session.commit()
        from utils import acceso_a_clase
        assert acceso_a_clase(user, clase)[0] is False
    temario = cliente_alumno.get(f"/curso/{curso}").get_data(as_text=True)
    assert "Vencida" in temario and f"/curso/{curso}/clase/1\"" not in temario
    assert cliente_alumno.get(f"/curso/{curso}/clase/1").status_code == 302


def test_acceso_de_pack_usa_acceso_hasta(cliente_alumno, curso):
    with ctx():
        user = db.session.query(__import__("models").Usuario).filter_by(email="ana@correo.com").one()
        c = db.session.get(Curso, curso)
        clase = c.clases[0]
        pack = Pack(nombre="Pack con límite", precio=1000, publicada=True,
                    acceso_hasta=ahora_argentina() + timedelta(days=1), cursos=[c])
        db.session.add_all([pack, Inscripcion(pack=pack, usuario=user, alumno_nombre=user.nombre,
                                               monto=1000, estado="pagada",
                                               pagado_en=ahora_argentina() - timedelta(days=200))])
        db.session.commit()
        from utils import acceso_a_clase
        assert acceso_a_clase(user, clase)[0]
        pack.acceso_hasta = ahora_argentina() - timedelta(seconds=1)
        db.session.commit()
        assert acceso_a_clase(user, clase)[0] is False


def test_capsula_permanece_y_vivo_antes_del_inicio_no_muestra_clases(cliente_alumno, curso):
    with ctx():
        user = db.session.query(__import__("models").Usuario).filter_by(email="ana@correo.com").one()
        vivo = db.session.get(Curso, curso)
        vivo.fecha = ahora_argentina() + timedelta(days=10)
        clase_viva = vivo.clases[0]
        db.session.add(Inscripcion(curso=vivo, usuario=user, alumno_nombre=user.nombre,
                                   monto=12000, estado="pagada"))
        capsula = Curso(nombre="Cápsula", precio=5000, modalidad="capsula", publicada=True)
        db.session.add(capsula)
        db.session.flush()
        clase_capsula = Clase(curso=capsula, titulo="Contenido permanente", fecha=ahora_argentina() - timedelta(days=200))
        db.session.add_all([clase_capsula, Inscripcion(curso=capsula, usuario=user, alumno_nombre=user.nombre,
                                                       monto=5000, estado="pagada")])
        db.session.commit()
        cap_id = capsula.id
        from utils import acceso_a_clase
        assert acceso_a_clase(user, clase_capsula)[0]
    html = cliente_alumno.get(f"/curso/{curso}").get_data(as_text=True)
    assert "Empieza el" in html and "Clase 1 grabada" not in html
    assert cliente_alumno.get(f"/curso/{curso}/clase/1").status_code == 302
    assert cliente_alumno.get(f"/curso/{cap_id}/clase/{clase_capsula.id}").status_code == 200


def test_recurso_archivo_expirado_devuelve_403(cliente_alumno, curso):
    with ctx():
        user = db.session.query(__import__("models").Usuario).filter_by(email="ana@correo.com").one()
        c = db.session.get(Curso, curso)
        clase = c.clases[0]
        clase.fecha = ahora_argentina() - timedelta(days=31)
        c.fecha = ahora_argentina() - timedelta(days=45)
        recurso = Recurso(clase=clase, tipo="archivo", titulo="Material", archivo_nombre="a.pdf", archivo_datos=b"pdf")
        db.session.add_all([recurso, Inscripcion(curso=c, usuario=user, alumno_nombre=user.nombre, monto=12000, estado="pagada",
                                                 pagado_en=ahora_argentina() - timedelta(days=60))])
        db.session.commit()
        rid = recurso.id
    assert cliente_alumno.get(f"/curso/{curso}/recurso/{rid}/archivo").status_code == 403


def test_packs_admin_solo_admin(cliente, cliente_alumno, cliente_admin):
    assert cliente.get("/admin/packs").status_code == 302
    assert cliente_alumno.get("/admin/packs").status_code == 403
    assert cliente_admin.get("/admin/packs").status_code == 200


def test_cli_crear_packs_iniciales_es_idempotente(app):
    with ctx():
        for n in range(1, 9):
            db.session.add(Curso(nombre=f"Módulo {n}", numero=n, modalidad="vivo", precio=80000,
                                 fecha=ahora_argentina() + timedelta(days=n * 30)))
        db.session.commit()
    runner = app.test_cli_runner()
    assert runner.invoke(args=["crear-packs-iniciales"]).exit_code == 0
    assert runner.invoke(args=["crear-packs-iniciales"]).exit_code == 0
    with ctx():
        packs = db.session.query(Pack).all()
        assert len(packs) == 3 and all(not p.publicada for p in packs)
        assert db.session.query(Pack).filter_by(nombre="Programa completo").one().vendible_hasta is not None



def test_pack_sin_cursos_no_se_muestra_ni_se_vende(app):
    from db import db
    from models import Pack
    with app.app_context():
        pack = Pack(nombre="Vacío", precio=1000, publicada=True, orden=9)
        db.session.add(pack)
        db.session.commit()
        pack_id = pack.id
    cliente = app.test_client()
    assert cliente.get(f"/pack/{pack_id}").status_code == 404
    assert f"/pack/{pack_id}" not in cliente.get("/").get_data(as_text=True)


def test_no_se_cobra_un_modulo_que_ya_viene_en_un_pack_pagado(cliente_alumno, curso, mp):
    with ctx():
        c = db.session.get(Curso, curso)
        pack = Pack(nombre="Pack con modulo", precio=1000, publicada=True, cursos=[c])
        db.session.add(pack)
        db.session.commit()
        pid = pack.id
    cliente_alumno.post(f"/comprar-pack/{pid}")
    mp.pagos["883"] = pago_mp(883, 1, 1000)
    enviar_webhook(cliente_alumno, 883)
    total = len(mp.preferencias)
    r = cliente_alumno.post(f"/comprar/{curso}")
    assert r.status_code == 302 and len(mp.preferencias) == total


def test_packs_publicados_aparecen_en_la_grilla_de_precios(cliente, curso):
    with ctx():
        c = db.session.get(Curso, curso)
        c.precio = 100000
        pack = Pack(nombre="Pack grilla", precio=50000, publicada=True, cursos=[c])
        db.session.add(pack)
        db.session.commit()
        pid = pack.id
    html = cliente.get("/").get_data(as_text=True)
    seccion = html[html.index('id="precio"'):]
    seccion = seccion[:seccion.index("</section>")]
    assert "Pack grilla" in seccion and f"/pack/{pid}" in seccion
    assert "INSCRIBIRME" in seccion and "50.000" in seccion and "S CONVENIENTE" in seccion


def test_compra_tardia_de_modulo_suelto_ve_las_grabaciones_un_mes_desde_la_compra(cliente_alumno, curso):
    """Quien compra un módulo ya dado igual ve sus clases: 30 días desde la compra."""
    from utils import acceso_a_clase
    with ctx():
        user = db.session.query(__import__("models").Usuario).filter_by(email="ana@correo.com").one()
        c = db.session.get(Curso, curso)
        c.fecha = ahora_argentina() - timedelta(days=120)
        clase = c.clases[0]
        clase.fecha = ahora_argentina() - timedelta(days=120)
        ins = Inscripcion(curso=c, usuario=user, alumno_nombre=user.nombre, monto=12000, estado="pagada",
                          pagado_en=ahora_argentina() - timedelta(days=2))
        db.session.add(ins)
        db.session.commit()
        permitido, _, vence = acceso_a_clase(user, clase)
        assert permitido and vence.date() == (ins.pagado_en + timedelta(days=30)).date()


def test_compra_tardia_de_pack_tiene_al_menos_4_meses(cliente_alumno, curso):
    """El anual se vende todo el año: quien entra tarde tiene 4 meses desde la compra si el pack vence antes."""
    from models import sumar_meses
    from utils import acceso_a_clase
    with ctx():
        user = db.session.query(__import__("models").Usuario).filter_by(email="ana@correo.com").one()
        c = db.session.get(Curso, curso)
        c.fecha = ahora_argentina() - timedelta(days=200)
        clase = c.clases[0]
        clase.fecha = c.fecha
        pack = Pack(nombre="Anual tardío", precio=1000, publicada=True,
                    acceso_hasta=ahora_argentina() + timedelta(days=10), cursos=[c])
        ins = Inscripcion(pack=pack, usuario=user, alumno_nombre=user.nombre, monto=1000, estado="pagada",
                          pagado_en=ahora_argentina())
        db.session.add_all([pack, ins])
        db.session.commit()
        permitido, _, vence = acceso_a_clase(user, clase)
        assert permitido and vence == sumar_meses(ins.pagado_en, 4)
        # Si el pack dura más que eso, manda la fecha del pack
        pack.acceso_hasta = ahora_argentina() + timedelta(days=300)
        db.session.commit()
        assert acceso_a_clase(user, clase)[2] == pack.acceso_hasta
