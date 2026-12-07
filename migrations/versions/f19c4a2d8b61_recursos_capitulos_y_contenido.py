"""Recursos de clase, capítulos de video y contenido editable del sitio."""
from alembic import op
import sqlalchemy as sa


revision = "f19c4a2d8b61"
down_revision = "c6e1a9d3f7b5"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "recursos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("clase_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("titulo", sa.String(length=160), nullable=False),
        sa.Column("orden", sa.Integer(), server_default="1", nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=True),
        sa.Column("texto", sa.Text(), nullable=True),
        sa.Column("imagen_id", sa.Integer(), nullable=True),
        sa.Column("archivo_nombre", sa.String(length=255), nullable=True),
        sa.Column("archivo_mimetype", sa.String(length=120), nullable=True),
        sa.Column("archivo_datos", sa.LargeBinary(), nullable=True),
        sa.ForeignKeyConstraint(["clase_id"], ["clases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["imagen_id"], ["imagenes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "capitulos_video",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recurso_id", sa.Integer(), nullable=False),
        sa.Column("titulo", sa.String(length=160), nullable=False),
        sa.Column("segundos", sa.Integer(), nullable=False),
        sa.Column("orden", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint("segundos >= 0", name="ck_capitulo_segundos_no_negativos"),
        sa.ForeignKeyConstraint(["recurso_id"], ["recursos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "contenido_sitio",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("seccion", sa.String(length=80), nullable=False),
        sa.Column("clave", sa.String(length=120), nullable=False),
        sa.Column("tipo", sa.String(length=20), server_default="texto", nullable=False),
        sa.Column("valor", sa.Text(), nullable=True),
        sa.Column("imagen_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["imagen_id"], ["imagenes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("seccion", "clave", name="uq_contenido_sitio_seccion_clave"),
    )


def downgrade():
    op.drop_table("contenido_sitio")
    op.drop_table("capitulos_video")
    op.drop_table("recursos")
