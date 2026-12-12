"""Une las dos ramas de migraciones que quedaron al mergear la demo (#15) y la marca (#17).

No cambia tablas: solo deja una única "última versión" para que `flask db upgrade` funcione.
"""

revision = "20261212_unir_demo_e_identidad"
down_revision = ("20261210_opiniones_demo", "20261212_enid_identidad_clases_gratis")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
