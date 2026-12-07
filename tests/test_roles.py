"""Roles y alta segura del primer administrador."""

from db import db
from models import Usuario


def test_alumno_no_puede_entrar_a_rutas_de_administracion(cliente_alumno):
    for ruta in ("/admin/usuarios", "/admin/cursos", "/admin/sitio"):
        assert cliente_alumno.get(ruta).status_code == 403


def test_crear_admin_exige_email_de_entorno(app):
    resultado = app.test_cli_runner().invoke(args=["crear-admin"], env={})

    assert resultado.exit_code != 0
    assert "ADMIN_EMAIL" in resultado.output


def test_crear_admin_usa_email_de_entorno_y_pide_clave(app):
    resultado = app.test_cli_runner().invoke(
        args=["crear-admin"],
        env={"ADMIN_EMAIL": "dueno@enid.com", "ADMIN_NOMBRE": "Dueño"},
        input="clave-segura-123\nclave-segura-123\n",
    )

    assert resultado.exit_code == 0, resultado.output
    with app.app_context():
        usuario = db.session.execute(
            db.select(Usuario).where(Usuario.email == "dueno@enid.com")
        ).scalar_one()
        assert usuario.es_admin
        assert usuario.nombre == "Dueño"
        assert usuario.verificar_password("clave-segura-123")


def test_crear_admin_promueve_cuenta_sin_cambiar_clave(app):
    with app.app_context():
        usuario = Usuario(nombre="Ana", email="ana@correo.com")
        usuario.establecer_password("clave-original-123")
        db.session.add(usuario)
        db.session.commit()
        hash_original = usuario.password_hash

    resultado = app.test_cli_runner().invoke(
        args=["crear-admin"], env={"ADMIN_EMAIL": "ana@correo.com"}
    )

    assert resultado.exit_code == 0, resultado.output
    with app.app_context():
        usuario = db.session.execute(
            db.select(Usuario).where(Usuario.email == "ana@correo.com")
        ).scalar_one()
        assert usuario.es_admin
        assert usuario.password_hash == hash_original
        assert usuario.verificar_password("clave-original-123")
