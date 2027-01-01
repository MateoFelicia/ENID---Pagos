"""Programa real de ENID 2027 (3.ª edición) y comando para cargarlo en la base.

El temario sale del PDF «Temática de ENID 2027» que mandó Leonardo. Todo lo que carga
este archivo después se puede editar desde el panel: precios, textos, fechas y clases.

    flask programa cargar      # crea lo que falta y actualiza temario y fechas

Es idempotente: se puede correr las veces que haga falta. Nunca borra clases, partes
ni inscripciones, y no pisa los precios que ya se cambiaron desde el panel.
"""
import os
from datetime import date, datetime, timedelta
from decimal import Decimal

import click
from flask import Blueprint, current_app

from ajustes import ajustes_sitio, guardar_ajustes
from db import db
from imagenes import procesar_imagen
from models import Ajuste, Clase, Curso, FichaVenta, Imagen, Libro, Pack, Usuario

bp = Blueprint("programa", __name__)

ANIO = 2027
PRIMER_MES = 2          # arranca el miércoles 3 de febrero de 2027
HORA_VIVO = 21          # miércoles 21 h (Argentina), por Google Meet
MINUTOS_POR_CLASE = 60
PRECIO_MODULO = Decimal("100000")

DATOS_SITIO = {
    "legal_titular": "Leonardo Maximiliano Felicia",
    "legal_cuit": "20-31742493-1",
    "legal_domicilio": "Raúl Carlos Brogin 10, X5016 Córdoba Capital, Córdoba",
    "email_contacto": "entrenadoresconidentidad@gmail.com",
    "whatsapp": "5493515523929",
    "instagram": "equiposconidentidad",
    "entrenador_nombre": "Leonardo Felicia",
    "entrenador_titulo": "Fundador y docente de ENID",
}

DIRIGIDO = ("Entrenadores de fútbol de cualquier nivel (formativo, amateur o profesional), ayudantes de campo "
            "y aspirantes a DT. El juego tiene patrones que se repiten en todas las categorías.")

PRESENTACION_PROGRAMA = (
    "No te enseñamos un modelo de juego: te enseñamos a armar el tuyo.\n"
    "Rol de estratega: el juego desde una lógica interna que se da en todos los niveles.\n"
    "Rol de entrenador: crear tus sesiones según tu modelo, tus recursos y, sobre todo, tus jugadores.\n"
    "Rol de líder: los puntos del liderazgo que funcionan en cualquier contexto.\n"
    "Rol de comunicador: técnicas para transmitir mejor el mensaje a tu grupo.\n"
    "El mejor método es el tuyo. Te ayudamos a que seas tu mejor versión."
)

