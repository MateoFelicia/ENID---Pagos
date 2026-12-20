"""Libro de regalo en los packs y dirección de envío en la inscripción."""
import sqlalchemy as sa
from alembic import op

revision = "20261220_envio_libro_regalo"
down_revision = "20261212_unir_demo_e_identidad"
branch_labels = None
depends_on = None

CAMPOS_ENVIO = [
    ("envio_nombre", 120), ("envio_telefono", 40), ("envio_direccion", 200),
    ("envio_localidad", 120), ("envio_provincia", 60), ("envio_cp", 12),
]


def upgrade():
    with op.batch_alter_table("packs") as tabla:
        tabla.add_column(sa.Column("libro_regalo", sa.String(160), nullable=True))
    with op.batch_alter_table("inscripciones") as tabla:
        for nombre, largo in CAMPOS_ENVIO:
            tabla.add_column(sa.Column(nombre, sa.String(largo), nullable=True))
        tabla.add_column(sa.Column("enviado_en", sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table("inscripciones") as tabla:
        tabla.drop_column("enviado_en")
        for nombre, _ in reversed(CAMPOS_ENVIO):
            tabla.drop_column(nombre)
    with op.batch_alter_table("packs") as tabla:
        tabla.drop_column("libro_regalo")
