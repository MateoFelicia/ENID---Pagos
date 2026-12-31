"""Testimonios: frase elegida para las reseñas rotativas de la portada."""
import sqlalchemy as sa
from alembic import op

revision = "20261231_testimonio_frase"
down_revision = "20261231_testimonio_texto"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("testimonios") as tabla:
        tabla.add_column(sa.Column("destacado", sa.String(300), nullable=True))


def downgrade():
    with op.batch_alter_table("testimonios") as tabla:
        tabla.drop_column("destacado")
