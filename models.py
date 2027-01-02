import re
import unicodedata
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from db import db
from sqlalchemy import UniqueConstraint

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

# Argentina no tiene horario de verano: UTC-3 todo el año.
# Las fechas de las clases se cargan y se muestran en hora de Argentina.
ZONA_ARGENTINA = timezone(timedelta(hours=-3))

# Cuánto se considera que dura una clase en vivo (para mostrar "en vivo ahora")
DURACION_CLASE = timedelta(hours=2)

# Las cápsulas pregrabadas se ven durante 4 meses desde que se acredita el pago
MESES_CAPSULA = 4
# Quien compra un pack tarde (ya empezado) tiene al menos estos meses desde el pago para ver las grabaciones
MESES_COMPRA_TARDIA = 4
# Un módulo suelto: cada clase se ve estos días desde que se dio o desde la compra, lo que sea más tarde
DIAS_CLASE_SUELTA = 30


def sumar_meses(fecha, meses):
    """Misma fecha N meses después (si el día no existe, el último del mes: 31/10 + 4 = 28/2)."""
    mes = fecha.month - 1 + meses
    anio, mes = fecha.year + mes // 12, mes % 12 + 1
    siguiente = datetime(anio + (mes == 12), mes % 12 + 1, 1)
    ultimo_dia = (siguiente - timedelta(days=1)).day
    return fecha.replace(year=anio, month=mes, day=min(fecha.day, ultimo_dia))


MODALIDADES = {
    "vivo": "En vivo",
    "capsula": "Cápsula pregrabada",
}


def ahora_argentina():
    return datetime.now(ZONA_ARGENTINA).replace(tzinfo=None)


# Cómo llegó el acceso cuando lo da el dueño a mano
MEDIOS_ACCESO = [
    ("paypal", "PayPal"),
    ("transferencia", "Transferencia"),
    ("efectivo", "Efectivo"),
    ("beca", "Beca o regalo"),
    ("importado", "Importado de una lista"),
    ("otro", "Otro"),
]
NOMBRE_MEDIO = dict(MEDIOS_ACCESO)


def monto_manual(curso, medio):
    """Importe de un acceso dado a mano: el precio del curso, salvo beca o regalo, que no se cobra
    (así no infla lo cobrado ni cuenta como alumno que pagó)."""
    return Decimal("0") if medio == "beca" else curso.precio


# Qué profes dictan cada curso (un curso puede tener varios y un profe varios cursos)
curso_profesores = db.Table(
    "curso_profesores",
    db.Column("curso_id", db.Integer, db.ForeignKey("cursos.id", ondelete="CASCADE"), primary_key=True),
    db.Column("usuario_id", db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True),
)

pack_cursos = db.Table(
    "pack_cursos",
    db.Column("pack_id", db.Integer, db.ForeignKey("packs.id", ondelete="CASCADE"), primary_key=True),
    db.Column("curso_id", db.Integer, db.ForeignKey("cursos.id", ondelete="CASCADE"), primary_key=True),
)


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    es_admin = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false()
    )
    # Profesor: puede cargar módulos, clases y partes de los cursos que dicta
    es_profesor = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false()
    )
    # Perfil público del profe (página /profesores y ficha de cada curso)
    titulo_profesional = db.Column(db.String(160))
    bio = db.Column(db.String(1500))
    foto_id = db.Column(db.Integer, db.ForeignKey("imagenes.id", ondelete="SET NULL"))
    creado_en = db.Column(db.DateTime, default=ahora_argentina)
    ultimo_ingreso = db.Column(db.DateTime)
    # Recordatorios de clases y avisos de novedades (los mails de pagos y de cuenta siempre salen)
    avisos_email = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=db.true()
    )

    inscripciones = db.relationship(
        "Inscripcion",
        back_populates="usuario"
    )
    cursos_dictados = db.relationship(
        "Curso",
        secondary=curso_profesores,
        back_populates="profesores",
        order_by="Curso.id"
    )

    suscripciones = db.relationship(
        "Suscripcion",
        back_populates="usuario",
        order_by="Suscripcion.id.desc()"
    )

    @property
    def membresia_activa(self):
        """La suscripción que hoy le da acceso a todos los cursos, o None."""
        return next((s for s in self.suscripciones if s.da_acceso()), None)

    def dicta(self, curso):
        return self.es_profesor and any(c.id == curso.id for c in self.cursos_dictados)

    def establecer_password(self, password):
        self.password_hash = generate_password_hash(password)

    def verificar_password(self, password):
        return check_password_hash(self.password_hash, password)
    
