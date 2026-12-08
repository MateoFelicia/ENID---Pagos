"""Actualiza el texto inicial de la portada y sus temas por defecto."""
from alembic import op
import sqlalchemy as sa

revision = "20261207_enid_copy"
down_revision = "c3f7a9d2e641"
branch_labels = None
depends_on = None

CONTENIDOS = (
    ("meta", "descripcion",
     "Cursos de f\u00fatbol con clases en vivo y grabadas. Inscribite online y pag\u00e1 de forma segura con Mercado Pago.",
     "Capacitaci\u00f3n para entrenadores de f\u00fatbol con clases en vivo y grabadas. Inscribite online y pag\u00e1 de forma segura con Mercado Pago."),
    ("inicio", "etiqueta", "FORMACI\u00d3N FUTBOL\u00cdSTICA", "CAPACITACI\u00d3N PARA ENTRENADORES"),
    ("inicio", "titulo_linea2", "DISFRUT\u00c1 CADA PARTIDO.", "SUB\u00cd AL SIGUIENTE NIVEL."),
    ("inicio", "descripcion",
     "Un espacio para aprender, entrenar y compartir la pasi\u00f3n por el f\u00fatbol.",
     "Un espacio para capacitarse, aprender y potenciar tus virtudes."),
    ("inicio", "boton_primario", "QUIERO INSCRIBIRME", "QUIERO INSCRIBIRME A ENID"),
    ("propuesta", "titulo", "HERRAMIENTAS PARA DIRIGIR Y FORMAR.",
     "HERRAMIENTAS PARA LIDERAR, ENTRENAR Y SISTEMATIZAR UN EQUIPO."),
    ("cursos", "etiqueta", "TU PRÓXIMO PASO", "PROGRAMA EN VIVO"),
    ("cursos", "titulo", "ELEGÍ TU CURSO ENID.", "LOS 8 MÓDULOS ENID."),
)

TEMAS_ANTERIORES = """\\
pizarra | T\u00e1ctica y estrategia | Sistemas de juego, fases del partido y c\u00f3mo plantear cada rival.
fisico | Preparaci\u00f3n f\u00edsica | Planificaci\u00f3n de cargas, prevenci\u00f3n de lesiones y puesta a punto.
equipo | Conducci\u00f3n de grupos | Liderazgo, comunicaci\u00f3n y manejo del plantel.
mente | Psicolog\u00eda del deporte | Motivaci\u00f3n, presi\u00f3n y toma de decisiones dentro de la cancha.
video | An\u00e1lisis de video | Mirar partidos con ojo de entrenador y corregir con im\u00e1genes.
juveniles | Formaci\u00f3n de juveniles | Qu\u00e9 y c\u00f3mo entrenar en cada etapa de crecimiento."""
TEMAS_NUEVOS = """\\
pizarra | Conocimiento del juego | Momentos del juego, estructuras en cada momento y sus respectivos principios.
fisico | Metodolog\u00eda | Planificaci\u00f3n semanal, elaboraci\u00f3n de una sesi\u00f3n y creaci\u00f3n de los diferentes est\u00edmulos.
equipo | Conducci\u00f3n de grupos | Liderazgo, comunicaci\u00f3n y manejo del plantel.
estrategia | Estrategia | Armado de planes de partido y estudio de diferentes identidades.
video | An\u00e1lisis de video | Mirar partidos con ojo de entrenador y corregir con im\u00e1genes.
juveniles | Formaci\u00f3n de juveniles | Qu\u00e9 y c\u00f3mo entrenar en cada etapa de crecimiento."""
TEMAS_ANTERIORES = TEMAS_ANTERIORES[2:]
TEMAS_NUEVOS = TEMAS_NUEVOS[2:]


def _actualizar_contenidos(antes, despues):
    tabla = sa.table(
        "contenido_sitio",
        sa.column("seccion", sa.String(length=80)),
        sa.column("clave", sa.String(length=120)),
        sa.column("valor", sa.Text()),
    )
    for seccion, clave, viejo, nuevo in CONTENIDOS:
        op.execute(
            tabla.update()
            .where(sa.and_(tabla.c.seccion == seccion, tabla.c.clave == clave, tabla.c.valor == antes(viejo, nuevo)))
            .values(valor=despues(viejo, nuevo))
        )


def _actualizar_temas(antes, despues):
    tabla = sa.table(
        "ajustes",
        sa.column("clave", sa.String(length=60)),
        sa.column("valor", sa.Text()),
    )
    op.execute(
        tabla.update()
        .where(sa.and_(tabla.c.clave == "temas_portada", tabla.c.valor == antes(TEMAS_ANTERIORES, TEMAS_NUEVOS)))
        .values(valor=despues(TEMAS_ANTERIORES, TEMAS_NUEVOS))
    )


def upgrade():
    _actualizar_contenidos(lambda viejo, nuevo: viejo, lambda viejo, nuevo: nuevo)
    _actualizar_temas(lambda viejo, nuevo: viejo, lambda viejo, nuevo: nuevo)


def downgrade():
    _actualizar_contenidos(lambda viejo, nuevo: nuevo, lambda viejo, nuevo: viejo)
    _actualizar_temas(lambda viejo, nuevo: nuevo, lambda viejo, nuevo: viejo)
