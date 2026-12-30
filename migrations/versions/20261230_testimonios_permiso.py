"""Testimonios: video opcional y permiso de publicación.

El permiso arranca en «no» también para los testimonios que ya existan: no se puede suponer
que alguien autorizó algo, así que quedan fuera de la portada hasta que se marque.
"""
import sqlalchemy as sa
from alembic import op

revision = "20261230_testimonios_permiso"
down_revision = "20261220_libro_regalo_pdf"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("testimonios") as tabla:
        tabla.add_column(sa.Column("video_url", sa.String(300), nullable=True))
        tabla.add_column(sa.Column("permiso", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    with op.batch_alter_table("testimonios") as tabla:
        tabla.drop_column("permiso")
        tabla.drop_column("video_url")