class Curso(db.Model):
    __tablename__ = "cursos"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    descripcion = db.Column(db.String(300))
    precio = db.Column(db.Numeric(10, 2), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    publicada = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    modalidad = db.Column(db.String(20), nullable=False, default="vivo", server_default="vivo")
    # Material pregrabado que la portada presenta aparte, como «Nuestra última adición»
    destacada = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    minutos_por_clase = db.Column(db.Integer)
    numero = db.Column(db.Integer)
    # Legado: antes un curso tenía una sola clase. Ahora van en la tabla "clases"
    # (la migración copió estos datos). Ya no se usan; se conservan para no perder nada.
    meet_link = db.Column(db.String(300))
    fecha = db.Column(db.DateTime)
    grabacion = db.Column(db.String(300))

    inscripciones = db.relationship("Inscripcion", back_populates="curso")
    packs = db.relationship("Pack", secondary=pack_cursos, back_populates="cursos")
    ficha = db.relationship("FichaVenta", back_populates="curso", uselist=False, cascade="all, delete-orphan")
    profesores = db.relationship(
        "Usuario",
        secondary=curso_profesores,
        back_populates="cursos_dictados",
        order_by="Usuario.nombre"
    )
    modulos = db.relationship(
        "Modulo",
        back_populates="curso",
        cascade="all, delete-orphan",
        order_by="Modulo.orden, Modulo.id"
    )
    trabajo = db.relationship("TrabajoPractico", back_populates="curso", uselist=False, cascade="all, delete-orphan")
    clases = db.relationship(
        "Clase",
        back_populates="curso",
        cascade="all, delete-orphan",
        order_by="Clase.orden, Clase.id"
    )


class Clase(db.Model):
    """Una clase de un curso: en vivo (Meet + fecha) y/o grabada (link al video)."""
    __tablename__ = "clases"

    id = db.Column(db.Integer, primary_key=True)
    curso_id = db.Column(db.Integer, db.ForeignKey("cursos.id"), nullable=False)
    # Opcional: las clases sin módulo se muestran juntas al final
    modulo_id = db.Column(db.Integer, db.ForeignKey("modulos.id", ondelete="SET NULL"))
    titulo = db.Column(db.String(160), nullable=False)
    descripcion = db.Column(db.String(500))
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    fecha = db.Column(db.DateTime)
    meet_link = db.Column(db.String(300))
    grabacion = db.Column(db.String(300))
    publicada = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=db.true()
    )
    gratis = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    curso = db.relationship("Curso", back_populates="clases")
    modulo = db.relationship("Modulo", back_populates="clases")
    envios = db.relationship("EnvioAviso", cascade="all, delete-orphan")
    partes = db.relationship(
        "Parte",
        back_populates="clase",
        cascade="all, delete-orphan",
        order_by="Parte.orden, Parte.id"
    )
    recursos = db.relationship(
        "Recurso",
        back_populates="clase",
        cascade="all, delete-orphan",
        order_by="Recurso.orden, Recurso.id"
    )
    progresos = db.relationship("Progreso", cascade="all, delete-orphan")

    def estado(self, ahora=None):
        """grabada | en_curso | proxima | esperando_grabacion | sin_contenido"""
        ahora = ahora or ahora_argentina()
        if self.grabacion:
            return "grabada"
        if self.meet_link:
            if self.fecha is None or ahora < self.fecha:
                return "proxima"
            if ahora <= self.fecha + DURACION_CLASE:
                return "en_curso"
            return "esperando_grabacion"
        return "sin_contenido"


