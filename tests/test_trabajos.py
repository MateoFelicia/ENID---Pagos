"""Trabajo práctico por módulo: lo completa el profe; el alumno lo ve publicado y con acceso."""
from datetime import timedelta
from io import BytesIO

from conftest import crear_usuario, ctx
from db import db
from models import Clase, Curso, Inscripcion, TrabajoPractico, Usuario, ahora_argentina


def _modulo(inicio_dias=-3, profe_id=None):
    with ctx():
        inicio = ahora_argentina() + timedelta(days=inicio_dias)
        m = Curso(nombre="Liderazgo", precio=100000, modalidad="vivo", numero=1, fecha=inicio)
        m.clases = [Clase(titulo="Clase 1", orden=1, fecha=inicio)]
        if profe_id:
            p = db.session.get(Usuario, profe_id)
            p.es_profesor = True
            m.profesores = [p]
        db.session.add(m)
        db.session.commit()
        return m.id


def _entrar(app, email):
    c = app.test_client()
    c.post("/iniciar-sesion", data={"email": email, "password": "password123"})
    return c


def _inscribir(usuario_id, curso_id, pagado_hace=0):
    with ctx():
        db.session.add(Inscripcion(usuario_id=usuario_id, curso_id=curso_id, alumno_nombre="Ana", monto=1,
                                   estado="pagada", pagado_en=ahora_argentina() - timedelta(days=pagado_hace)))
        db.session.commit()


def test_profe_completa_y_alumno_lo_ve_solo_publicado(app):
    mid = _modulo(profe_id=crear_usuario("Leo", "leo@enid.com"))
    _inscribir(crear_usuario("Ana", "ana@enid.com"), mid)
    profe, alumna = _entrar(app, "leo@enid.com"), _entrar(app, "ana@enid.com")
    ruta, aula = f"/profe/cursos/{mid}/tp", f"/curso/{mid}"

    assert "TP vacío" in profe.get("/profe").get_data(as_text=True)
    assert "Trabajo práctico" not in alumna.get(aula).get_data(as_text=True)
    # Vacío no se puede publicar
    assert "El TP está vacío" in profe.post(ruta, data={"accion": "publicar", "consigna": "  "}).get_data(as_text=True)

    profe.post(ruta, data={"accion": "borrador", "consigna": "Armá tu equipo",
                           "archivo": (BytesIO(b"%PDF-1.4 x"), "tp1.pdf")})
    assert "TP en borrador" in profe.get("/profe").get_data(as_text=True)
    assert "Armá tu equipo" not in alumna.get(aula).get_data(as_text=True)
    assert alumna.get(aula + "/tp/archivo").status_code == 404

    profe.post(ruta, data={"accion": "publicar", "consigna": "Armá tu equipo"})
    html = alumna.get(aula).get_data(as_text=True)
    assert "Armá tu equipo" in html and "tp1.pdf" in html
    bajada = alumna.get(aula + "/tp/archivo")
    assert bajada.data == b"%PDF-1.4 x" and "attachment" in bajada.headers["Content-Disposition"]

    # Publicado: si queda sin consigna ni archivo se rechaza y no se pierde lo anterior
    profe.post(ruta, data={"accion": "publicar", "consigna": "", "quitar_archivo": "1"})
    with ctx():
        tp = db.session.query(TrabajoPractico).one()
        assert tp.publicado and tp.consigna == "Armá tu equipo" and tp.archivo_nombre == "tp1.pdf"
    profe.post(ruta, data={"accion": "borrador", "consigna": "Armá tu equipo", "quitar_archivo": "1"})
    assert "Armá tu equipo" not in alumna.get(aula).get_data(as_text=True)
    with ctx():
        assert db.session.query(TrabajoPractico).one().archivo_datos is None


