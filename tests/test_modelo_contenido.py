"""Esquema editable para recursos de clase y contenido del sitio."""
import pytest
from sqlalchemy.exc import IntegrityError

from db import db
from models import CapituloVideo, Clase, ContenidoSitio, Recurso


def test_recursos_y_capitulos_se_guardan_ordenados(app, curso):
    with app.app_context():
        clase = db.session.execute(
            db.select(Clase).where(Clase.curso_id == curso).order_by(Clase.id)
        ).scalars().first()
        video = Recurso(clase=clase, tipo="video", titulo="Entrenamiento", orden=1,
                        url="https://youtu.be/ejemplo")
        video.capitulos = [
            CapituloVideo(titulo="Cierre", segundos=95, orden=2),
            CapituloVideo(titulo="Inicio", segundos=0, orden=1),
        ]
        db.session.add(video)
        db.session.commit()

        guardado = db.session.get(Recurso, video.id)
        assert [capitulo.titulo for capitulo in guardado.capitulos] == ["Inicio", "Cierre"]
        assert guardado.capitulos[1].segundos == 95


def test_contenido_del_sitio_se_agrupa_por_seccion_y_clave(app):
    with app.app_context():
        db.session.add(ContenidoSitio(seccion="inicio", clave="titulo", valor="ENID"))
        db.session.commit()
        fila = db.session.execute(
            db.select(ContenidoSitio).where(
                ContenidoSitio.seccion == "inicio", ContenidoSitio.clave == "titulo"
            )
        ).scalar_one()
        assert fila.valor == "ENID"
        assert fila.tipo == "texto"


def test_capitulo_no_acepta_tiempo_negativo(app, curso):
    with app.app_context():
        clase = db.session.execute(db.select(Clase).where(Clase.curso_id == curso)).scalars().first()
        recurso = Recurso(clase=clase, tipo="video", titulo="Video")
        db.session.add(recurso)
        db.session.flush()
        db.session.add(CapituloVideo(recurso=recurso, titulo="Inválido", segundos=-1))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