class Modulo(db.Model):
    """Agrupa clases de un curso (Módulo 1: Táctica, Módulo 2: Preparación física...)."""
    __tablename__ = "modulos"

    id = db.Column(db.Integer, primary_key=True)
    curso_id = db.Column(db.Integer, db.ForeignKey("cursos.id"), nullable=False)
    titulo = db.Column(db.String(160), nullable=False)
    descripcion = db.Column(db.String(500))
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")

    curso = db.relationship("Curso", back_populates="modulos")
    clases = db.relationship("Clase", back_populates="modulo", order_by="Clase.orden, Clase.id")


class Parte(db.Model):
    """Un video dentro de una clase, como los capítulos de una lista de YouTube."""
    __tablename__ = "partes"

    id = db.Column(db.Integer, primary_key=True)
    clase_id = db.Column(db.Integer, db.ForeignKey("clases.id", ondelete="CASCADE"), nullable=False)
    titulo = db.Column(db.String(160), nullable=False)
    video_url = db.Column(db.String(300))
    duracion_min = db.Column(db.Integer)
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")

    clase = db.relationship("Clase", back_populates="partes")
    progresos = db.relationship("Progreso", cascade="all, delete-orphan")


class Recurso(db.Model):
    """Material ordenado de una clase: video, enlace, imagen, archivo o texto."""
    __tablename__ = "recursos"

    id = db.Column(db.Integer, primary_key=True)
    clase_id = db.Column(db.Integer, db.ForeignKey("clases.id", ondelete="CASCADE"), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)
    titulo = db.Column(db.String(160), nullable=False)
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    url = db.Column(db.String(1000))
    texto = db.Column(db.Text)
    imagen_id = db.Column(db.Integer, db.ForeignKey("imagenes.id", ondelete="SET NULL"))
    archivo_nombre = db.Column(db.String(255))
    archivo_mimetype = db.Column(db.String(120))
    archivo_datos = db.Column(db.LargeBinary)

    clase = db.relationship("Clase", back_populates="recursos")
    imagen = db.relationship("Imagen")
    capitulos = db.relationship(
        "CapituloVideo",
        back_populates="recurso",
        cascade="all, delete-orphan",
        order_by="CapituloVideo.orden, CapituloVideo.id"
    )
    entradas = db.relationship(
        "EntradaTema",
        back_populates="recurso",
        cascade="all, delete-orphan",
        order_by="EntradaTema.orden, EntradaTema.id"
    )


class TrabajoPractico(db.Model):
    """El TP de un módulo. Mientras no está publicado, los alumnos no lo ven."""
    __tablename__ = "trabajos_practicos"

    id = db.Column(db.Integer, primary_key=True)
    curso_id = db.Column(db.Integer, db.ForeignKey("cursos.id", ondelete="CASCADE"), nullable=False, unique=True)
    consigna = db.Column(db.Text)
    archivo_nombre = db.Column(db.String(255))
    archivo_mimetype = db.Column(db.String(120))
    archivo_datos = db.deferred(db.Column(db.LargeBinary))
    publicado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    curso = db.relationship("Curso", back_populates="trabajo")

    @property
    def vacio(self):
        return not self.consigna and not self.archivo_nombre


class CapituloVideo(db.Model):
    """Punto de inicio de un capítulo dentro de un recurso de video, en segundos."""
    __tablename__ = "capitulos_video"
    __table_args__ = (db.CheckConstraint("segundos >= 0", name="ck_capitulo_segundos_no_negativos"),)

    id = db.Column(db.Integer, primary_key=True)
    recurso_id = db.Column(db.Integer, db.ForeignKey("recursos.id", ondelete="CASCADE"), nullable=False)
    titulo = db.Column(db.String(160), nullable=False)
    segundos = db.Column(db.Integer, nullable=False)
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")

    recurso = db.relationship("Recurso", back_populates="capitulos")


