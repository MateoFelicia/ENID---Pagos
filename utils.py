"""Utilidades de rutas compartidas por app.py y los blueprints."""
from functools import wraps

from flask import abort, request, url_for
from flask_login import current_user, login_required

from db import db
from models import Curso, Inscripcion, Pack, ahora_argentina


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if not current_user.es_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


def staff_required(view):
    """Dueño o profesor. Cada vista revisa además que el profe dicte ese curso (exigir_editor)."""
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if not (current_user.es_admin or current_user.es_profesor):
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


def puede_editar_curso(usuario, curso):
    """El dueño edita todo; un profe, solo los cursos que dicta."""
    return usuario.is_authenticated and (usuario.es_admin or usuario.dicta(curso))


def exigir_editor(curso):
    if curso is None:
        abort(404)
    if not puede_editar_curso(current_user, curso):
        abort(403)
    return curso


def destino_seguro(por_defecto="inicio"):
    """Devuelve el parámetro ?next= solo si es una ruta interna (evita open redirect)."""
    destino = request.args.get("next") or request.form.get("next") or ""
    if destino.startswith("/") and not destino.startswith("//") and "\\" not in destino:
        return destino
    return url_for(por_defecto)


def inscripcion_con_acceso(usuario, curso):
    """Primera inscripción del usuario a ese curso que da acceso (o None)."""
    inscripciones = db.session.execute(
        db.select(Inscripcion).where(
            Inscripcion.usuario_id == usuario.id,
            Inscripcion.curso_id == curso.id,
        )
    ).scalars().all()
    return next((i for i in inscripciones if i.tiene_acceso()), None)


def tiene_pack(usuario, pack, ahora=None):
    """Si ya tiene vigente ese pack u otro que lo incluye entero (el programa completo trae los cuatrimestres)."""
    ahora = ahora or ahora_argentina()
    pedidos = {c.id for c in pack.cursos}
    for ins in db.session.execute(db.select(Inscripcion).where(
            Inscripcion.usuario_id == usuario.id, Inscripcion.estado == "pagada",
            Inscripcion.pack_id.is_not(None))).scalars():
        hasta = ins.acceso_pack_hasta()
        if (hasta is None or ahora <= hasta) and pedidos <= {c.id for c in ins.pack.cursos}:
            return True
    return False


def tiene_acceso_curso(usuario, curso):
    if usuario.es_admin or usuario.dicta(curso):
        return True
    if usuario.membresia_activa is not None:
        return True
    if curso.modalidad == "capsula":
        return inscripcion_con_acceso(usuario, curso) is not None
    if inscripcion_con_acceso(usuario, curso) is not None:
        return True
    return db.session.execute(db.select(Inscripcion).where(
        Inscripcion.usuario_id == usuario.id, Inscripcion.estado == "pagada",
        Inscripcion.pack.has(Pack.cursos.any(Curso.id == curso.id)),
    )).scalars().first() is not None


def acceso_a_curso(usuario, curso, ahora=None):
    """Acceso base a un curso vivo; devuelve (permitido, vence_el)."""
    if usuario.es_admin or usuario.dicta(curso) or usuario.membresia_activa is not None:
        return True, None
    ahora = ahora or ahora_argentina()
    vence = []
    for ins in db.session.execute(db.select(Inscripcion).where(Inscripcion.usuario_id == usuario.id)).scalars():
        if ins.estado != "pagada" and ins.origen != "manual":
            continue
        if ins.curso_id == curso.id:
            vence.append(ins.limite_clase_suelta(curso.fecha))
        elif ins.pack and curso in ins.pack.cursos:
            vence.append(ins.acceso_pack_hasta())
    permitidos = [f for f in vence if f is None or ahora <= f]
    return bool(permitidos), (None if None in permitidos else max(permitidos, default=None))


def acceso_a_clase(usuario, clase, ahora=None):
    """Devuelve permitido, motivo y vencimiento para una clase concreta."""
    curso = clase.curso
    if clase.gratis and clase.publicada and curso.publicada:
        return True, "gratis", None
    if usuario.es_admin or usuario.dicta(curso):
        return True, "staff", None
    if usuario.membresia_activa is not None:
        return True, "membresia", None
    if curso.modalidad == "capsula":
        ahora = ahora or ahora_argentina()
        propias = db.session.execute(db.select(Inscripcion).where(
            Inscripcion.usuario_id == usuario.id, Inscripcion.curso_id == curso.id,
        )).scalars().all()
        activas = [i for i in propias if i.tiene_acceso(ahora)]
        if activas:
            return True, "capsula", max(i.vence_el for i in activas)
        vencidas = [i.vence_el for i in propias if i.vence_el and (i.estado == "pagada" or i.origen == "manual")]
        return False, ("vencida" if vencidas else "sin_acceso"), max(vencidas, default=None)
    ahora = ahora or ahora_argentina()
    if curso.fecha and ahora < curso.fecha:
        ok, _ = acceso_a_curso(usuario, curso, ahora)
        return False, "antes_del_inicio" if ok else "sin_acceso", None
    vencimientos = []
    for ins in db.session.execute(db.select(Inscripcion).where(Inscripcion.usuario_id == usuario.id)).scalars():
        if ins.estado != "pagada" and ins.origen != "manual":
            continue
        if ins.curso_id == curso.id:
            vencimientos.append(ins.limite_clase_suelta(clase.fecha or curso.fecha))
        elif ins.pack and curso in ins.pack.cursos:
            vencimientos.append(ins.acceso_pack_hasta())
    activos = [v for v in vencimientos if v is None or ahora <= v]
    if activos:
        return True, "compra", None if None in activos else max(activos)
    return False, "vencida" if vencimientos else "sin_acceso", min((v for v in vencimientos if v), default=None)
