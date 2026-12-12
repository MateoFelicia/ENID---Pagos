"""ENID branding, class duration and free classes."""
from alembic import op
import sqlalchemy as sa


revision = "20261212_enid_identidad_clases_gratis"
down_revision = "20261209_fichas_y_dossier"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("cursos", sa.Column("minutos_por_clase", sa.Integer(), nullable=True))
    op.add_column(
        "clases",
        sa.Column("gratis", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute(
        "UPDATE contenido_sitio SET valor='ENID · ENTRENADORES CON IDENTIDAD' "
        "WHERE seccion='inicio' AND clave='etiqueta' AND valor='CAPACITACIÓN PARA ENTRENADORES'"
    )
    op.execute(
        "UPDATE contenido_sitio SET valor='ENID | Entrenadores con Identidad' "
        "WHERE seccion='meta' AND clave='titulo' AND valor='Cursos de fútbol | Escuela de fútbol'"
    )


def downgrade():
    op.execute(
        "UPDATE contenido_sitio SET valor='CAPACITACIÓN PARA ENTRENADORES' "
        "WHERE seccion='inicio' AND clave='etiqueta' AND valor='ENID · ENTRENADORES CON IDENTIDAD'"
    )
    op.execute(
        "UPDATE contenido_sitio SET valor='Cursos de fútbol | Escuela de fútbol' "
        "WHERE seccion='meta' AND clave='titulo' AND valor='ENID | Entrenadores con Identidad'"
    )
    op.drop_column("clases", "gratis")
    op.drop_column("cursos", "minutos_por_clase")