class EntradaTema(db.Model):
    """Una línea del índice interactivo: un tema y dónde está dentro del recurso."""
    __tablename__ = "entradas_tema"

    id = db.Column(db.Integer, primary_key=True)
    recurso_id = db.Column(db.Integer, db.ForeignKey("recursos.id", ondelete="CASCADE"), nullable=False)
    tema = db.Column(db.String(80), nullable=False)
    detalle = db.Column(db.String(160))
    # Página si es un PDF, segundos si es un video; 0 = desde el principio
    desde = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")

    recurso = db.relationship("Recurso", back_populates="entradas")


class ContenidoSitio(db.Model):
    """Contenido editable agrupado por sección y clave, para la página principal."""
    __tablename__ = "contenido_sitio"
    __table_args__ = (UniqueConstraint("seccion", "clave", name="uq_contenido_sitio_seccion_clave"),)

    id = db.Column(db.Integer, primary_key=True)
    seccion = db.Column(db.String(80), nullable=False)
    clave = db.Column(db.String(120), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default="texto", server_default="texto")
    valor = db.Column(db.Text)
    imagen_id = db.Column(db.Integer, db.ForeignKey("imagenes.id", ondelete="SET NULL"))

    imagen = db.relationship("Imagen")


class Progreso(db.Model):
    """Lo que un alumno marcó como visto: una parte, o la clase entera si no tiene partes."""
    __tablename__ = "progresos"
    __table_args__ = (UniqueConstraint("usuario_id", "clase_id", "parte_id", name="uq_progreso"),)

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    clase_id = db.Column(db.Integer, db.ForeignKey("clases.id", ondelete="CASCADE"), nullable=False)
    parte_id = db.Column(db.Integer, db.ForeignKey("partes.id", ondelete="CASCADE"))
    completado_en = db.Column(db.DateTime, default=ahora_argentina)


class Pack(db.Model):
    __tablename__ = "packs"
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False, unique=True)
    descripcion = db.Column(db.String(500))
    precio = db.Column(db.Numeric(10, 2), nullable=False)
    publicada = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    vendible_hasta = db.Column(db.DateTime)
    acceso_hasta = db.Column(db.DateTime)
    # Libro de regalo en PDF: lo lee en su cuenta quien compró el pack (protegido, sin descarga)
    libro_regalo = db.Column(db.String(160))
    libro_archivo_id = db.Column(db.Integer, db.ForeignKey("archivos.id", ondelete="SET NULL"))
    libro_archivo = db.relationship("Archivo", foreign_keys=[libro_archivo_id])
    cursos = db.relationship("Curso", secondary=pack_cursos, back_populates="packs", order_by="Curso.numero")
    inscripciones = db.relationship("Inscripcion", back_populates="pack")
    ficha = db.relationship("FichaVenta", back_populates="pack", uselist=False, cascade="all, delete-orphan")

    def regalos(self):
        """Packs cuyo regalo en PDF viene con este: el propio y el de cada pack más chico que
        está contenido en este (el anual trae los regalos de los dos cuatrimestres). Así el PDF
        se sube una sola vez, en el pack que lo regala."""
        propios = {c.id for c in self.cursos}
        incluidos = [p for p in db.session.execute(db.select(Pack).where(
            Pack.id != self.id, Pack.libro_regalo.is_not(None))).scalars()
            if p.cursos and {c.id for c in p.cursos} < propios]
        incluidos.sort(key=lambda p: (p.orden or 0, p.id))
        return ([self] if self.libro_regalo else []) + incluidos


class Archivo(db.Model):
    """PDF subido desde el panel (dossier o muestra gratis). Va en la base, como las fotos."""
    __tablename__ = "archivos"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(160))
    mimetype = db.Column(db.String(60), nullable=False, default="application/pdf")
    datos = db.Column(db.LargeBinary, nullable=False)
    paginas = db.Column(db.Integer)
    creado_en = db.Column(db.DateTime, default=ahora_argentina)