def test_tp_respeta_los_accesos(app, cliente):
    mid, futuro = _modulo(-40), _modulo(5)
    ana = crear_usuario("Ana", "ana@enid.com")
    _inscribir(ana, mid, pagado_hace=39)   # módulo suelto: 30 días y ya venció
    _inscribir(ana, futuro)                # todavía no empezó
    crear_usuario("Otro", "otro@enid.com")
    crear_usuario("Profe ajeno", "ajeno@enid.com")
    with ctx():
        db.session.query(Usuario).filter_by(email="ajeno@enid.com").one().es_profesor = True
        for c in (mid, futuro):
            db.session.add(TrabajoPractico(curso_id=c, consigna="Consigna secreta", archivo_nombre="a.pdf",
                                           archivo_datos=b"x", publicado=True))
        db.session.commit()
    alumna = _entrar(app, "ana@enid.com")
    for c in (mid, futuro):
        assert "Consigna secreta" not in alumna.get(f"/curso/{c}").get_data(as_text=True)
        assert alumna.get(f"/curso/{c}/tp/archivo").status_code == 404
        assert _entrar(app, "otro@enid.com").get(f"/curso/{c}/tp/archivo").status_code == 404
        assert alumna.get(f"/profe/cursos/{c}/tp").status_code == 403
        assert _entrar(app, "ajeno@enid.com").post(f"/profe/cursos/{c}/tp", data={"accion": "borrador"}).status_code == 403
    assert cliente.get(f"/curso/{mid}/tp/archivo").status_code == 302


def test_no_hay_tp_en_capsulas(cliente_admin):
    with ctx():
        c = Curso(nombre="Cápsula", precio=1, modalidad="capsula")
        db.session.add(c)
        db.session.commit()
        cid = c.id
    assert cliente_admin.get(f"/profe/cursos/{cid}/tp").status_code == 404


def test_dar_un_plan_a_mano_es_igual_que_comprarlo(app, cliente_admin):
    import programa
    from models import Pack
    from utils import acceso_a_clase
    assert app.test_cli_runner().invoke(args=["programa", "cargar"]).exit_code == 0
    with ctx():
        packs = {p.nombre: p.id for p in db.session.query(Pack)}
        m1 = db.session.query(Curso).filter_by(numero=1).one().id
        m6 = db.session.query(Curso).filter_by(numero=6).one().id
    assert "Segundo cuatrimestre" in cliente_admin.get("/admin/inscripciones/nueva").get_data(as_text=True)

    def dar(**datos):
        return cliente_admin.post("/admin/inscripciones/nueva", follow_redirects=True, data={
            "alumno_nombre": "Ana", "email": "ana@enid.com", "medio": "transferencia", **datos}).get_data(as_text=True)

    # El módulo 1 ya viene en el plan: queda una sola inscripción, y el 6 va aparte
    dar(pack_id=packs["Primer cuatrimestre"], curso_ids=[m1, m6])
    with ctx():
        plan, suelto = db.session.query(Inscripcion).order_by(Inscripcion.pack_id.is_(None)).all()
        assert (plan.pack_id, plan.curso_id, plan.estado, plan.origen) == (packs["Primer cuatrimestre"], None, "pagada", "manual")
        assert plan.monto == 350000 and suelto.curso_id == m6
        # Mismo plazo que la compra web: el del pack, no 30 días por clase
        clase = db.session.get(Curso, m1).clases[0]
        ok, _, hasta = acceso_a_clase(plan.usuario, clase, ahora=clase.fecha + timedelta(days=90))
        assert ok and hasta == plan.acceso_pack_hasta() and hasta >= plan.pack.acceso_hasta
        assert [p.libro_regalo for p in plan.pack.regalos()] == [programa.REGALO_PRIMER_CUATRIMESTRE]
        db.session.get(Usuario, plan.usuario_id).establecer_password("password123")
        db.session.commit()
    html = _entrar(app, "ana@enid.com").get("/mis-inscripciones").get_data(as_text=True)
    assert "Primer cuatrimestre" in html and programa.REGALO_PRIMER_CUATRIMESTRE in html

    assert "ya tenía acceso" in dar(pack_id=packs["Primer cuatrimestre"])
    dar(pack_id=packs["Programa completo"], medio="beca")
    assert "ya tenía acceso" in dar(pack_id=packs["Segundo cuatrimestre"])  # lo incluye el completo
    with ctx():
        assert db.session.query(Inscripcion).count() == 3
        assert db.session.query(Inscripcion).filter_by(pack_id=packs["Programa completo"]).one().monto == 0
