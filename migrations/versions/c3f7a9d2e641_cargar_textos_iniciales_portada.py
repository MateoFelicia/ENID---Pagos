"""Carga en la base los textos actuales de la portada como valores iniciales."""
from alembic import op
import sqlalchemy as sa

CONTENIDO_INICIAL = {
    "meta": {
        "titulo": "Cursos de fútbol | Escuela de fútbol",
        "descripcion": "Cursos de fútbol con clases en vivo y grabadas. Inscribite online y pagá de forma segura con Mercado Pago.",
    },
    "inicio": {
        "etiqueta": "FORMACIÓN FUTBOLÍSTICA", "titulo_linea1": "CRECÉ EN EL JUEGO.",
        "titulo_linea2": "DISFRUTÁ CADA PARTIDO.",
        "descripcion": "Un espacio para aprender, entrenar y compartir la pasión por el fútbol.",
        "boton_primario": "QUIERO INSCRIBIRME", "boton_secundario": "CONOCER LA PROPUESTA",
    },
    "propuesta": {"etiqueta": "QUÉ VAS A APRENDER", "titulo": "HERRAMIENTAS PARA DIRIGIR Y FORMAR."},
    "modalidades": {
        "etiqueta": "CÓMO SE CURSA", "titulo": "EN VIVO, GRABADO Y A TU RITMO.",
        "vivo_titulo": "Clases en vivo", "vivo_texto": "Por Google Meet, con el profe. Preguntás en el momento.",
        "grabadas_titulo": "Clases grabadas", "grabadas_texto": "Si no llegás, la clase queda grabada para verla después.",
        "ritmo_titulo": "A tu ritmo", "ritmo_texto": "Cada clase en partes cortas, como una lista de videos.",
        "acceso_titulo": "Acceso permanente", "acceso_texto": "Pagás el curso una vez y queda en tu cuenta.",
        "progreso_titulo": "Tu progreso a la vista", "progreso_texto": "Ves cuánto completaste de cada clase, módulo y curso.",
        "celular_titulo": "Desde donde estés", "celular_texto": "En la compu, la tablet o el celular. Solo necesitás internet.",
    },
    "sobre": {"etiqueta": "EL ENTRENADOR"},
    "pasos": {
        "etiqueta": "ASÍ DE SIMPLE", "titulo": "EMPEZÁ EN TRES PASOS.",
        "paso1_titulo": "ELEGÍ TU CURSO", "paso1_texto": "Creás tu cuenta en un minuto y elegís el curso que más te sirva.",
        "paso2_titulo": "PAGÁ SEGURO", "paso2_texto": "Pagás con Mercado Pago. Apenas se acredita, el acceso se habilita solo.",
        "paso3_titulo": "ENTRÁ Y ENTRENÁ", "paso3_texto": "Clases en vivo por Meet y clases grabadas para ver cuando quieras.",
    },
    "cursos": {"etiqueta": "TU PRÓXIMO PASO", "titulo": "ELEGÍ TU CURSO ENID.", "vacio": "Todavía no hay cursos activos publicados."},
    "testimonios": {"etiqueta": "LO QUE DICEN", "titulo": "ELLOS YA ENTRENAN CON ENID."},
    "galeria": {"etiqueta": "EN LA CANCHA", "titulo": "MOMENTOS ENID."},
    "recursos": {"etiqueta": "GRATIS PARA TODOS", "titulo": "SEGUÍ APRENDIENDO."},
    "novedades": {"etiqueta": "NOVEDADES", "titulo": "ENTERATE PRIMERO.", "bajada": "Cursos nuevos y clases en vivo, en tu mail"},
    "preguntas": {"etiqueta": "DUDAS FRECUENTES", "titulo": "PREGUNTAS FRECUENTES."},
    "cierre": {"titulo": "¿LISTO PARA EMPEZAR?", "texto": "Elegí tu curso y entrá a la primera clase hoy.", "boton": "VER LOS CURSOS"},
}


revision = "c3f7a9d2e641"
down_revision = "a8b3f7c2d941"
branch_labels = None
depends_on = None


def upgrade():
    tabla = sa.table(
        "contenido_sitio",
        sa.column("seccion", sa.String(length=80)),
        sa.column("clave", sa.String(length=120)),
        sa.column("tipo", sa.String(length=20)),
        sa.column("valor", sa.Text()),
    )
    filas = [
        {"seccion": seccion, "clave": clave, "tipo": "texto", "valor": valor}
        for seccion, valores in CONTENIDO_INICIAL.items()
        for clave, valor in valores.items()
    ]
    existentes = set(op.get_bind().execute(sa.select(tabla.c.seccion, tabla.c.clave)).all())
    filas = [fila for fila in filas if (fila["seccion"], fila["clave"]) not in existentes]
    if filas:
        op.bulk_insert(tabla, filas)


def downgrade():
    tabla = sa.table(
        "contenido_sitio",
        sa.column("seccion", sa.String(length=80)),
        sa.column("clave", sa.String(length=120)),
    )
    claves = [
        (seccion, clave)
        for seccion, valores in CONTENIDO_INICIAL.items()
        for clave in valores
    ]
    op.execute(tabla.delete().where(sa.tuple_(tabla.c.seccion, tabla.c.clave).in_(claves)))