class FichaVenta(db.Model):
    """Lo que se muestra antes de pagar: de qué trata, objetivos, a quién va dirigido,
    certificado, dossier y material gratis. Una por curso o por pack."""
    __tablename__ = "fichas_venta"
    __table_args__ = (db.CheckConstraint("(curso_id IS NOT NULL AND pack_id IS NULL) OR (curso_id IS NULL AND pack_id IS NOT NULL)", name="ck_ficha_curso_o_pack"),)

    id = db.Column(db.Integer, primary_key=True)
    curso_id = db.Column(db.Integer, db.ForeignKey("cursos.id", ondelete="CASCADE"), unique=True)
    pack_id = db.Column(db.Integer, db.ForeignKey("packs.id", ondelete="CASCADE"), unique=True)
    presentacion = db.Column(db.Text)
    objetivos = db.Column(db.Text)       # una línea por objetivo
    dirigido_a = db.Column(db.Text)
    certificado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    certificado_texto = db.Column(db.String(300))
    dossier_id = db.Column(db.Integer, db.ForeignKey("archivos.id", ondelete="SET NULL"))
    muestra_id = db.Column(db.Integer, db.ForeignKey("archivos.id", ondelete="SET NULL"))
    muestra_titulo = db.Column(db.String(160))

    curso = db.relationship("Curso", back_populates="ficha")
    pack = db.relationship("Pack", back_populates="ficha")
    dossier = db.relationship("Archivo", foreign_keys=[dossier_id])
    muestra = db.relationship("Archivo", foreign_keys=[muestra_id])

    @property
    def lista_objetivos(self):
        return [linea.strip(" -•\t") for linea in (self.objetivos or "").splitlines() if linea.strip(" -•\t")]


class Interesado(db.Model):
    """Quien dejó nombre, email y teléfono para bajar el dossier o la muestra gratis."""
    __tablename__ = "interesados"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False, index=True)
    telefono = db.Column(db.String(40), nullable=False)
    curso_id = db.Column(db.Integer, db.ForeignKey("cursos.id", ondelete="SET NULL"))
    pack_id = db.Column(db.Integer, db.ForeignKey("packs.id", ondelete="SET NULL"))
    creado_en = db.Column(db.DateTime, default=ahora_argentina)

    curso = db.relationship("Curso")
    pack = db.relationship("Pack")

    @property
    def producto_nombre(self):
        return self.pack.nombre if self.pack is not None else (self.curso.nombre if self.curso is not None else "General")


