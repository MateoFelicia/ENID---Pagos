"""Testimonios de hasta 1200 caracteres: los reales no siempre entran en 800."""
import sqlalchemy as sa
from alembic import op

revision = "20261231_testimonio_texto"
down_revision = "20261230_testimonios_permiso"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("testimonios") as tabla:
        tabla.alter_column("texto", existing_type=sa.String(800), type_=sa.String(1200), existing_nullable=False)


def downgrade():
    # Falla en PostgreSQL si hay textos de más de 800: mejor eso que cortarlos sin avisar.
    with op.batch_alter_table("testimonios") as tabla:
        tabla.alter_column("texto", existing_type=sa.String(1200), type_=sa.String(800), existing_nullable=False)
