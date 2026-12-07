"""Agrega modalidades de curso y autoría del entrenador en libros."""
from alembic import op
import sqlalchemy as sa


revision = "20261207_enid_modalidades"
down_revision = "20261207_enid_copy"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "cursos",
        sa.Column("modalidad", sa.String(length=20), server_default="vivo", nullable=False),
    )
    op.add_column("cursos", sa.Column("numero", sa.Integer(), nullable=True))
    op.add_column(
        "libros",
        sa.Column("del_entrenador", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade():
    op.drop_column("libros", "del_entrenador")
    op.drop_column("cursos", "numero")
    op.drop_column("cursos", "modalidad")