class Inscripcion(db.Model):
    __tablename__ = "inscripciones"
    __table_args__ = (db.CheckConstraint("(curso_id IS NOT NULL AND pack_id IS NULL) OR (curso_id IS NULL AND pack_id IS NOT NULL)", name="ck_inscripcion_curso_o_pack"),)

    id = db.Column(db.Integer, primary_key=True)
    curso_id = db.Column(db.Integer, db.ForeignKey("cursos.id"), nullable=True)
    pack_id = db.Column(db.Integer, db.ForeignKey("packs.id"), nullable=True)
    alumno_nombre = db.Column(db.String(120), nullable=False)
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    estado = db.Column(db.String(20), default="pendiente", nullable=False)
    origen = db.Column(
        db.String(20),
        default="web",
        server_default="web",
        nullable=False
    )
    creado_en = db.Column(db.DateTime, default=ahora_argentina)
    pagado_en = db.Column(db.DateTime)
    # Solo para accesos dados a mano: medio de pago (ver MEDIOS_ACCESO) y una nota libre
    medio = db.Column(db.String(30))
    nota = db.Column(db.String(200))

    curso = db.relationship("Curso", back_populates="inscripciones")
    pack = db.relationship("Pack", back_populates="inscripciones")
    usuario = db.relationship("Usuario", back_populates="inscripciones")
    
    pagos = db.relationship(
        "Pago",
        back_populates="inscripcion",
        cascade="all, delete-orphan"
    )
    
    usuario_id = db.Column(
    db.Integer,
    db.ForeignKey("usuarios.id"),
    nullable=True
    )

    @property
    def vence_el(self):
        """Las cápsulas se ven MESES_CAPSULA meses desde el pago (o desde el alta manual)."""
        if self.curso is None or self.curso.modalidad != "capsula":
            return None
        inicio = self.pagado_en or self.creado_en
        return sumar_meses(inicio, MESES_CAPSULA) if inicio else None

    @property
    def inicio(self):
        """Cuándo empezó: el pago acreditado o, si se dio a mano, el alta."""
        return self.pagado_en or self.creado_en

    def acceso_pack_hasta(self):
        """Fin del acceso a un pack: la fecha del pack, o MESES_COMPRA_TARDIA desde la compra si es más tarde.

        Así quien se anota con el programa ya empezado ve las grabaciones de lo que ya se dio."""
        if self.pack is None or self.pack.acceso_hasta is None:
            return None
        if self.inicio is None:
            return self.pack.acceso_hasta
        return max(self.pack.acceso_hasta, sumar_meses(self.inicio, MESES_COMPRA_TARDIA))

    def limite_clase_suelta(self, fecha_clase):
        """Hasta cuándo se ve una clase de un módulo comprado suelto (None = sin límite)."""
        base = max((f for f in (fecha_clase, self.inicio) if f), default=None)
        return base + timedelta(days=DIAS_CLASE_SUELTA) if fecha_clase and base else None

    def tiene_acceso(self, ahora=None):
        if self.estado != "pagada" and self.origen != "manual":
            return False
        vence = self.vence_el
        return vence is None or (ahora or ahora_argentina()) <= vence

    @property
    def producto_nombre(self):
        return self.pack.nombre if self.pack is not None else (self.curso.nombre if self.curso is not None else "Producto eliminado")

    @property
    def medio_legible(self):
        if self.origen == "web":
            return "Mercado Pago"
        return NOMBRE_MEDIO.get(self.medio, "A mano")
    
class PlanMembresia(db.Model):
    """Membresía mensual: con una suscripción activa el alumno entra a todos los cursos."""
    __tablename__ = "planes_membresia"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False, default="Membresía ENID")
    descripcion = db.Column(db.String(500))
    precio = db.Column(db.Numeric(10, 2), nullable=False)
    activo = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())


# Estados de una suscripción (los de Mercado Pago: pending, authorized, paused, cancelled)
ESTADOS_SUSCRIPCION = {
    "pending": "Esperando el primer pago",
    "authorized": "Activa",
    "paused": "Pausada",
    "cancelled": "Cancelada",
}


class Suscripcion(db.Model):
    """Suscripción de un usuario a la membresía (preapproval de Mercado Pago)."""
    __tablename__ = "suscripciones"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey("planes_membresia.id"), nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="pending", server_default="pending")
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    mp_preapproval_id = db.Column(db.String(80), unique=True)
    creado_en = db.Column(db.DateTime, default=ahora_argentina)
    actualizado_en = db.Column(db.DateTime, default=ahora_argentina, onupdate=ahora_argentina)
    proximo_cobro = db.Column(db.DateTime)
    # Al cancelar, conserva el acceso hasta el final del mes ya pagado
    acceso_hasta = db.Column(db.DateTime)

    usuario = db.relationship("Usuario", back_populates="suscripciones")
    plan = db.relationship("PlanMembresia")

    def da_acceso(self, ahora=None):
        if self.estado == "authorized":
            return True
        ahora = ahora or ahora_argentina()
        return self.acceso_hasta is not None and ahora < self.acceso_hasta

    @property
    def estado_legible(self):
        return ESTADOS_SUSCRIPCION.get(self.estado, self.estado)


class Pago(db.Model):
    __tablename__ = "pagos"

    id = db.Column(db.Integer, primary_key=True)
    inscripcion_id = db.Column(
        db.Integer,
        db.ForeignKey("inscripciones.id"),
        nullable=False
    )
    proveedor = db.Column(
        db.String(30),
        default="mercado_pago",
        nullable=False
    )
    preferencia_id = db.Column(db.String(100))
    pago_externo_id = db.Column(db.String(100))
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    moneda = db.Column(db.String(3), default="ARS", nullable=False)
    estado = db.Column(db.String(30), default="pendiente", nullable=False)

    inscripcion = db.relationship("Inscripcion", back_populates="pagos")