# (área, nombre, descripción corta, [(título de clase, "línea\nlínea…"), …])
MODULOS = [
    ("Liderazgo", "¿Cómo generar acuerdos? ¿Cómo liderar en los diferentes contextos?",
     "Liderazgo, gestión grupal y acompañamiento individual.",
     [("Acompañar al líder que es DT",
       "La metáfora de la Reina Roja y el liderazgo\n"
       "Personalidad del DT, del staff y personalidad colectiva\n"
       "Los 4 posicionamientos del líder: encima, a la par, debajo y al costado del grupo\n"
       "Cuánto tiempo y a qué distancia en cada posicionamiento\n"
       "Tacto en el manejo de grupo\n"
       "Los 3 factores para acompañar: conocimientos, competencias e intenciones\n"
       "Cuidado, credibilidad y familiaridad"),
      ("Competencias para acompañar",
       "Las 6A para lograr familiaridad en un equipo\n"
       "El líder multiplicador y sus 5 disciplinas\n"
       "Debates en el staff: cómo y para qué\n"
       "Tomar decisiones importantes y estimular la creatividad del staff\n"
       "«La obra y el autor»: el equipo refleja al líder\n"
       "Los 3 conocimientos del DT: el juego, los jugadores y la persona"),
      ("Las capacidades del DT y las reglas del grupo",
       "De quién recibir feedback para evolucionar\n"
       "Las 4 capacidades del DT: inteligencia emocional, conocimiento específico, trabajo en equipo y método\n"
       "Prioridades de identidad para armar el grupo\n"
       "Reglas dentro y fuera del campo: cuáles y cómo instalarlas\n"
       "El nuevo estilo de liderazgo\n"
       "Las 5 relaciones que sostienen a un DT en su cargo"),
      ("Acompañar a la persona que es DT y al jugador",
       "Objetivos profesionales y el «bucle recursivo» persona-entrenador-equipo\n"
       "Diagnóstico: cómo medimos el nivel y cómo pasar al siguiente; la regla 5-50-100\n"
       "Mejorar tu red y los 4 roles del director técnico\n"
       "Los 31 estresores del jugador y cuándo derivar a un profesional\n"
       "Los 9 puntos para saber preguntar y los 4 enojos del jugador con el DT\n"
       "Cómo generar un acuerdo con un jugador")]),
    ("Estrategia", "¿Cómo armar una identidad ofensiva en campo propio?",
     "Estructuras, conceptos y acuerdos para salir jugando con identidad.",
     [("Los roles del DT y el diagnóstico del equipo",
       "Líder, comunicador, estratega y entrenador: funciones de cada rol\n"
       "Cómo diagnosticar un equipo: arranque, crisis, crecimiento, reestructuración, mantener el éxito\n"
       "Estrategias versus potencia, igualdad o superioridad\n"
       "Qué sistematizar: rasgos de identidad, estructuras y acuerdos"),
      ("Momentos, objetivos y espacios del juego ofensivo",
       "Los 8 momentos para armar una identidad ofensiva\n"
       "Objetivos: hombres libres, espacios libres y duelos\n"
       "Las 5 fases de un estratega y los 5 momentos del jugador\n"
       "Momento, estructura, acuerdos e individualidad\n"
       "Los 5 espacios ofensivos (principio hologramático de Edgar Morin)\n"
       "Formas de iniciar: corto, corto-corto, corto-largo"),
      ("La sistematización ofensiva",
       "Los 4 pasos: estructura, solución individual, solución grupal y variable\n"
       "Estructuras del 1.er pase y del juego interior\n"
       "Estructuras de los entrelíneas\n"
       "Amplitud y profundidad: variables, reajustes y formas más usadas"),
      ("Los 5 acuerdos de la identidad ofensiva",
       "«La posesión nos ordena», «La estructura nos da ventajas», «1.er pase = 1.ª ventaja»\n"
       "«+1 en el juego interior», «2 planes = 1 identidad»\n"
       "Fijar: qué es, para qué y cómo\n"
       "Cómo elegir una estructura y sus beneficios\n"
       "Superioridades y sociedades más usadas en ataque")]),
    ("Estrategia", "¿Cómo armar una identidad ofensiva en campo rival?",
     "Atacar en campo rival según tus jugadores y tu momento como DT.",
     [("El momento del DT y del jugador",
       "Ciclos y los 5 momentos de un director técnico\n"
       "¿Tenemos los jugadores para la idea ofensiva? Los 5 momentos del jugador\n"
       "Momento, estructura, acuerdos e individualidad\n"
       "Ítems técnico-tácticos para analizar a un jugador\n"
       "Pase y control: variables, análisis y pedagogía de su enseñanza"),
      ("Libertad o sistematización: sistemas y estructuras",
       "Los 2 estilos de DT: la libertad (Basile) y la sistematización (Guardiola)\n"
       "De Descartes a Edgar Morin: 5 cambios de mirada y el principio dialógico\n"
       "Por qué hablamos de estructuras y no de sistema: 8 momentos con estructuras, roles y acuerdos propios\n"
       "Por qué hablamos de roles y no de puestos"),
      ("Los 4 pasos pedagógicos para atacar",
       "La estructura, la individualidad, lo grupal y la variante de la estructura dan soluciones\n"
       "Por qué la estructura da la primera solución: superioridades posicionales\n"
       "Desde un 4-3-3: las formas más usadas en el mundo (3223, 2242, 3133, 2323, 343…)\n"
       "Una misma estructura, distintas formas de armarse\n"
       "Los 5 roles del sistema ofensivo"),
      ("Las soluciones individuales",
       "Pase, control, conducción, desmarque y 1 contra 1\n"
       "Dónde se usa más cada concepto en el campo\n"
       "Las 3 conducciones: para fijar, para superar y para avanzar\n"
       "Los 3 desmarques: adaptarse al espacio, alejarse del rival, encontrar o generar un espacio libre\n"
       "Los 7 momentos del 1 contra 1 ofensivo: del perfil y el giro a la gambeta y la finalización")]),
    ("Estrategia", "¿Cómo construir el sistema defensivo en campo rival?",
     "Gestión de conflictos, post pérdida y estructuras para defender las transiciones.",
     [("Gestionar problemas y conversaciones difíciles",
       "Sumisión, huida o gestión: las opciones al gestionar\n"
       "El círculo de las 4 sensaciones: titular, suplente, no citado, lesionado\n"
       "Seguimiento de las charlas individuales\n"
       "Conversaciones difíciles: los hechos, la interpretación y la identidad\n"
       "«Perder para ganar» en la gestión"),
      ("Los 7 sistemas defensivos y el post pérdida",
       "Post pérdida, campo rival, campo propio, área, saques de arco y laterales\n"
       "¿Se defiende mientras se ataca? Los 5 pasos defensivos del estratega\n"
       "Los goles que más se generan en ataque posicional y rápido\n"
       "Roles en el post pérdida: marcan, ajustan, equilibran, coordinan y libertad\n"
       "Neutralizar los ataques rápidos y el equilibrio defensivo según Morin"),
      ("Estructuras para defender las transiciones",
       "Las 8 estructuras más usadas (3/2, 3/1, 4/2, 2/2…) y las 3 principales\n"
       "Los 5 puntos del post pérdida: posicionamiento antes que actitud, 5\" al máximo…\n"
       "Las 4 opciones del post pérdida: retroceder, presionar, duelo aéreo, defender con 11\n"
       "Hasta dónde retroceder y cómo defender el área\n"
       "Defender el pase a la espalda de la defensa"),
      ("Presionar, emparejar y la distancia de relación",
       "Evolución pedagógica de las estructuras defensivas\n"
       "Soluciones ante el pase hacia atrás: ralentizar, presionar 5\", achicar\n"
       "Cómo emparejar y emparejar distintos sistemas\n"
       "Los salteos y su trayectoria\n"
       "Atacar con amplitud y profundidad sin regalar transiciones")]),
    ("Estrategia", "¿Cómo mejorar y sistematizar las transiciones defensa-ataque y el repliegue?",
     "Ataques rápidos, duelos y ocupación del área; cómo replegar.",
     [("Delanteros, contextos y el pentágono del gol",
       "Cómo clasificar a los delanteros\n"
       "Contextos al iniciar una transición defensa-ataque\n"
       "El pentágono del gol: goles costado-centro y centro-centro\n"
       "De qué momento vienen los ataques rápidos que terminan en gol\n"
       "3 formas de sistematizarlos: espacios vacíos, lanzadores y atacantes"),
      ("El ataque rápido y el 1 contra 1",
       "Clasificar contragolpes según los jugadores preestablecidos\n"
       "¿Mejorás desde la profundidad o desde la variabilidad?\n"
       "Ataques rápidos desde pelota parada en contra\n"
       "Los 3 pases clave: 1.er pase, post recuperación y entrada al pentágono\n"
       "Cuántas calles ocupar y cómo se clasifican los 1 contra 1"),
      ("Duelos y ocupación del área",
       "Duelos en espacios largos y cortos; de espalda, de frente y en diagonal\n"
       "Los 7 momentos de un 1 contra 1\n"
       "Las 5 formas de ocupar el área\n"
       "Alturas y anchuras del pentágono del gol\n"
       "Desmarques y 1 contra 1 dentro del área"),
      ("Segunda jugada y repliegue",
       "Coordinar la ocupación del área según la altura y anchura del pentágono\n"
       "Goles de segunda jugada y rebote\n"
       "Ejercicios para automatizar estos comportamientos\n"
       "Repliegue: qué ceder, qué neutralizar, bloque medio y bajo\n"
       "Marca al hombre o en zona; saltar u orientar")]),
    ("Estrategia", "¿Cómo armar un plan de partido?",
     "Del análisis del último partido al plan: estructura, dinámica y comprensión.",
     [("Los factores que definen un partido",
       "El juego como sistema complejo y los 5 factores que definen un partido\n"
       "Los 4 momentos del entrenador y los 8 momentos del juego para el plan\n"
       "Analizar el último partido y el proceso del equipo\n"
       "Los rasgos innegociables de tu identidad\n"
       "Las etapas del juego de Pep Guardiola y los 3 pasos: estructura, comprensión y dinámica"),
      ("El plan ofensivo y el saque de arco",
       "Estructura da orden, dinámica da desmarques, comprensión da libertad\n"
       "Superioridades, hombres libres, espacios libres, ventajas y duelos\n"
       "Superioridad cuantitativa, posicional, sistémica y cualitativa\n"
       "Saque de arco: cómo presiona el rival y cómo armar el propio\n"
       "Inicios: 1.er pase, juego interior, amplitud y profundidad"),
      ("Superioridades contra la última línea",
       "5vs4, 6vs4 y 6vs5: las formas más usadas\n"
       "Diferencia entre ventaja y superioridad; quién genera las primeras ventajas\n"
       "La conducción, un concepto que todos pueden aprender\n"
       "Iniciar con 3, 4 o 5 según la presión rival\n"
       "Distancias de los que inician y de la segunda línea"),
      ("Figuras geométricas para iniciar",
       "Alturas y distancias de la segunda línea y los entrelíneas\n"
       "¿Las ventajas por delante o por detrás de la línea que presiona?\n"
       "Triángulo vs 1, cuadrado vs 1-1, triángulo vs 2, cuadrado vs 2-1, línea de 4 vs 3\n"
       "Para qué sirven las figuras: referencias en un juego líquido\n"
       "Espacios de relación: achicar o agrandar la figura")]),
    ("Metodología", "¿Cómo crear juegos y driles según tu modelo de juego?",
     "Armar la semana, el día y los juegos según tu modelo y tus recursos.",
     [("La semana de entrenamiento",
       "Cómo se arma una semana y cómo se analizan los morfociclos\n"
       "Tipos de semana; identidad y estrategia: diferencia y porcentajes\n"
       "Días de identidad, estrategia, competencia interna, plan de partido, descanso y nivelación\n"
       "Para qué sirve el día de competencia interna"),
      ("Objetivos de la semana y métricas",
       "Combinar días y espacios\n"
       "Objetivos: recuperar, potenciar la identidad, aprender el plan, llegar óptimos\n"
       "Qué es un modelo de juego y qué momentos estimular\n"
       "Variables de GPS y metros por jugador; mismo juego, otras métricas\n"
       "Entornos amables y perversos según David Epstein"),
      ("Crear los juegos y armar el 11",
       "Modelos de enseñanza en la educación y en el fútbol\n"
       "Cómo crear los juegos y la ley de oposición de Rubén Magnano\n"
       "Oposiciones: sparring, suplentes, mezclado, por líneas, rotando, amistoso\n"
       "Estrategias para armar un 11\n"
       "Los 3 estados de ánimo de un equipo según Julio Velasco"),
      ("Del ejercicio analítico al juego sistémico",
       "Ejercicio analítico vs juego sistémico; intensidad lúdica vs física\n"
       "Conectividad, pintar el terreno y los distintos reinicios\n"
       "Los 5 juegos: de inespecífico a específico con modelo, estructuras y plan\n"
       "Juegos según lo estratégico: conceptos, estructuras, situaciones, objetivos, caos\n"
       "La complejidad aumentada según Germán Castaño")]),
    ("Comunicación", "Comunicación: generar acuerdos, convencer, enseñar y motivar",
     "Escuchar, acompañar, preguntar, direccionar, callar y generar debates.",
     [("Clase 1", ""), ("Clase 2", ""), ("Clase 3", ""), ("Clase 4", "")]),
]

