"""Recordatorios de clase automáticos, sin cron externo.

Un hilo dentro de la web revisa cada 10 minutos si hay clases por avisar. Lo enciende
`gunicorn_produccion.py`, así que no corre en los tests, en los comandos `flask` ni en la demo.
Sirve porque la web de producción está siempre prendida y usa un solo proceso. Si algún día hay
más procesos (o dos versiones conviven unos segundos en un deploy), tampoco se duplican mails:
`avisos.avisar` reserva cada envío en la base antes de mandarlo.
"""
import logging
import threading

from avisos import enviar_recordatorios
from db import db
from models import ahora_argentina

log = logging.getLogger(__name__)

CADA_SEGUNDOS = 10 * 60
PRIMERA_ESPERA = 30  # deja que la web termine de arrancar

# Para mostrar en «¿Lista para abrir?». `ultima` es la última revisión que terminó bien.
estado = {"activo": False, "ultima": None}


def revisar(app):
    """Una revisión. Nunca lanza: un error (base caída, mail) no puede apagar los recordatorios."""
    with app.app_context():
        try:
            enviar_recordatorios()
            estado["ultima"] = ahora_argentina()
        except Exception:
            db.session.rollback()
            log.exception("Falló la revisión de recordatorios; se reintenta en la próxima")


def _bucle(app, parar):
    espera = PRIMERA_ESPERA
    while not parar.wait(espera):
        revisar(app)
        espera = CADA_SEGUNDOS


def iniciar(app):
    """Arranca el hilo y devuelve el evento que lo detiene."""
    parar = threading.Event()
    threading.Thread(target=_bucle, args=(app, parar), name="recordatorios", daemon=True).start()
    estado["activo"] = True
    return parar