# ---------------------------------------------------------------------------
# Contenido del sitio (editable desde el panel del dueño)
# ---------------------------------------------------------------------------

class Imagen(db.Model):
    """Foto subida desde el panel. Se guarda en la base para que viaje con los backups
    y no dependa del disco del hosting."""
    __tablename__ = "imagenes"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(160))
    mimetype = db.Column(db.String(40), nullable=False)
    datos = db.Column(db.LargeBinary, nullable=False)
    ancho = db.Column(db.Integer)
    alto = db.Column(db.Integer)
    creado_en = db.Column(db.DateTime, default=ahora_argentina)


class Foto(db.Model):
    """Una foto de la galería de la portada."""
    __tablename__ = "fotos"

    id = db.Column(db.Integer, primary_key=True)
    imagen_id = db.Column(db.Integer, db.ForeignKey("imagenes.id"), nullable=False)
    pie = db.Column(db.String(160))
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    visible = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())

    imagen = db.relationship("Imagen")


class Testimonio(db.Model):
    __tablename__ = "testimonios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    detalle = db.Column(db.String(160))
    texto = db.Column(db.String(1200), nullable=False)
    # Parte textual de `texto` que rota en la portada; vacío = se elige sola (ver fragmento)
    destacado = db.Column(db.String(300))
    # Pocas palabras, también textuales, que en la portada se leen en grande
    titular = db.Column(db.String(90))
    imagen_id = db.Column(db.Integer, db.ForeignKey("imagenes.id"), nullable=True)
    # Recorte de la cara para el círculo chico; vacío = se usa la foto grande
    cara_id = db.Column(db.Integer, db.ForeignKey("imagenes.id", name="fk_testimonios_cara_id"), nullable=True)
    video_url = db.Column(db.String(300))
    # La persona autorizó publicar su nombre, texto, foto y video. Sin esto no sale en la portada.
    permiso = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    visible = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())

    imagen = db.relationship("Imagen", foreign_keys=[imagen_id])

    LARGO_FRAGMENTO = 280

    @property
    def fragmento(self):
        """Lo que se lee en la portada: la frase elegida, o las primeras oraciones que entren.

        Siempre son palabras de la persona, en su orden: se recorta, nunca se resume.
        """
        if self.destacado:
            return self.destacado
        texto = " ".join(self.texto.split())
        if len(texto) <= self.LARGO_FRAGMENTO:
            return texto
        fragmento = ""
        for oracion in re.split(r"(?<=[.!?…])\s+", texto):
            if len(fragmento) + len(oracion) + 1 > self.LARGO_FRAGMENTO:
                break
            fragmento = f"{fragmento} {oracion}".strip()
        return fragmento or texto[:self.LARGO_FRAGMENTO].rsplit(" ", 1)[0] + "…"

    @property
    def recortado(self):
        """True si en la portada falta parte del texto (y hace falta «Leer completo»)."""
        return self.fragmento != " ".join(self.texto.split())


class PreguntaFrecuente(db.Model):
    __tablename__ = "preguntas"

    id = db.Column(db.Integer, primary_key=True)
    pregunta = db.Column(db.String(200), nullable=False)
    respuesta = db.Column(db.String(1200), nullable=False)
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    visible = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())


class Ajuste(db.Model):
    """Textos y datos sueltos del sitio (nombre del entrenador, WhatsApp, datos legales...)."""
    __tablename__ = "ajustes"

    clave = db.Column(db.String(60), primary_key=True)
    valor = db.Column(db.Text)


# ---------------------------------------------------------------------------
# Avisos por mail y botón de arrepentimiento
# ---------------------------------------------------------------------------