# Temas generales de los módulos cuyo detalle clase por clase todavía no está armado
TEMAS_GENERALES = {
    8: ["Las 7 charlas de un DT: individuales, grupales, de plan de partido, de entretiempo, "
        "post partido y con los dirigentes",
        "Cómo crear cada charla: qué analizar, qué buscar y cuál es su base",
        "Cómo ser un buen comunicador y un «nivelador de emociones»",
        "Cómo armar historias breves para generar impacto",
        "Los 5 niveles del saber escuchar",
        "Cómo manejar las conversaciones difíciles"],
}

# Regalos en PDF (se suben desde el panel cuando estén; hasta entonces no aparece el botón de leer).
REGALO_PRIMER_CUATRIMESTRE = "100 sesiones de entrenamiento"
REGALO_SEGUNDO_CUATRIMESTRE = "Acompañando al líder"

# Ficha del profe, según su currículum (confirmado por Mateo el 23/12/2026). ENID va primero:
# Leonardo aparece como fundador y docente, no como dueño de "sus" cursos. Solo se completa si
# está vacía, así lo que se edite desde el panel no se pisa.
PROFE_TITULO = "Fundador y docente de ENID · Asistente técnico de la Selección de Nicaragua"
PROFE_BIO = (
    "Asistente técnico de Juan Cruz Real en la Selección de Nicaragua desde marzo de 2026. Ya había "
    "trabajado con él en Universidad de Concepción (Chile) y en América de Cali, donde fueron campeones de "
    "la liga colombiana 2020 y recibieron el premio al mejor cuerpo técnico de Colombia.\n"
    "En Belgrano de Córdoba fue asistente de Ricardo Zielinski (2012-2014), a cargo del área metodológica "
    "y audiovisual; entrenador de la Cuarta de AFA (2014-2019) y asistente de Norberto Fernández en la "
    "Reserva (2022-2025, subcampeón 2023), con tres interinatos en el primer equipo. También fue asistente de "
    "Walter Erviti en Atlanta (2021-2022).\n"
    "Es docente de Metodología, Táctica y Estrategia en los cursos de entrenador Licencia PRO, A, B y C de "
    "CONMEBOL y entrenador recibido en ATFA. Escribió «Equipos con identidad» (2020), "
    "«Juego de superioridades» (2022) y «Líder con identidad» (2026)."
)

