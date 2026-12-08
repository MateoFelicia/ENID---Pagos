"""Packs comerciales y ventanas de acceso."""
from alembic import op
import sqlalchemy as sa

revision = "20261208_packs_y_accesos"
down_revision = "20261207_enid_modalidades"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "packs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(120), nullable=False, unique=True),
        sa.Column("descripcion", sa.String(500)),
        sa.Column("precio", sa.Numeric(10, 2), nullable=False),
        sa.Column("publicada", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("orden", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("vendible_hasta", sa.DateTime()),
        sa.Column("acceso_hasta", sa.DateTime()),
    )
    op.create_table(
        "pack_cursos",
        sa.Column("pack_id", sa.Integer(), sa.ForeignKey("packs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("curso_id", sa.Integer(), sa.ForeignKey("cursos.id", ondelete="CASCADE"), primary_key=True),
    )
    with op.batch_alter_table("inscripciones") as batch:
        batch.add_column(sa.Column("pack_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_inscripciones_pack_id_packs", "packs", ["pack_id"], ["id"])
        batch.alter_column("curso_id", existing_type=sa.Integer(), nullable=True)
        batch.create_check_constraint(
            "ck_inscripcion_curso_o_pack",
            "(curso_id IS NOT NULL AND pack_id IS NULL) OR (curso_id IS NULL AND pack_id IS NOT NULL)",
        )
    op.execute("UPDATE contenido_sitio SET valor='Acceso según tu plan' WHERE seccion='modalidades' AND clave='acceso_titulo' AND valor='Acceso permanente'")
    op.execute("UPDATE contenido_sitio SET valor='Las cápsulas quedan para siempre. Las clases en vivo, según el plan que elijas.' WHERE seccion='modalidades' AND clave='acceso_texto' AND valor='Pagás el curso una vez y queda en tu cuenta.'")


def downgrade():
    conexion = op.get_bind()
    if conexion.execute(sa.text("SELECT COUNT(*) FROM inscripciones WHERE pack_id IS NOT NULL")).scalar():
        raise RuntimeError(
            "Hay inscripciones a packs: no se puede volver atrás esta migración sin perderlas. "
            "Exportalas y borralas a mano antes de hacer downgrade."
        )
    with op.batch_alter_table("inscripciones") as batch:
        batch.drop_constraint("ck_inscripcion_curso_o_pack", type_="check")
        batch.alter_column("curso_id", existing_type=sa.Integer(), nullable=False)
        batch.drop_constraint("fk_inscripciones_pack_id_packs", type_="foreignkey")
        batch.drop_column("pack_id")
    op.drop_table("pack_cursos")
    op.drop_table("packs")
