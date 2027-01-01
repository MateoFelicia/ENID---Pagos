"""Textos de la portada y secciones que el dueño puede editar desde la web."""

SECCIONES = {
    "meta": {
        "nombre": "Título de la pestaña y descripción",
        "campos": [("titulo", "Título de la página", 160), ("descripcion", "Descripción", 240)],
        "vista": ("titulo", "descripcion", None),
    },
    "inicio": {
        "nombre": "Inicio",
        "campos": [
            ("etiqueta", "Texto superior", 80),
            ("titulo_linea1", "Título, primera línea", 100),
            ("titulo_linea2", "Título, segunda línea", 100),
            ("descripcion", "Bajada", 300),
            ("boton_primario", "Botón principal", 60),
            ("boton_secundario", "Botón secundario", 60),
        ],
        "vista": ("titulo_linea1", "descripcion", "boton_primario"),
    },
    "propuesta": {
        "nombre": "Qué vas a aprender",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160)],
        "vista": ("titulo", "etiqueta", None),
    },
    "modalidades": {
        "nombre": "Cómo se cursa",
        "campos": [
            ("etiqueta", "Texto superior", 80), ("titulo", "Título", 160),
            ("vivo_titulo", "Título: clases en vivo", 100), ("vivo_texto", "Texto: clases en vivo", 300),
            ("grabadas_titulo", "Título: clases grabadas", 100), ("grabadas_texto", "Texto: clases grabadas", 300),
            ("ritmo_titulo", "Título: a tu ritmo", 100), ("ritmo_texto", "Texto: a tu ritmo", 300),
            ("acceso_titulo", "Título: acceso", 100), ("acceso_texto", "Texto: acceso", 300),
            ("progreso_titulo", "Título: progreso", 100), ("progreso_texto", "Texto: progreso", 300),
            ("celular_titulo", "Título: desde donde estés", 100), ("celular_texto", "Texto: desde donde estés", 300),
        ],
        "vista": ("titulo", "vivo_texto", None),
    },
    "identidad": {
        "nombre": "Quiénes somos",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160), ("texto", "Texto", 600)],
        "vista": ("titulo", "texto", None),
    },
    "sobre": {
        "nombre": "Sobre nosotros",
        "campos": [("etiqueta", "Texto superior", 80)],
        "vista": ("etiqueta", "entrenador", None),
    },
    "pasos": {
        "nombre": "Empezá en tres pasos",
        "campos": [
            ("etiqueta", "Texto superior", 80), ("titulo", "Título", 160),
            ("paso1_titulo", "Paso 1 · Título", 100), ("paso1_texto", "Paso 1 · Texto", 300),
            ("paso2_titulo", "Paso 2 · Título", 100), ("paso2_texto", "Paso 2 · Texto", 300),
            ("paso3_titulo", "Paso 3 · Título", 100), ("paso3_texto", "Paso 3 · Texto", 300),
        ],
        "vista": ("titulo", "paso1_texto", "paso1_titulo"),
    },
    "cursos": {
        "nombre": "Programa en vivo",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160),
                   ("vacio", "Mensaje si todavía no hay cursos", 200)],
        "vista": ("titulo", "etiqueta", None),
    },
    "adicion": {
        "nombre": "Nuestra última adición",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160), ("texto", "Texto", 600),
                   ("boton", "Botón", 60)],
        "vista": ("titulo", "texto", "boton"),
    },
    "capsulas": {
        "nombre": "Cápsulas pregrabadas",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160)],
        "vista": ("titulo", "etiqueta", None),
    },
    "libros_entrenador": {
        "nombre": "Libros del entrenador",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160)],
        "vista": ("titulo", "etiqueta", None),
    },
    "testimonios": {
        "nombre": "Testimonios",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160)],
        "vista": ("titulo", "etiqueta", None),
    },
    "galeria": {
        "nombre": "Fotos",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160)],
        "vista": ("titulo", "etiqueta", None),
    },
    "recursos": {
        "nombre": "Recursos gratuitos",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160)],
        "vista": ("titulo", "etiqueta", None),
    },
    "novedades": {
        "nombre": "Novedades",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160),
                   ("bajada", "Texto de presentación", 200)],
        "vista": ("titulo", "bajada", None),
    },
    "preguntas": {
        "nombre": "Preguntas frecuentes",
        "campos": [("etiqueta", "Texto superior", 80), ("titulo", "Título", 160)],
        "vista": ("titulo", "etiqueta", None),
    },
    "cierre": {
        "nombre": "Llamado final",
        "campos": [("titulo", "Título", 160), ("texto", "Texto", 240), ("boton", "Botón", 60)],
        "vista": ("titulo", "texto", "boton"),
    },
}