PACKS = [
    # (nombre, descripción, precio, módulos (1-based), vendible hasta, acceso hasta, libro de regalo)
    ("Programa completo", "Los 8 módulos en vivo, de febrero a septiembre de 2027. Incluye los dos regalos en PDF: 100 sesiones de entrenamiento y el libro «Acompañando al líder».", Decimal("500000"),
     range(1, 9), None, (2027, 11, 30), None),
    ("Primer cuatrimestre", "Módulos 1 al 4 (febrero a mayo). Incluye de regalo un PDF con 100 sesiones de entrenamiento.",
     Decimal("350000"), range(1, 5), None, (2027, 7, 31), REGALO_PRIMER_CUATRIMESTRE),
    ("Segundo cuatrimestre", "Módulos 5 al 8 (junio a septiembre). Incluye de regalo el libro «Acompañando al líder» en PDF.",
     Decimal("350000"), range(5, 9), None, (2027, 11, 30), REGALO_SEGUNDO_CUATRIMESTRE),
]


LIBROS = [
    # (título, autor y año, tema, descripción, tapa en static/img/libros). Las descripciones salen de las tapas.
    ("Líder con identidad", "Leonardo Felicia y Andrés Rodríguez · 2026", "Liderazgo",
     "Principios para dirigir con propósito, construir equipo y dejar huella. Un entrenador y un psicólogo deportivo.",
     "lider-con-identidad.jpg"),
    ("Juego de superioridades", "Leonardo Felicia · 2022", "Táctica", "¿Cómo lo logra Guardiola?",
     "juego-de-superioridades.jpg"),
    ("Equipos con identidad", "Leonardo Felicia · 2020", "Táctica",
     "Principios del juego y su aplicación práctica: Guardiola, Bielsa y Simeone.", "equipos-con-identidad.jpg"),
    ("Acompañando al líder", "Leonardo Felicia", "Liderazgo",
     "Viene de regalo, en PDF, con el segundo cuatrimestre y con el programa completo.", None),
]


