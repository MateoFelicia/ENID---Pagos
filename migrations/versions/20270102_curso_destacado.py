"""Marca el material pregrabado que la portada muestra como «Nuestra última adición»."""
import sqlalchemy as sa
from alembic import op

revision = "20270102_curso_destacado"
down_revision = "20270101_trabajos_practicos"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("cursos", sa.Column("destacada", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    with op.batch_alter_table("cursos") as tabla:
        tabla.drop_column("destacada")
