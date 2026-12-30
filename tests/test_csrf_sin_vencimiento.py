"""La ficha de un curso tiene que servir para pagar aunque lleve horas abierta."""
import time

import pytest
from flask import session
from flask_wtf.csrf import generate_csrf, validate_csrf

import app as app_module


def test_el_formulario_sirve_despues_de_varias_horas(monkeypatch):
    with app_module.app.test_request_context():
        token = generate_csrf()
        ahora = time.time()
        monkeypatch.setattr(time, "time", lambda: ahora + 6 * 3600)
        validate_csrf(token)


def test_el_token_de_otra_sesion_no_sirve():
    with app_module.app.test_request_context():
        token = generate_csrf()
        session["csrf_token"] = "otra-sesion"
        with pytest.raises(Exception):
            validate_csrf(token)