def miercoles_del_mes(anio, mes, cantidad=4):
    """Los primeros `cantidad` miércoles del mes, a la hora del vivo."""
    dia = date(anio, mes, 1)
    dia += timedelta(days=(2 - dia.weekday()) % 7)
    return [datetime(dia.year, dia.month, dia.day, HORA_VIVO) + timedelta(weeks=k) for k in range(cantidad)]


def _profe():
    return db.session.execute(
        db.select(Usuario).where(Usuario.es_profesor.is_(True), Usuario.nombre.ilike("%Leonardo%Felicia%"))
    ).scalars().first()


def cargar_modulos(precio=PRECIO_MODULO):
    """Crea o actualiza los 8 módulos en vivo. Devuelve la lista de cursos en orden."""
    profe = _profe()
    if profe:
        profe.titulo_profesional = profe.titulo_profesional or PROFE_TITULO
        profe.bio = profe.bio or PROFE_BIO
    cursos = []
    for numero, (area, nombre, descripcion, clases) in enumerate(MODULOS, 1):
        fechas = miercoles_del_mes(ANIO, PRIMER_MES + numero - 1, len(clases))
        curso = db.session.execute(
            db.select(Curso).where(Curso.modalidad == "vivo", Curso.numero == numero)
        ).scalars().first()
        if curso is None:
            curso = Curso(modalidad="vivo", numero=numero, precio=precio)
            db.session.add(curso)
        curso.nombre = nombre[:120]
        curso.descripcion = f"{area} · {descripcion}"[:300]
        curso.minutos_por_clase = MINUTOS_POR_CLASE
        curso.fecha = fechas[0]
        if profe and profe not in curso.profesores:
            curso.profesores.append(profe)
        db.session.flush()

        existentes = {c.orden: c for c in curso.clases}
        for orden, ((titulo, temas), fecha) in enumerate(zip(clases, fechas), 1):
            clase = existentes.get(orden)
            if clase is None:
                clase = Clase(curso_id=curso.id, orden=orden)
                db.session.add(clase)
            clase.titulo = titulo if titulo.startswith("Clase ") else f"Clase {orden} · {titulo}"
            clase.descripcion = temas[:500] or None
            clase.fecha = fecha

        ficha = curso.ficha or FichaVenta(curso=curso)
        ficha.dirigido_a = ficha.dirigido_a or DIRIGIDO
        ficha.certificado = True
        ficha.presentacion = ficha.presentacion or (
            f"{descripcion}\n{len(clases)} clases en vivo de {MINUTOS_POR_CLASE} minutos por Google Meet, "
            f"los miércoles a las {HORA_VIVO} h (Argentina). Si no podés estar, la clase queda grabada en la web.")
        ficha.objetivos = "\n".join(TEMAS_GENERALES.get(numero) or [t for t, _ in clases if not t.startswith("Clase ")])
        db.session.add(ficha)
        cursos.append(curso)
    db.session.flush()
    return cursos