class EnvioAviso(db.Model):
    """Registro de avisos de clases ya enviados: evita mandar dos veces lo mismo."""
    __tablename__ = "envios_aviso"
    __table_args__ = (UniqueConstraint("clase_id", "usuario_id", "tipo", name="uq_envio_aviso"),)

    id = db.Column(db.Integer, primary_key=True)
    clase_id = db.Column(db.Integer, db.ForeignKey("clases.id"), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # 24h | 1h | nueva | grabacion
    enviado_en = db.Column(db.DateTime, default=ahora_argentina)


class Arrepentimiento(db.Model):
    """Solicitud hecha con el botón de arrepentimiento (Res. 424/2020)."""
    __tablename__ = "arrepentimientos"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(12), unique=True, nullable=False)
    nombre = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    referencia = db.Column(db.String(200))
    motivo = db.Column(db.String(1000))
    estado = db.Column(db.String(20), nullable=False, default="recibida", server_default="recibida")
    creado_en = db.Column(db.DateTime, default=ahora_argentina)


# ---------------------------------------------------------------------------
# Noticias y newsletter
# ---------------------------------------------------------------------------

class Noticia(db.Model):
    """Novedad del sitio. Se publica en /noticias y se puede mandar por mail a los suscriptores."""
    __tablename__ = "noticias"

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(160), nullable=False)
    resumen = db.Column(db.String(300))
    cuerpo = db.Column(db.Text, nullable=False)
    imagen_id = db.Column(db.Integer, db.ForeignKey("imagenes.id"))
    publicada = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    publicada_en = db.Column(db.DateTime)
    creada_en = db.Column(db.DateTime, default=ahora_argentina)
    enviada_en = db.Column(db.DateTime)   # cuándo salió por mail (se manda una sola vez)
    enviada_a = db.Column(db.Integer)     # a cuántos suscriptores

    imagen = db.relationship("Imagen")

    @property
    def slug(self):
        """Texto legible para la URL: «Arranca el curso de DT» -> «arranca-el-curso-de-dt»."""
        texto = unicodedata.normalize("NFKD", self.titulo or "").encode("ascii", "ignore").decode().lower()
        return "-".join(re.findall(r"[a-z0-9]+", texto))[:80] or "noticia"

    @property
    def parrafos(self):
        return [p.strip() for p in re.split(r"\n\s*\n", self.cuerpo or "") if p.strip()]


class Suscriptor(db.Model):
    """Mail anotado al newsletter. Recibe noticias solo después de confirmar (doble opt-in)."""
    __tablename__ = "suscriptores"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    confirmado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    creado_en = db.Column(db.DateTime, default=ahora_argentina)
    confirmado_en = db.Column(db.DateTime)
    baja_en = db.Column(db.DateTime)

    @property
    def activo(self):
        return self.confirmado and self.baja_en is None


# ---------------------------------------------------------------------------
# Recursos gratis: podcasts y biblioteca
# ---------------------------------------------------------------------------

class Episodio(db.Model):
    """Episodio de podcast gratis (link a YouTube, Spotify u otra plataforma)."""
    __tablename__ = "episodios"

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(160), nullable=False)
    descripcion = db.Column(db.String(1000))
    url = db.Column(db.String(300), nullable=False)
    duracion_min = db.Column(db.Integer)
    fecha = db.Column(db.Date)
    visible = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())


class Libro(db.Model):
    """Libro recomendado, con link para comprarlo (Mercado Libre)."""
    __tablename__ = "libros"

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(160), nullable=False)
    autor = db.Column(db.String(160))
    tema = db.Column(db.String(60))
    descripcion = db.Column(db.String(600))
    url = db.Column(db.String(500), nullable=False)
    imagen_id = db.Column(db.Integer, db.ForeignKey("imagenes.id"))
    orden = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    visible = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    del_entrenador = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    imagen = db.relationship("Imagen")


class Opinion(db.Model):
    """Comentario que deja un colega en la versión de prueba."""
    __tablename__ = "opiniones"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120))
    contacto = db.Column(db.String(120))
    puntaje = db.Column(db.Integer)
    texto = db.Column(db.Text, nullable=False)
    pagina = db.Column(db.String(200))
    creado_en = db.Column(db.DateTime, default=ahora_argentina)
