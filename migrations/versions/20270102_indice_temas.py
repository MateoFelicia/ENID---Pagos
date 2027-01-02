"""Índice interactivo: temas que llevan a la página de un PDF o al minuto de un video."""
import sqlalchemy as sa
from alembic import op

revision = "20270102_indice_temas"
down_revision = "20270102_curso_destacado"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "entradas_tema",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recurso_id", sa.Integer(), sa.ForeignKey("recursos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tema", sa.String(80), nullable=False),
        sa.Column("detalle", sa.String(160)),
        sa.Column("desde", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("orden", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade():
    op.drop_table("entradas_tema")
