"""Carga en la base los textos actuales de la portada como valores iniciales."""
from alembic import op
import sqlalchemy as sa

from contenido_web import CONTENIDO_INICIAL


revision = "c3f7a9d2e641"
down_revision = "a8b3f7c2d941"
branch_labels = None
depends_on = None


def upgrade():
    tabla = sa.table(
        "contenido_sitio",
        sa.column("seccion", sa.String(length=80)),
        sa.column("clave", sa.String(length=120)),
        sa.column("tipo", sa.String(length=20)),
        sa.column("valor", sa.Text()),
    )
    filas = [
        {"seccion": seccion, "clave": clave, "tipo": "texto", "valor": valor}
        for seccion, valores in CONTENIDO_INICIAL.items()
        for clave, valor in valores.items()
    ]
    op.bulk_insert(tabla, filas)


def downgrade():
    tabla = sa.table(
        "contenido_sitio",
        sa.column("seccion", sa.String(length=80)),
        sa.column("clave", sa.String(length=120)),
    )
    claves = [
        (seccion, clave)
        for seccion, valores in CONTENIDO_INICIAL.items()
        for clave in valores
    ]
    op.execute(tabla.delete().where(sa.tuple_(tabla.c.seccion, tabla.c.clave).in_(claves)))
