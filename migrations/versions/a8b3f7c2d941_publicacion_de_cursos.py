"""Estado de publicación de cursos, independiente de su disponibilidad comercial."""
from alembic import op
import sqlalchemy as sa


revision = "a8b3f7c2d941"
down_revision = "f19c4a2d8b61"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "cursos",
        sa.Column("publicada", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade():
    op.drop_column("cursos", "publicada")