def cargar_packs(cursos):
    """Crea los packs que falten (por nombre). No cambia precios de packs que ya existen."""
    creados = 0
    for orden, (nombre, descripcion, precio, numeros, vendible, acceso, libro) in enumerate(PACKS, 1):
        pack = db.session.execute(db.select(Pack).where(Pack.nombre == nombre)).scalar_one_or_none()
        if pack is not None:
            if libro and not pack.libro_regalo:
                pack.libro_regalo = libro
            continue
        pack = Pack(nombre=nombre, descripcion=descripcion, precio=precio, publicada=True, orden=orden,
                    cursos=[cursos[n - 1] for n in numeros], acceso_hasta=datetime(*acceso, 23, 59),
                    libro_regalo=libro)
        db.session.add(pack)
        db.session.add(FichaVenta(pack=pack, dirigido_a=DIRIGIDO, certificado=True,
                                  presentacion=PRESENTACION_PROGRAMA))
        creados += 1
    return creados


def cargar_libros():
    """Carga una sola vez los libros de Leonardo. Después se editan (o se borran) desde el panel."""
    if db.session.get(Ajuste, "libros_cargados"):
        return 0
    ya_estan = {t.casefold() for t in db.session.execute(db.select(Libro.titulo)).scalars()}
    creados = 0
    for orden, (titulo, autor, tema, descripcion, tapa) in enumerate(LIBROS, 1):
        if titulo.casefold() in ya_estan:
            continue
        imagen = None
        if tapa:
            with open(os.path.join(current_app.static_folder, "img", "libros", tapa), "rb") as archivo:
                datos, mimetype, ancho, alto = procesar_imagen(archivo, max_lado=800)
            imagen = Imagen(nombre=tapa, mimetype=mimetype, datos=datos, ancho=ancho, alto=alto)
        db.session.add(Libro(titulo=titulo, autor=autor, tema=tema, descripcion=descripcion, url="",
                             imagen=imagen, orden=orden, del_entrenador=True))
        creados += 1
    db.session.add(Ajuste(clave="libros_cargados", valor="1"))
    return creados


