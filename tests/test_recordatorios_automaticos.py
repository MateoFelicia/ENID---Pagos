"""Recordatorios que la web manda sola, sin cron externo."""
from datetime import timedelta

import pytest

import recordatorios
from test_avisos_y_datos import dar_acceso, poner_fecha_clase


@pytest.fixture(autouse=True)
def estado_limpio(monkeypatch):
    monkeypatch.setattr(recordatorios, "estado", {"activo": False, "ultima": None})


def test_revisar_manda_el_recordatorio_una_sola_vez(app, curso, correo):
    dar_acceso(curso)
    poner_fecha_clase("Clase 2 en vivo", timedelta(hours=20))
    recordatorios.revisar(app)
    recordatorios.revisar(app)
    assert len(correo) == 1 and recordatorios.estado["ultima"] is not None


def test_un_error_no_apaga_los_recordatorios(app, monkeypatch):
    llamadas = []

    def falla_la_primera():
        llamadas.append(1)
        if len(llamadas) == 1:
            raise RuntimeError("base caída")
        parar.set()

    monkeypatch.setattr(recordatorios, "enviar_recordatorios", falla_la_primera)
    monkeypatch.setattr(recordatorios, "PRIMERA_ESPERA", 0.05)
    monkeypatch.setattr(recordatorios, "CADA_SEGUNDOS", 0.05)
    parar = recordatorios.iniciar(app)
    assert parar.wait(5) and len(llamadas) == 2


def test_el_panel_muestra_la_ultima_revision(app, cliente_admin):
    recordatorios.estado["activo"] = True
    assert "todavía no hicieron la primera revisión" in cliente_admin.get("/admin/lanzamiento").text
    recordatorios.revisar(app)
    assert "Última revisión" in cliente_admin.get("/admin/lanzamiento").text
