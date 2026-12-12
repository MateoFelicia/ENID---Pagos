"""Opiniones de la versión de prueba."""
from alembic import op
import sqlalchemy as sa

revision = "20261210_opiniones_demo"
down_revision = "20261209_fichas_y_dossier"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "opiniones",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(120)),
        sa.Column("contacto", sa.String(120)),
        sa.Column("puntaje", sa.Integer()),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("pagina", sa.String(200)),
        sa.Column("creado_en", sa.DateTime()),
    )


def downgrade():
    op.drop_table("opiniones")