def cargar_datos_sitio(pisar=False):
    """Completa titular, CUIT, domicilio, mail y redes. Sin `pisar`, solo llena los vacíos."""
    actuales = ajustes_sitio()
    nuevos = {k: v for k, v in DATOS_SITIO.items() if pisar or not (actuales.get(k) or "").strip()}
    if nuevos:
        guardar_ajustes(nuevos)
    return sorted(nuevos)


def cargar_todo(pisar_sitio=False, con_packs=True):
    cursos = cargar_modulos()
    packs = cargar_packs(cursos) if con_packs else 0
    cargar_libros()
    db.session.commit()
    campos = cargar_datos_sitio(pisar=pisar_sitio)
    return cursos, packs, campos


@bp.cli.command("cargar")
@click.option("--pisar-datos", is_flag=True, help="Reemplaza también los datos del sitio que ya estaban cargados.")
@click.option("--sin-packs", is_flag=True, help="No crea los packs (programa completo y cuatrimestres).")
def cargar(pisar_datos, sin_packs):
    """Carga el programa 2027: 8 módulos con su temario, fechas, packs y datos legales."""
    cursos, packs, campos = cargar_todo(pisar_sitio=pisar_datos, con_packs=not sin_packs)
    click.echo(f"Módulos listos: {len(cursos)} (del {cursos[0].fecha:%d/%m/%Y} al {cursos[-1].clases[-1].fecha:%d/%m/%Y}).")
    click.echo(f"Packs nuevos: {packs}.")
    click.echo("Datos del sitio completados: " + (", ".join(campos) if campos else "ninguno (ya estaban)."))
    from demo import _crear_admin_desde_entorno  # el mismo alta de admin que usa la demo
    email = _crear_admin_desde_entorno()
    if email:
        click.echo(f"Administrador listo: {email}")
