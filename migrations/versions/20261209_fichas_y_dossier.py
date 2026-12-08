"""Fichas de venta (antes de pagar), PDFs (dossier y muestra), interesados y cápsulas de 4 meses."""
from alembic import op
import sqlalchemy as sa

revision = "20261209_fichas_y_dossier"
down_revision = "20261208_packs_y_accesos"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "archivos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(160)),
        sa.Column("mimetype", sa.String(60), nullable=False),
        sa.Column("datos", sa.LargeBinary(), nullable=False),
        sa.Column("paginas", sa.Integer()),
        sa.Column("creado_en", sa.DateTime()),
    )
    op.create_table(
        "fichas_venta",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("curso_id", sa.Integer(), sa.ForeignKey("cursos.id", ondelete="CASCADE"), unique=True),
        sa.Column("pack_id", sa.Integer(), sa.ForeignKey("packs.id", ondelete="CASCADE"), unique=True),
        sa.Column("presentacion", sa.Text()),
        sa.Column("objetivos", sa.Text()),
        sa.Column("dirigido_a", sa.Text()),
        sa.Column("certificado", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("certificado_texto", sa.String(300)),
        sa.Column("dossier_id", sa.Integer(), sa.ForeignKey("archivos.id", ondelete="SET NULL")),
        sa.Column("muestra_id", sa.Integer(), sa.ForeignKey("archivos.id", ondelete="SET NULL")),
        sa.Column("muestra_titulo", sa.String(160)),
        sa.CheckConstraint(
            "(curso_id IS NOT NULL AND pack_id IS NULL) OR (curso_id IS NULL AND pack_id IS NOT NULL)",
            name="ck_ficha_curso_o_pack",
        ),
    )
    op.create_table(
        "interesados",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("email", sa.String(120), nullable=False),
        sa.Column("telefono", sa.String(40), nullable=False),
        sa.Column("curso_id", sa.Integer(), sa.ForeignKey("cursos.id", ondelete="SET NULL")),
        sa.Column("pack_id", sa.Integer(), sa.ForeignKey("packs.id", ondelete="SET NULL")),
        sa.Column("creado_en", sa.DateTime()),
    )
    op.create_index("ix_interesados_email", "interesados", ["email"])
    # Textos de la portada que seguían con el valor por defecto: las cápsulas ya no son para siempre
    op.execute("UPDATE contenido_sitio SET valor='Las cápsulas, 4 meses desde que pagás. Las clases en vivo, según el plan que elijas.' "
               "WHERE seccion='modalidades' AND clave='acceso_texto' AND valor='Las cápsulas quedan para siempre. Las clases en vivo, según el plan que elijas.'")
    op.execute("UPDATE contenido_sitio SET valor='GRABADAS · 4 MESES DE ACCESO' "
               "WHERE seccion='capsulas' AND clave='etiqueta' AND valor='GRABADAS, PARA SIEMPRE'")
    op.execute("UPDATE contenido_sitio SET valor='Cursos y capacitaciones para entrenadores de fútbol: módulos en vivo con el profe, cápsulas pregrabadas y material gratis para empezar.' "
               "WHERE seccion='inicio' AND clave='descripcion' AND valor='Un espacio para capacitarse, aprender y potenciar tus virtudes.'")


def downgrade():
    op.drop_index("ix_interesados_email", table_name="interesados")
    op.drop_table("interesados")
    op.drop_table("fichas_venta")
    op.drop_table("archivos")