CONTENIDO_INICIAL = {
    "meta": {
        "titulo": "ENID | Entrenadores con Identidad",
        "descripcion": "Capacitación para entrenadores de fútbol con clases en vivo y grabadas. Inscribite online y pagá de forma segura con Mercado Pago.",
    },
    "inicio": {
        "etiqueta": "ENID · ENTRENADORES CON IDENTIDAD", "titulo_linea1": "CRECÉ EN EL JUEGO.",
        "titulo_linea2": "SUBÍ AL SIGUIENTE NIVEL.",
        "descripcion": "Cursos y capacitaciones para entrenadores de fútbol: módulos en vivo con el profe, cápsulas pregrabadas y material gratis para empezar.",
        "boton_primario": "QUIERO INSCRIBIRME A ENID", "boton_secundario": "CONOCER LA PROPUESTA",
    },
    "propuesta": {"etiqueta": "QUÉ VAS A APRENDER", "titulo": "HERRAMIENTAS PARA LIDERAR, ENTRENAR Y SISTEMATIZAR UN EQUIPO."},
    "modalidades": {
        "etiqueta": "CÓMO SE CURSA", "titulo": "EN VIVO, GRABADO Y A TU RITMO.",
        "vivo_titulo": "Clases en vivo", "vivo_texto": "Por Google Meet, con el profe. Preguntás en el momento.",
        "grabadas_titulo": "Clases grabadas", "grabadas_texto": "Si no llegás, la clase queda grabada para verla después.",
        "ritmo_titulo": "A tu ritmo", "ritmo_texto": "Cada clase en partes cortas, como una lista de videos.",
        "acceso_titulo": "Acceso según tu plan", "acceso_texto": "Las cápsulas, 4 meses desde que pagás. Las clases en vivo, según el plan que elijas.",
        "progreso_titulo": "Tu progreso a la vista", "progreso_texto": "Ves cuánto completaste de cada clase, módulo y curso.",
        "celular_titulo": "Desde donde estés", "celular_texto": "En la compu, la tablet o el celular. Solo necesitás internet.",
    },
    "sobre": {"etiqueta": "EL ENTRENADOR"},
    "identidad": {
        "etiqueta": "QUIÉNES SOMOS", "titulo": "ENTRENADORES CON IDENTIDAD.",
        "texto": "ENID nace para que cada entrenador construya su propia forma de jugar y de conducir. Ordenamos el conocimiento del juego, la metodología y la gestión de grupos para que puedas liderar con convicción y transmitir una identidad clara a tu equipo.",
    },
    "pasos": {
        "etiqueta": "ASÍ DE SIMPLE", "titulo": "EMPEZÁ EN TRES PASOS.",
        "paso1_titulo": "ELEGÍ TU CURSO", "paso1_texto": "Mirá el programa, el temario y quién lo dicta. Bajá el dossier gratis si querés.",
        "paso2_titulo": "PAGÁ SEGURO", "paso2_texto": "Pagás con Mercado Pago. Apenas se acredita, el acceso se habilita solo.",
        "paso3_titulo": "ENTRÁ Y ENTRENÁ", "paso3_texto": "Clases en vivo por Meet y clases grabadas para ver cuando quieras.",
    },
    "cursos": {"etiqueta": "PROGRAMA EN VIVO", "titulo": "LOS 8 MÓDULOS ENID.", "vacio": "Todavía no hay cursos activos publicados."},
    "adicion": {
        "etiqueta": "NUESTRA ÚLTIMA ADICIÓN", "titulo": "QUE CADA TAREA TENGA UN PORQUÉ.",
        "texto": "Llenar la cancha de conos puede cualquiera. Lo que distingue a un entrenador es saber para qué está cada uno. Leonardo Felicia prepara este material de metodología de entrenamiento para que dejes de juntar ejercicios sueltos y empieces a entrenar con una idea.",
        "boton": "QUIERO ESTE MATERIAL",
    },
    "capsulas": {"etiqueta": "GRABADAS · 4 MESES DE ACCESO", "titulo": "CÁPSULAS PREGRABADAS."},
    "libros_entrenador": {"etiqueta": "PARA SEGUIR APRENDIENDO", "titulo": "LOS LIBROS DE LEONARDO."},
    "testimonios": {"etiqueta": "LO QUE DICEN", "titulo": "ELLOS YA ENTRENAN CON ENID."},
    "galeria": {"etiqueta": "EN LA CANCHA", "titulo": "MOMENTOS ENID."},
    "recursos": {"etiqueta": "GRATIS PARA TODOS", "titulo": "SEGUÍ APRENDIENDO."},
    "novedades": {"etiqueta": "NOVEDADES", "titulo": "ENTERATE PRIMERO.", "bajada": "Cursos nuevos y clases en vivo, en tu mail"},
    "preguntas": {"etiqueta": "DUDAS FRECUENTES", "titulo": "PREGUNTAS FRECUENTES."},
    "cierre": {"titulo": "¿LISTO PARA EMPEZAR?", "texto": "Elegí tu curso y entrá a la primera clase hoy.", "boton": "VER LOS CURSOS"},
}


def claves_de_seccion(seccion):
    return CONTENIDO_INICIAL.get(seccion, {}).keys()
