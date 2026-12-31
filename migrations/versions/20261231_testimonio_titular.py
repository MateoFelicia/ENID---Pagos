"""Testimonios: frase corta en grande y foto de la cara para las reseñas de la portada."""
import sqlalchemy as sa
from alembic import op

revision = "20261231_testimonio_titular"
down_revision = "20261231_testimonio_frase"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("testimonios") as tabla:
        tabla.add_column(sa.Column("titular", sa.String(90), nullable=True))
        tabla.add_column(sa.Column("cara_id", sa.Integer(), nullable=True))
        tabla.create_foreign_key("fk_testimonios_cara_id", "imagenes", ["cara_id"], ["id"])


def downgrade():
    with op.batch_alter_table("testimonios") as tabla:
        tabla.drop_constraint("fk_testimonios_cara_id", type_="foreignkey")
        tabla.drop_column("cara_id")
        tabla.drop_column("titular")
