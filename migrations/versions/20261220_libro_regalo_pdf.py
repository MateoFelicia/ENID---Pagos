"""Libro de regalo en PDF en los packs (nombre y archivo)."""
import sqlalchemy as sa
from alembic import op

revision = "20261220_libro_regalo_pdf"
down_revision = "20261212_unir_demo_e_identidad"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("packs") as tabla:
        tabla.add_column(sa.Column("libro_regalo", sa.String(160), nullable=True))
        tabla.add_column(sa.Column("libro_archivo_id", sa.Integer(), nullable=True))
        tabla.create_foreign_key("fk_packs_libro_archivo", "archivos", ["libro_archivo_id"], ["id"], ondelete="SET NULL")


def downgrade():
    with op.batch_alter_table("packs") as tabla:
        tabla.drop_constraint("fk_packs_libro_archivo", type_="foreignkey")
        tabla.drop_column("libro_archivo_id")
        tabla.drop_column("libro_regalo")
