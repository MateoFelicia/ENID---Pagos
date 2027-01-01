"""Un trabajo práctico por módulo, que completa el profe desde su panel."""
import sqlalchemy as sa
from alembic import op

revision = "20270101_trabajos_practicos"
down_revision = "20261231_testimonio_titular"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "trabajos_practicos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("curso_id", sa.Integer(), sa.ForeignKey("cursos.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("consigna", sa.Text()),
        sa.Column("archivo_nombre", sa.String(255)),
        sa.Column("archivo_mimetype", sa.String(120)),
        sa.Column("archivo_datos", sa.LargeBinary()),
        sa.Column("publicado", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_table("trabajos_practicos")
