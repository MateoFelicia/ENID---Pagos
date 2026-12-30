"""Configuración de gunicorn para producción (render-produccion.yaml)."""


def post_worker_init(worker):
    """Cuando la web ya cargó, enciende los recordatorios de clase en ese mismo proceso."""
    from recordatorios import iniciar

    iniciar(worker.app.callable)
