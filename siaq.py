from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.engine import URL
from sqlalchemy import func
from datetime import datetime
from collections import Counter
from flask_wtf.csrf import CSRFProtect
from flask import send_from_directory, abort 
from pathlib import Path
from uuid import uuid4
from sqlalchemy import text
import os
import unicodedata
import hashlib
import pandas as pd
import secrets
import re

app = Flask(__name__)

# ==========================================================
# CONFIGURACIÓN
# ==========================================================

app.secret_key = "SIAQ_clave_secreta"

# ==========================================
# CONFIGURACIÓN DE COPIAS DE SEGURIDAD
# ==========================================

CARPETA_RESPALDOS = Path(r"C:\SIAQ_Respaldos")
BASE_DATOS_RESPALDO = "SIAQ"

# ==========================================================
# CONEXIÓN A SQL SERVER
# ==========================================================

SERVER = "NAOMICAR"
DATABASE = "SIAQ"
DRIVER = "ODBC Driver 18 for SQL Server"

connection_url = URL.create(
    "mssql+pyodbc",
    host=SERVER,
    database=DATABASE,
    query={
        "driver": DRIVER,
        "trusted_connection": "yes",
        "TrustServerCertificate": "yes"
    }
)

app.config["SQLALCHEMY_DATABASE_URI"] = connection_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
# CONFIGURACIÓN DE SEGURIDAD CSRF
app.config["WTF_CSRF_CHECK_DEFAULT"] = False
csrf = CSRFProtect(app)

db = SQLAlchemy(app)

class Queja(db.Model):
    __tablename__ = "quejas"
    id = db.Column(db.Integer, primary_key=True)
    folio = db.Column(db.String(30))
    fecha_registro = db.Column(db.DateTime, server_default=db.func.now())
    fecha = db.Column(db.Date)
    orden = db.Column(db.String(40))
    cliente = db.Column(db.String(150))
    telefono = db.Column(db.String(40))
    correo = db.Column(db.String(150))
    modelo = db.Column(db.String(80))
    placas = db.Column(db.String(30))
    asesor = db.Column(db.String(120))
    descripcion = db.Column(db.Text)
    categoria = db.Column(db.String(80))
    area = db.Column(db.String(80))
    severidad = db.Column(db.String(30))
    estado = db.Column(db.String(30), default="Pendiente")
    #DATOS DE RESOLUCIÓN 
    comentario_resolucion = db.Column(db.UnicodeText)
    fecha_resolucion = db.Column(db.DateTime)
    responsable_resolucion = db.Column(db.Unicode(100))
    hash_duplicado = db.Column(db.String(64), unique=True, nullable=False)


class Usuario(db.Model):
    __tablename__ = "usuarios_siaq"
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.String(20), default="usuario")
    foto = db.Column(db.String(200))

# ==========================================
# HISTORIAL DE COPIAS DE SEGURIDAD
# ==========================================

class Respaldo(db.Model):

    __tablename__ = "respaldos_siaq"

    id = db.Column(db.Integer,primary_key=True)
    archivo = db.Column(db.String(255),nullable=False,unique=True)
    fecha = db.Column(db.DateTime,default=datetime.now,nullable=False)
    tamanio = db.Column(db.BigInteger,default=0)
    responsable = db.Column(db.Unicode(150),nullable=False)
    estado = db.Column(db.String(30),default="Pendiente")
    tipo = db.Column(db.String(30),default="Completo")

# ==========================================
# PERMISOS PERSONALIZADOS DE USUARIOS
# ==========================================

class PermisoUsuario(db.Model):

    __tablename__ = "permisos_usuario"

    id = db.Column(db.Integer,primary_key=True)

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios_siaq.id"),
        nullable=False,
        unique=True
    )

    dashboard = db.Column(db.Boolean, default=True, nullable=False)
    quejas = db.Column(db.Boolean, default=True, nullable=False)
    analisis = db.Column(db.Boolean, default=True, nullable=False)
    calidad = db.Column(db.Boolean, default=True, nullable=False)
    importar = db.Column(db.Boolean, default=True, nullable=False)
    reportes = db.Column(db.Boolean, default=True, nullable=False)
    perfil = db.Column(db.Boolean, default=True, nullable=False)

class HistorialSeguridad(db.Model):

    __tablename__ = "historial_seguridad"

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime,default=datetime.now,nullable=False)
    responsable_id = db.Column(db.Integer)
    responsable = db.Column(db.Unicode(100),nullable=False)
    usuario_afectado_id = db.Column(db.Integer)
    usuario_afectado = db.Column(db.Unicode(100))
    accion = db.Column(db.Unicode(100),nullable=False)
    descripcion = db.Column(db.UnicodeText)

# ==========================================
# GENERAR COPIA DE SEGURIDAD
# ==========================================

def generar_respaldo():

    if not CARPETA_RESPALDOS.is_dir():
        raise RuntimeError(
            "No existe la carpeta de respaldos"
        )

    nombre = (
        "SIAQ_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
        + "_"
        + uuid4().hex
        + ".bak"
    )

    ruta = CARPETA_RESPALDOS / nombre

    with db.engine.connect().execution_options(
        isolation_level="AUTOCOMMIT"
    ) as conexion:

        conexion.execute(
            text("""
                BACKUP DATABASE [SIAQ]
                TO DISK = :ruta
                WITH COPY_ONLY, CHECKSUM
            """),
            {"ruta": str(ruta)}
        )

        conexion.execute(
            text("""
                RESTORE VERIFYONLY
                FROM DISK = :ruta
                WITH CHECKSUM
            """),
            {"ruta": str(ruta)}
        )

    tamanio = ruta.stat().st_size

    return nombre, tamanio

# ==========================================
# ADMINISTRACIÓN DE RESPALDOS
# ==========================================

@app.route("/admin/respaldos", methods=["GET", "POST"])
def admin_respaldos():

    if not requiere_admin():
        return redirect(url_for("inicio"))

    if request.method == "POST":

        try:

            nombre, tamanio = generar_respaldo()

            respaldo = Respaldo(
                archivo=nombre,
                tamanio=tamanio,
                responsable=session.get(
                    "nombre",
                    "Administrador"
                ),
                estado="Verificado",
                tipo="Completo"
            )

            db.session.add(respaldo)
            db.session.commit()

            flash(
                "Copia de seguridad generada correctamente",
                "success"
            )

        except Exception:

            db.session.rollback()

            app.logger.exception(
                "Error al generar respaldo"
            )

            flash(
                "No fue posible completar el registro del respaldo",
                "error"
            )

        return redirect(
            url_for("admin_respaldos")
        )

    respaldos = Respaldo.query.order_by(
        Respaldo.fecha.desc()
    ).all()

    return render_template(
        "admin/respaldos.html",
        respaldos=respaldos
    ) 

@app.route("/admin/respaldos/descargar/<int:respaldo_id>")
def admin_descargar_respaldo(respaldo_id):

    if not requiere_admin():
        abort(403)

    respaldo = Respaldo.query.get_or_404(respaldo_id)

    if not re.fullmatch(
        r"SIAQ_\d{8}_\d{6}_[a-f0-9]{32}\.bak",
        respaldo.archivo
    ):
        abort(404)

    return send_from_directory(
        str(CARPETA_RESPALDOS),
        respaldo.archivo,
        as_attachment=True
    )

@app.route(
    "/admin/respaldos/verificar/<int:respaldo_id>",
    methods=["POST"]
)
def admin_verificar_respaldo(respaldo_id):

    if not requiere_admin():
        abort(403)

    respaldo = Respaldo.query.get_or_404(respaldo_id)

    if not re.fullmatch(
        r"SIAQ_\d{8}_\d{6}_[a-f0-9]{32}\.bak",
        respaldo.archivo
    ):
        abort(404)

    ruta = CARPETA_RESPALDOS / respaldo.archivo

    try:

        if not ruta.is_file():
            raise FileNotFoundError("Respaldo no encontrado")

        with db.engine.connect().execution_options(
            isolation_level="AUTOCOMMIT"
        ) as conexion:

            conexion.execute(
                text("""
                    RESTORE VERIFYONLY
                    FROM DISK = :ruta
                    WITH CHECKSUM
                """),
                {"ruta": str(ruta)}
            )

        respaldo.estado = "Verificado"

        db.session.commit()

        flash(
            "El respaldo superó la verificación de integridad",
            "success"
        )

    except Exception:

        db.session.rollback()

        app.logger.exception("Error al verificar respaldo")

        respaldo.estado = "No verificado"
        db.session.commit()

        flash(
            "No fue posible verificar el respaldo",
            "error"
        )

    return redirect(url_for("admin_respaldos"))

# =========================================================
# FOTOS DE PERFIL
# =========================================================
UPLOAD_PERFILES = os.path.join(app.root_path, "static", "uploads", "perfiles")
os.makedirs(UPLOAD_PERFILES, exist_ok=True)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

def extension_ok(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )
# ==========================================================
# MODELO USUARIO
# ==========================================================
def crear_usuarios_iniciales():

    # =======================================================
    # CREAR ADMINISTRADOR 
    # =======================================================
    admin = Usuario.query.filter_by(email="admin@siaq.com").first()

    if not admin:
        admin = Usuario(
            nombre = "Administrador",
            email = "admin@siaq.com",
            password = generate_password_hash("SIAq123#"),
            rol = "admin"
        )
        db.session.add(admin)


    # ======================================================
    # CREAR USUARIO
    # ======================================================
    usuario = Usuario.query.filter_by(email="usuario@siaq.com").first()

    if not usuario:
        usuario = Usuario(
            nombre = "Usuario SIAQ",
            email = "usuario@siaq.com",
            password = generate_password_hash("USiaq12#"),
            rol = "usuario"
        )
        db.session.add(usuario)

    db.session.commit()

# ==========================================================
# INICIO
# ==========================================================

@app.route("/")
def inicio():

    return render_template("siaq.html")


# ==========================================================
# MOSTRAR REGISTRO
# ==========================================================

@app.route("/registro")
def mostrar_registro():

    return render_template("registro.html")


# ==========================================================
# REGISTRAR USUARIO
# ==========================================================

@app.route("/registrar", methods=["POST"])
def registrar():

    nombre = request.form.get("name")
    email = request.form.get("email")
    password = request.form.get("password")
    repeat_password = request.form.get("repeat_password")

    # ------------------------------------------------------
    # VALIDAR NOMBRE
    # ------------------------------------------------------

    if not nombre or len(nombre) < 3 or len(nombre) > 50:

        flash(
            "El nombre es obligatorio y debe tener entre 3 y 50 caracteres",
            "error"
        )

        return redirect(url_for("mostrar_registro"))

    # ------------------------------------------------------
    # VALIDAR CORREO
    # ------------------------------------------------------

    if not email:

        flash(
            "El correo electrónico es obligatorio",
            "error"
        )

        return redirect(url_for("mostrar_registro"))

    # ------------------------------------------------------
    # VALIDAR CONTRASEÑA
    # ------------------------------------------------------

    if not password:

        flash(
            "La contraseña es obligatoria",
            "error"
        )

        return redirect(url_for("mostrar_registro"))

    if password != repeat_password:

        flash(
            "Las contraseñas no coinciden",
            "error"
        )

        return redirect(url_for("mostrar_registro"))

    if len(password) < 8:

        flash(
            "La contraseña debe tener al menos 8 caracteres",
            "error"
        )

        return redirect(url_for("mostrar_registro"))

    # ------------------------------------------------------
    # VERIFICAR CORREO
    # ------------------------------------------------------

    usuario_existente = Usuario.query.filter_by(
        email=email
    ).first()

    if usuario_existente:

        flash(
            "Este correo ya está registrado",
            "error"
        )

        return redirect(url_for("mostrar_registro"))

    # ------------------------------------------------------
    # CREAR USUARIO
    # ------------------------------------------------------

    try:

        nuevo_usuario = Usuario(
            nombre=nombre,
            email=email,
            password=generate_password_hash(password),
            rol="usuario"
        )

        db.session.add(nuevo_usuario)
        db.session.commit()

        flash(
            "Registro exitoso. Ya puedes iniciar sesión",
            "success"
        )

        return redirect(url_for("inicio"))

    except Exception as e:

        db.session.rollback()

        flash(
            f"Error al registrar: {str(e)}",
            "error"
        )

        return redirect(url_for("mostrar_registro"))


# ==========================================================
# LOGIN
# ==========================================================

@app.route("/login", methods=["POST"])
def login():

    email = request.form.get("email")
    password = request.form.get("password")

    if not email or not password:

        flash(
            "El correo y la contraseña son obligatorios",
            "error"
        )

        return redirect(url_for("inicio"))

    usuario = Usuario.query.filter_by(email=email).first()

    # ------------------------------------------------------
    # COMPROBAR USUARIO
    # ------------------------------------------------------

    if usuario and check_password_hash(
        usuario.password,
        password
    ):

        session["usuario_id"] = usuario.id
        session["nombre"] = usuario.nombre
        session["rol"] = usuario.rol
        session["foto"] = usuario.foto  # <-- agregar

        flash(
            f"Bienvenido {usuario.nombre}",
            "success"
        )

        # --------------------------------------------------
        # REDIRECCIÓN SEGÚN ROL
        # --------------------------------------------------

        if usuario.rol == "admin":

            return redirect(url_for("admin_dashboard"))

        else:

            return redirect(url_for("usuario_dashboard"))

    # ------------------------------------------------------
    # LOGIN INCORRECTO
    # ------------------------------------------------------

    flash(
        "Correo o contraseña incorrectos",
        "error"
    )

    return redirect(url_for("inicio"))

# ==========================================================
# CERRAR SESIÓN
# ==========================================================

@app.route("/logout")
def logout():

    session.clear()

    flash(
        "Sesión cerrada correctamente",
        "success"
    )

    return redirect(url_for("inicio"))


# ==========================================================
# CREAR TABLAS
# ==========================================================

with app.app_context():
    try:
        db.session.execute(db.text("SELECT 1"))
        print("================================")
        print("CONEXIÓN A SQL SERVER CORRECTA")
        print("================================")
    except Exception as e:
        print("================================")
        print("ERROR DE CONEXIÓN")
        print(e)
        print("================================")
    db.create_all()

    crear_usuarios_iniciales()


# ==========================================
# SEGURIDAD Y CONTROL DE ACCESO
# ==========================================

def requiere_login():

    usuario_id = session.get("usuario_id")

    if usuario_id is None:

        flash("Debe iniciar sesión", "error")

        return False

    usuario = db.session.get(Usuario, usuario_id)

    if usuario is None:

        session.clear()

        flash("La cuenta ya no está disponible", "error")

        return False

    # ACTUALIZAR EL ROL DESDE LA BASE DE DATOS

    session["rol"] = usuario.rol

    return True


def requiere_admin():

    if not requiere_login():

        return False

    if session.get("rol") != "admin":

        flash(
            "No tienes permiso para acceder a esta sección",
            "error"
        )

        return False

    return True


# MÓDULOS QUE PUEDEN CONFIGURARSE

MODULOS_PERMISOS = {
    "dashboard": "Dashboard",
    "quejas": "Consulta de quejas",
    "analisis": "Análisis",
    "calidad": "Calidad de datos",
    "importar": "Importar Excel",
    "reportes": "Reportes",
    "perfil": "Mi perfil"
}


def tiene_permiso(modulo):

    if modulo not in MODULOS_PERMISOS:

        return False

    usuario_id = session.get("usuario_id")

    if usuario_id is None:

        return False

    usuario = db.session.get(Usuario, usuario_id)

    if usuario is None:

        return False

    # EL ADMINISTRADOR CONSERVA EL ACCESO

    if usuario.rol == "admin":

        return True

    if usuario.rol != "usuario":

        return False

    permisos = PermisoUsuario.query.filter_by(
        usuario_id=usuario_id
    ).first()

    # CONSERVAR LOS ACCESOS DE USUARIOS EXISTENTES

    if permisos is None:

        return True

    return bool(
        getattr(permisos, modulo, False)
    )


def requiere_permiso(modulo):

    if not requiere_login():

        return False

    if not tiene_permiso(modulo):

        flash(
            "No tienes permiso para acceder a este módulo",
            "error"
        )

        return False

    return True


# DISPONIBILIDAD DE PERMISOS EN JINJA2

@app.context_processor
def inyectar_permisos():

    return {
        "tiene_permiso": tiene_permiso
    }


# ==========================================================
# REGISTRO DE AUDITORÍA
# ==========================================================

def registrar_historial(accion, usuario=None, descripcion=""):

    responsable = db.session.get(Usuario,session.get("usuario_id"))

    registro = HistorialSeguridad(
        responsable_id=responsable.id if responsable else None,
        responsable=responsable.nombre if responsable else "Sistema",
        usuario_afectado_id=usuario.id if usuario else None,
        usuario_afectado=usuario.nombre if usuario else None,
        accion=accion,
        descripcion=descripcion
    )

    db.session.add(registro)

# FOTO DE PERFIL
@app.route("/perfil/foto", methods = ["POST"])
def actualizar_foto_perfil():
    if not requiere_login():
        return redirect(url_for("inicio"))

    usuario = Usuario.query.get(session["usuario_id"])
    if not usuario:
        flash("Usuario no encontrado", "error")
        return redirect(url_for("inicio"))

    archivo = request.files.get("foto")
    if not archivo or archivo.filename =="":
        flash("Selecciona una imagen", "error")
        return redirect(request.referrer or url_for("inicio"))

    if not extension_ok(archivo.filename):
        flash("Formato no permitido. Usa PNG, JPG, JPEG, GIF O WEBP", "error")
        return redirect(request.referrer or url_for("inicio"))

    ext = archivo.filename.rsplit(".", 1)[1].lower()
    nombre_archivo = f"user_{usuario.id}.{ext}"
    archivo.save(os.path.join(UPLOAD_PERFILES, nombre_archivo))

    usuario.foto = nombre_archivo
    db.session.commit()
    session["foto"] = nombre_archivo

    flash("Foto de perfil actualizada", "success")
    return redirect(request.referrer or url_for("inicio"))

# ========== RUTAS DEL ADMIN ==========
@app.route("/admin/dashboard")
def admin_dashboard():
    if not requiere_admin():
        return redirect(url_for("inicio"))
    stats, graficas, recientes = datos_dashboard()
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recientes=recientes,
        graficas=graficas,
    )

@app.route("/admin/quejas")
def admin_quejas():
    if not requiere_admin():
        return redirect(url_for("inicio"))
    quejas = Queja.query.order_by(Queja.id.desc()).all()
    categorias = sorted({q.categoria for q in quejas if q.categoria})
    areas = sorted({q.area for q in quejas if q.area})
    return render_template("/admin/quejas.html", quejas=quejas, categorias=categorias, areas=areas)


@app.route("/admin/analisis")
def admin_analisis():

    if not requiere_admin():
        return redirect(url_for("inicio"))

    from collections import Counter

    # OBTENER FILTROS

    filtros = {
        "fecha_inicio": request.args.get("fecha_inicio", ""),
        "fecha_fin": request.args.get("fecha_fin", ""),
        "area": request.args.get("area", ""),
        "severidad": request.args.get("severidad", ""),
        "estado": request.args.get("estado", "")
    }

    consulta = Queja.query

    # OBTENER AREAS DISPONIBLES

    areas = sorted({
        fila[0]
        for fila in db.session.query(Queja.area).distinct().all()
        if fila[0]
    })

    # FILTRAR POR FECHAS

    try:

        if filtros["fecha_inicio"]:

            inicio = datetime.strptime(
                filtros["fecha_inicio"], "%Y-%m-%d"
            ).date()

            consulta = consulta.filter(
                Queja.fecha >= inicio
            )

        if filtros["fecha_fin"]:

            fin = datetime.strptime(
                filtros["fecha_fin"], "%Y-%m-%d"
            ).date()

            consulta = consulta.filter(
                Queja.fecha <= fin
            )

        if filtros["fecha_inicio"] and filtros["fecha_fin"]:
            if inicio > fin:
                raise ValueError("Periodo incorrecto")

    except ValueError:

        flash("El periodo seleccionado no es válido", "error")

        return redirect(url_for("admin_analisis"))

    # APLICAR FILTROS

    if filtros["area"]:
        consulta = consulta.filter(
            Queja.area == filtros["area"]
        )

    if filtros["severidad"]:
        consulta = consulta.filter(
            Queja.severidad == filtros["severidad"]
        )

    if filtros["estado"]:
        consulta = consulta.filter(
            Queja.estado == filtros["estado"]
        )

    quejas = consulta.all()

    # INDICADORES GENERALES

    total = len(quejas)

    resueltas = sum(
        1 for q in quejas
        if normalizar(q.estado or "") in ["resuelta", "cerrada"]
    )

    pendientes = sum(
        1 for q in quejas
        if normalizar(q.estado or "") in ["pendiente", "abierta"]
    )

    en_proceso = sum(
        1 for q in quejas
        if normalizar(q.estado or "") == "en proceso"
    )

    prioritarias = sum(
        1 for q in quejas
        if normalizar(q.severidad or "") in ["alta", "critica"]
        and normalizar(q.estado or "") not in ["resuelta", "cerrada"]
    )

    indicadores = {
        "total": total,
        "resueltas": resueltas,
        "pendientes": pendientes,
        "en_proceso": en_proceso,
        "prioritarias": prioritarias,
        "porcentaje": round(resueltas * 100 / total, 1)
        if total else 0
    }

    # CLASIFICACION DE MOTIVOS

    palabras_motivos = {

        "Motor y transmisión": [
            "motor", "check engine", "transmision",
            "caja de velocidades", "potencia"
        ],

        "Frenos y seguridad": [
            "frenos", "airbag", "direccion",
            "proteccion proactiva", "cinturon"
        ],

        "Sistema eléctrico": [
            "bateria", "electrico", "sensor",
            "alternador", "electronico"
        ],

        "Mantenimiento": [
            "mantenimiento", "servicio de cortesia",
            "revision general", "cambio de aceite"
        ],

        "Tiempo de entrega": [
            "retraso", "demora", "entrega tardia",
            "tiempo de espera"
        ],

        "Atención al cliente": [
            "mala atencion", "seguimiento",
            "comunicacion", "no contestan"
        ],

        "Facturación y cobros": [
            "factura", "facturacion", "cobro",
            "precio", "cotizacion"
        ],

        "Estética y limpieza": [
            "lavado", "limpieza", "rayones",
            "pintura", "carroceria"
        ],

        "Ruidos y vibraciones": [
            "ruido", "vibracion", "rechinido"
        ]
    }

    # CONTADORES

    por_area = Counter()
    por_categoria = Counter()
    por_modelo = Counter()
    por_asesor = Counter()
    por_severidad = Counter()
    por_estado = Counter()
    por_mes = Counter()
    por_motivo = Counter()

    def limpiar(valor):
        texto = str(valor or "").strip()

        if normalizar(texto) in ["", "nan", "none", "null"]:
            return "Sin asignar"

        return texto

    # PROCESAR INFORMACION

    for q in quejas:

        por_area[limpiar(q.area)] += 1
        por_categoria[limpiar(q.categoria)] += 1
        por_modelo[limpiar(q.modelo)] += 1
        por_asesor[limpiar(q.asesor)] += 1
        por_severidad[limpiar(q.severidad)] += 1
        por_estado[limpiar(q.estado)] += 1

        if q.fecha:
            por_mes[q.fecha.strftime("%Y-%m")] += 1

        descripcion = normalizar(q.descripcion or "")

        if descripcion in ["", "none", "nan", "null"]:

            por_motivo["Sin descripción"] += 1

        else:

            coincidencias = False

            for motivo, palabras in palabras_motivos.items():

                if any(p in descripcion for p in palabras):

                    por_motivo[motivo] += 1
                    coincidencias = True

            if not coincidencias:

                por_motivo["Otros motivos"] += 1

    # PREPARAR GRAFICAS

    def preparar(contador, limite=None):

        datos = contador.most_common(limite)

        return {
            "labels": [nombre for nombre, cantidad in datos],
            "values": [cantidad for nombre, cantidad in datos]
        }

    meses = sorted(por_mes.items())

    graficas = {

        "area": preparar(por_area),

        "categoria": preparar(por_categoria),

        "modelo": preparar(por_modelo, 10),

        "asesor": preparar(por_asesor, 10),

        "severidad": preparar(por_severidad),

        "estado": preparar(por_estado),

        "motivo": preparar(por_motivo),

        "mes": {
            "labels": [m for m, cantidad in meses],
            "values": [cantidad for m, cantidad in meses]
        }
    }

    # HALLAZGOS AUTOMATICOS

    hallazgos = []

    if total:

        area_principal = next(
            ((a, c) for a, c in por_area.most_common()
             if a != "Sin asignar"), None
        )

        if area_principal:

            area, cantidad = area_principal

            porcentaje_area = round(
                cantidad * 100 / total, 1
            )

            hallazgos.append(
                f"{area} registra {cantidad} quejas, "
                f"equivalentes al {porcentaje_area}% del total."
            )

        motivo_principal = next(
            ((m, c) for m, c in por_motivo.most_common()
             if m not in ["Sin descripción", "Otros motivos"]),
            None
        )

        if motivo_principal:

            motivo, cantidad = motivo_principal

            hallazgos.append(
                f"El motivo identificado con mayor frecuencia "
                f"es {motivo}, con {cantidad} registros."
            )

        hallazgos.append(
            f"La tasa de resolución es del "
            f"{indicadores['porcentaje']}%."
        )

        if prioritarias:

            hallazgos.append(
                f"Existen {prioritarias} quejas de severidad "
                f"alta o crítica que requieren seguimiento."
            )

        if por_mes:

            mes, cantidad = por_mes.most_common(1)[0]

            hallazgos.append(
                f"El periodo con mayor número de quejas "
                f"registradas es {mes}, con {cantidad}."
            )

    else:

        hallazgos.append(
            "No existen quejas para los filtros seleccionados."
        )

    return render_template(
        "admin/analisis.html",
        indicadores=indicadores,
        graficas=graficas,
        hallazgos=hallazgos,
        filtros=filtros,
        areas=areas
    )


@app.route("/admin/calidad")
def admin_calidad():
    if not requiere_admin():
        return redirect(url_for("inicio"))
    calidad = datos_calidad()
    return render_template("admin/calidad.html",calidad=calidad)


@app.route("/admin/clasificacion")
def admin_clasificacion():
    if not requiere_admin():
        return redirect(url_for("inicio"))

    from collections import Counter

    quejas = Queja.query.order_by(Queja.id.desc()).all()

    niveles = {
        "critica": "Crítica",
        "alta": "Alta",
        "media": "Media",
        "baja": "Baja"
    }

    conteo = {
        "Crítica": 0,
        "Alta": 0,
        "Media": 0,
        "Baja": 0,
        "Sin clasificar": 0
    }

    categorias = Counter()

    pendientes = []

    for q in quejas:

        nivel = niveles.get(
            normalizar(q.severidad or ""),
            "Sin clasificar"
        )

        conteo[nivel] += 1

        categoria = str(q.categoria or "").strip()

        categorias[categoria or "Sin categoría"] += 1

        if nivel == "Sin clasificar":

            pendientes.append(q)

    total = len(quejas)

    sin_clasificar = conteo["Sin clasificar"]

    clasificadas = total - sin_clasificar

    indicadores = {

        "total": total,

        "clasificadas": clasificadas,

        "sin_clasificar": sin_clasificar,

        "prioritarias": conteo["Crítica"] + conteo["Alta"],

        "porcentaje": round(
            clasificadas * 100 / total, 1
        ) if total else 0

    }

    graficas = {

        "severidad": {
            "labels": list(conteo.keys()),
            "values": list(conteo.values())
        },

        "categorias": {
            "labels": [
                nombre for nombre, cantidad
                in categorias.most_common()
            ],
            "values": [
                cantidad for nombre, cantidad
                in categorias.most_common()
            ]
        }

    }
    print("INDICADORES:", indicadores, flush=True)
    return render_template(
        "admin/clasificacion.html",
        indicadores=indicadores,
        graficas=graficas,
        pendientes=pendientes,
        quejas=quejas,
        reglas=PALABRAS_SEVERIDAD
    )


@app.route("/admin/clasificacion/simular", methods=["POST"])
def admin_simular_clasificacion():

    from flask import jsonify

    if not requiere_admin():

        return jsonify({
            "error": "Acceso no autorizado"
        }), 403

    datos = request.get_json(silent=True) or {}

    descripcion = datos.get("descripcion", "")

    if not isinstance(descripcion, str):

        return jsonify({
            "error": "Descripción inválida"
        }), 400

    descripcion = descripcion.strip()

    if not descripcion:

        return jsonify({
            "error": "Escribe una descripción"
        }), 400

    if len(descripcion) > 5000:

        return jsonify({
            "error": "La descripción es demasiado extensa"
        }), 400

    severidad = clasificar_severidad(descripcion)

    return jsonify({

        "severidad": severidad,

        "mensaje": (
            "Clasificación sugerida mediante palabras clave"
            if severidad != "Sin clasificar"
            else "Se requiere revisión manual"
        )

    })


@app.route("/admin/clasificacion/reclasificar", methods=["POST"])
def admin_reclasificar_quejas():

    if not requiere_admin():
        return redirect(url_for("inicio"))

    niveles_validos = [
        "critica",
        "alta",
        "media",
        "baja"
    ]

    actualizadas = 0

    sin_clasificar = 0

    try:

        quejas = Queja.query.all()

        for q in quejas:

            nivel_actual = normalizar(q.severidad or "")

            if nivel_actual in niveles_validos:
                continue

            nuevo_nivel = clasificar_severidad(
                q.descripcion or ""
            )

            if normalizar(nuevo_nivel) in niveles_validos:

                q.severidad = nuevo_nivel

                actualizadas += 1

            else:

                sin_clasificar += 1

        db.session.commit()

        flash(
            f"Clasificación finalizada: "
            f"{actualizadas} quejas actualizadas y "
            f"{sin_clasificar} requieren revisión manual.",
            "success"
        )

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Error durante la reclasificación"
        )

        flash(
            "No fue posible completar la clasificación.",
            "error"
        )

    return redirect(url_for("admin_clasificacion"))


@app.route(
    "/admin/clasificacion/<int:id>/actualizar",
    methods=["POST"]
)
def admin_actualizar_clasificacion(id):

    if not requiere_admin():
        return redirect(url_for("inicio"))

    queja = Queja.query.get_or_404(id)

    severidad = request.form.get(
        "severidad", ""
    ).strip()

    niveles_validos = [

        "Crítica",
        "Alta",
        "Media",
        "Baja",
        "Sin clasificar"

    ]

    if severidad not in niveles_validos:

        flash(
            "El nivel de severidad no es válido.",
            "error"
        )

        return redirect(
            url_for("admin_clasificacion")
        )

    try:

        queja.severidad = severidad

        db.session.commit()

        flash(
            f"La severidad de la queja "
            f"{queja.folio} fue actualizada correctamente.",
            "success"
        )

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Error al actualizar severidad"
        )

        flash(
            "No fue posible actualizar la severidad.",
            "error"
        )

    return redirect(
        url_for("admin_clasificacion")
    )


@app.route("/admin/usuarios", methods=["GET", "POST"])
def admin_usuarios():
    if not requiere_admin():
        return redirect(url_for("inicio"))

    if request.method == "POST":
        csrf.protect()
        nombre = request.form.get("nombre", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        rol = request.form.get("rol","usuario")

        if not nombre or not email or not password:
            flash("Completa todo los campos", 'error')
        elif Usuario.query.filter_by(email=email).first():
            flash("Ese correo ya esta registrado", 'error')
        else:
            nuevo = Usuario(
                nombre=nombre,
                email=email,
                password=generate_password_hash(password),
                rol=rol,
            )
            db.session.add(nuevo)
            db.session.commit()
            flash("Usuario creado correctamente", 'success')
        return redirect(url_for("admin_usuarios"))

    usuarios = Usuario.query.all()
    return render_template("admin/usuarios.html", usuarios=usuarios)


@app.route("/admin/configuracion")
def admin_configuracion():

    if not requiere_admin():
        return redirect(url_for("inicio"))

    import time
    import platform
    from datetime import datetime
    from sqlalchemy import text

    # VERIFICAR CONEXIÓN CON LA BASE DE DATOS

    inicio = time.perf_counter()

    conexion = False
    tiempo_respuesta = None

    total_usuarios = None
    administradores = None
    empleados = None
    total_quejas = None

    try:

        db.session.execute(text("SELECT 1"))

        tiempo_respuesta = round(
            (time.perf_counter() - inicio) * 1000, 2
        )

        conexion = True

        # ESTADÍSTICAS DE USUARIOS

        total_usuarios = Usuario.query.count()

        administradores = Usuario.query.filter_by(
            rol="admin"
        ).count()

        empleados = Usuario.query.filter_by(
            rol="usuario"
        ).count()

        # ESTADÍSTICAS DE QUEJAS

        total_quejas = Queja.query.count()

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Error en diagnóstico de configuración"
        )

    # INFORMACIÓN DEL SISTEMA

    sistema = {
        "nombre": "SIAQ",
        "version": "1.0.0",
        "empresa": "Audi Center Insurgentes",
        "razon_social": "AutoUno Motors, S.A. de C.V.",
        "uso": "Solo uso interno",
        "administrador": session.get("nombre", ""),
        "entorno": "Desarrollo" if app.debug else "Sin depuración",
        "servidor": "En funcionamiento",
        "sistema_operativo": platform.system(),
        "python": platform.python_version(),
        "base_datos": db.engine.dialect.name,
        "conexion": conexion,
        "tiempo_respuesta": tiempo_respuesta,
        "total_usuarios": total_usuarios,
        "administradores": administradores,
        "empleados": empleados,
        "total_quejas": total_quejas,
        "csrf": (
            "csrf" in app.extensions
            and app.config.get("WTF_CSRF_ENABLED", True)
            and app.config.get("WTF_CSRF_CHECK_DEFAULT", True)
        ),
        "fecha": datetime.now().strftime(
            "%d/%m/%Y %H:%M:%S"
        )
    }

    # MÓDULOS DEL SISTEMA

    modulos = [
        {
            "nombre": "Dashboard",
            "descripcion": "Indicadores generales",
            "icono": "fa-chart-pie",
            "ruta": "admin_dashboard"
        },
        {
            "nombre": "Quejas",
            "descripcion": "Gestión y consulta de quejas",
            "icono": "fa-list",
            "ruta": "admin_quejas"
        },
        {
            "nombre": "Análisis",
            "descripcion": "Estadísticas y tendencias",
            "icono": "fa-chart-line",
            "ruta": "admin_analisis"
        },
        {
            "nombre": "Calidad de datos",
            "descripcion": "Validación de información",
            "icono": "fa-check-double",
            "ruta": "admin_calidad"
        },
        {
            "nombre": "Clasificación",
            "descripcion": "Categorías y severidad",
            "icono": "fa-tags",
            "ruta": "admin_clasificacion"
        },
        {
            "nombre": "Usuarios",
            "descripcion": "Administración de cuentas",
            "icono": "fa-users",
            "ruta": "admin_usuarios"
        },
        {
            "nombre": "Importar Excel",
            "descripcion": "Carga de registros",
            "icono": "fa-file-excel",
            "ruta": "usuario_importar"
        },
        {
            "nombre": "Reportes",
            "descripcion": "Visualización de resultados",
            "icono": "fa-file-alt",
            "ruta": "usuario_reportes"
        }
    ]

    for modulo in modulos:

        modulo["disponible"] = (
            modulo["ruta"] in app.view_functions
        )
    print("DATOS DEL SISTEMA:", sistema, flush=True)
    return render_template(
        "admin/configuracion.html",
        sistema=sistema,
        modulos=modulos
    )


# ==========================================
# ADMINISTRACIÓN DE PERMISOS
# ==========================================

@app.route(
    "/admin/permisos",
    methods=["GET", "POST"]
)
def admin_permisos():

    if not requiere_admin():

        return redirect(url_for("inicio"))

    usuarios = Usuario.query.filter_by(
        rol="usuario"
    ).order_by(
        Usuario.nombre
    ).all()

    if request.method == "POST":
        usuario_id = request.form.get("usuario_id", type=int)
    else:
        usuario_id = request.args.get("usuario_id", type=int)

    print("USUARIO SELECCIONADO:", usuario_id, flush=True)

    seleccionado = None
    permisos = None

    if usuario_id is not None:

        seleccionado = Usuario.query.filter_by(
            id=usuario_id,
            rol="usuario"
        ).first()

    if request.method == "POST":

        if seleccionado is None:

            flash(
                "Selecciona un usuario válido",
                "error"
            )

            return redirect(
                url_for("admin_permisos")
            )

        permisos = PermisoUsuario.query.filter_by(
            usuario_id=seleccionado.id
        ).first()

        if permisos is None:

            permisos = PermisoUsuario(
                usuario_id=seleccionado.id
            )

            db.session.add(permisos)

        for modulo in MODULOS_PERMISOS:

            setattr(
                permisos,
                modulo,
                modulo in request.form
            )

        try:

            db.session.commit()

            flash(
                "Permisos actualizados correctamente",
                "success"
            )

        except Exception:

            db.session.rollback()

            app.logger.exception(
                "Error al guardar permisos"
            )

            flash(
                "No fue posible guardar los permisos",
                "error"
            )

        return redirect(
            url_for(
                "admin_permisos",
                usuario_id=seleccionado.id
            )
        )

    if seleccionado:

        permisos = PermisoUsuario.query.filter_by(
            usuario_id=seleccionado.id
        ).first()

    valores = {
        modulo: (
            getattr(permisos, modulo)
            if permisos is not None
            else True
        )
        for modulo in MODULOS_PERMISOS
    }

    return render_template(
        "admin/permisos.html",
        usuarios=usuarios,
        seleccionado=seleccionado,
        modulos=MODULOS_PERMISOS,
        valores=valores
    )

# ==========================================================
# HISTORIAL DE SEGURIDAD
# ==========================================================

@app.route("/admin/historial")
def admin_historial():

    if not requiere_admin():
        return redirect(url_for("inicio"))

    historial = HistorialSeguridad.query.order_by(
        HistorialSeguridad.fecha.desc()
    ).all()

    indicadores = {
        "total": len(historial),

        "password": sum(
            1 for h in historial
            if h.accion == "Cambio de contraseña"
        ),

        "usuarios": sum(
            1 for h in historial
            if h.accion == "Creación de usuario"
        ),

        "roles": sum(
            1 for h in historial
            if h.accion == "Cambio de rol"
        ),

        "eliminados": sum(
            1 for h in historial
            if h.accion == "Eliminación de usuario"
        )
    }

    return render_template(
        "admin/historial_seguridad.html",
        historial=historial,
        indicadores=indicadores
    )

# ==========================================
# VALIDACIÓN DE PERMISOS PERSONALIZADOS
# ==========================================

def tiene_permiso(modulo):

    if "usuario_id" not in session:
        return False

    if session.get("rol") == "admin":
        return True

    if modulo not in MODULOS_PERMISOS:
        return False

    permisos = PermisoUsuario.query.filter_by(
        usuario_id=session["usuario_id"]
    ).first()

    if permisos is None:
        return True

    return bool(getattr(permisos, modulo, False))


# DISPONIBILIDAD DE PERMISOS EN HTML

@app.context_processor
def inyectar_permisos():

    return {
        "tiene_permiso": tiene_permiso
    }

# ========== RUTAS DEL USUARIO ==========
def quejas_incompletas():
    resultado = []
    for q in Queja.query.order_by(Queja.id.desc()).all():
        faltantes = []
        if not q.fecha:
            faltantes.append("Fecha")
        if not (q.cliente or "").strip():
            faltantes.append("Cliente")
        if not (q.orden or "").strip():
            faltantes.append("Orden")
        if faltantes:
            resultado.append({
                "folio": q.folio,
                "orden": q.orden,
                "cliente": q.cliente,
                "faltantes": ", ".join(faltantes),
            })
    return resultado

# ==========================================================
# MÓDULO DE CALIDAD DE DATOS
# ==========================================================

def datos_calidad():

    import time

    inicio = time.perf_counter()

    print("INICIANDO CONSULTA A SQL SERVER", flush=True)

    quejas = Queja.query.all()

    print(
        "Tiempo de consulta:",
        round(time.perf_counter() - inicio, 3),
        "segundos",
        flush=True
    )

    total = len(quejas)

    incompletos = 0
    duplicados = 0

    correos_invalidos = 0
    telefonos_invalidos = 0

    sin_descripcion = 0
    sin_severidad = 0
    sin_correo = 0
    sin_telefono = 0

    registros_revision = []
    registros_invalidos = set()

    # CAMPOS QUE SE VAN A VALIDAR

    campos = {
        "Fecha": "fecha",
        "Cliente": "cliente",
        "Orden de servicio": "orden",
        "Descripción": "descripcion",
        "Modelo": "modelo",
        "Placas": "placas",
        "Asesor": "asesor",
        "Categoría": "categoria",
        "Área o agencia": "area",
        "Severidad": "severidad",
        "Teléfono": "telefono",
        "Correo electrónico": "correo"
    }

    conteo_campos = {
        nombre: 0 for nombre in campos
    }

    # COMPROBAR SI UN CAMPO ESTÁ VACÍO

    def vacio(valor):

        return (
            valor is None
            or str(valor).strip().lower() in [
                "", "nan", "none", "null", "nat"
            ]
        )

    # IDENTIFICAR DUPLICADOS ALMACENADOS

    hashes = Counter(
        q.hash_duplicado
        for q in quejas
        if not vacio(q.hash_duplicado)
    )

    hashes_revisados = set()

    # VALIDAR CADA REGISTRO

    for indice, q in enumerate(quejas):

        errores = []

        # INTEGRIDAD DE LOS CAMPOS

        for nombre, atributo in campos.items():

            valor = getattr(q, atributo, None)

            if not vacio(valor):

                conteo_campos[nombre] += 1

        # CAMPOS OBLIGATORIOS

        faltantes = []

        if vacio(q.fecha):
            faltantes.append("Fecha")

        if vacio(q.cliente):
            faltantes.append("Cliente")

        if vacio(q.orden):
            faltantes.append("Orden")

        if faltantes:

            incompletos += 1

            registros_invalidos.add(indice)

            errores.append(
                "Campos obligatorios vacíos: "
                + ", ".join(faltantes)
            )

        # DUPLICADOS

        h = q.hash_duplicado

        if not vacio(h) and hashes[h] > 1:

            if h in hashes_revisados:

                duplicados += 1

                registros_invalidos.add(indice)

                errores.append("Registro duplicado")

            hashes_revisados.add(h)

        # VALIDAR DESCRIPCIÓN

        if vacio(q.descripcion):

            sin_descripcion += 1

            errores.append("Sin descripción")

        # VALIDAR SEVERIDAD

        niveles_validos = [
            "baja",
            "media",
            "alta",
            "critica"
        ]

        if (
            vacio(q.severidad)
            or normalizar(q.severidad)
            not in niveles_validos
        ):

            sin_severidad += 1

            errores.append(
                "Severidad sin clasificar o incorrecta"
            )

        # VALIDAR CORREO ELECTRÓNICO

        if vacio(q.correo):

            sin_correo += 1

            errores.append("Sin correo electrónico")

        else:

            correo = str(q.correo).strip()

            patron_correo = (
                r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
            )

            if not re.fullmatch(patron_correo, correo):

                correos_invalidos += 1

                errores.append("Correo electrónico inválido")

        # VALIDAR TELÉFONO

        if vacio(q.telefono):

            sin_telefono += 1

            errores.append("Sin teléfono")

        else:

            telefono = str(q.telefono).strip()

            numero = re.sub(r"\D", "", telefono)

            # ACEPTAR PREFIJO INTERNACIONAL DE MÉXICO

            if len(numero) == 12 and numero.startswith("52"):

                numero = numero[2:]

            if (
                len(numero) != 10
                or not re.fullmatch(
                    r"[\d\s()+.-]+", telefono
                )
            ):

                telefonos_invalidos += 1

                errores.append("Teléfono inválido")

        # GUARDAR INCIDENCIAS PARA LA TABLA

        if errores:

            registros_revision.append({
                "folio": q.folio,
                "fecha": q.fecha,
                "cliente": q.cliente,
                "errores": errores
            })

    # INDICADORES GENERALES

    validos = total - len(registros_invalidos)

    porcentaje = round(
        validos * 100 / total, 1
    ) if total else 0

    # INTEGRIDAD POR CAMPO

    integridad = []

    for campo, cantidad in conteo_campos.items():

        porcentaje_campo = round(
            cantidad * 100 / total, 1
        ) if total else 0

        integridad.append({
            "campo": campo,
            "completos": cantidad,
            "faltantes": total - cantidad,
            "porcentaje": porcentaje_campo
        })

    # ÍNDICE GENERAL DE INTEGRIDAD

    integridad_general = round(
        sum(conteo_campos.values())
        * 100 / (total * len(campos)), 1
    ) if total else 0

    # RECOMENDACIONES AUTOMÁTICAS

    recomendaciones = []

    if total == 0:

        recomendaciones.append(
            "Importar registros para iniciar la validación."
        )

    if incompletos > 0:

        recomendaciones.append(
            f"Completar los campos obligatorios de "
            f"{incompletos} registros."
        )

    if duplicados > 0:

        recomendaciones.append(
            f"Revisar los {duplicados} registros duplicados."
        )

    if sin_descripcion > 0:

        recomendaciones.append(
            f"Completar la descripción de "
            f"{sin_descripcion} quejas."
        )

    if sin_severidad > 0:

        recomendaciones.append(
            f"Revisar la clasificación de severidad de "
            f"{sin_severidad} quejas."
        )

    if correos_invalidos > 0:

        recomendaciones.append(
            f"Corregir {correos_invalidos} correos electrónicos."
        )

    if telefonos_invalidos > 0:

        recomendaciones.append(
            f"Verificar {telefonos_invalidos} teléfonos."
        )

    if sin_correo > 0 or sin_telefono > 0:

        recomendaciones.append(
            "Completar la información de contacto "
            "de los clientes cuando esté disponible."
        )

    if total > 0 and not recomendaciones:

        recomendaciones.append(
            "No se detectaron incidencias en las "
            "reglas de validación aplicadas."
        )

    # DEVOLVER RESULTADOS AL HTML

    return {
        "total": total,
        "duplicados": duplicados,
        "incompletos": incompletos,
        "validos": validos,
        "porcentaje": porcentaje,
        "integridad_general": integridad_general,
        "sin_descripcion": sin_descripcion,
        "sin_severidad": sin_severidad,
        "sin_correo": sin_correo,
        "sin_telefono": sin_telefono,
        "correos_invalidos": correos_invalidos,
        "telefonos_invalidos": telefonos_invalidos,
        "integridad": integridad,
        "registros_revision": registros_revision,
        "total_revision": len(registros_revision),
        "recomendaciones": recomendaciones
    }

def conteo_por(campo):
    filas = db.session.query(campo, func.count(Queja.id)).group_by(campo).all()
    resultado = {}
    for valor, n in filas:
        clave = (valor or "").strip() or "Sin clasificar"
        resultado[clave] = resultado.get(clave, 0) + n
    return resultado
def datos_dashboard():
    total = Queja.query.count()
    abiertas = Queja.query.filter(Queja.estado.in_(["Pendiente", "Abierta"])).count()
    proceso = Queja.query.filter_by(estado="En proceso").count()
    cerradas = Queja.query.filter(Queja.estado.in_(["Cerrada", "Resuelta"])).count()
    alta = Queja.query.filter_by(severidad="Alta").count()

    stats = {
        "total": total,
        "abiertas": abiertas,
        "proceso": proceso,
        "cerradas": cerradas,
        "alta": alta,
        "duplicados": 0,
        "pct_cerradas": round(cerradas * 100 / total) if total else 0,
    }

    meses = {}
    for (f,) in db.session.query(Queja.fecha).filter(Queja.fecha.isnot(None)).all():
        clave = f.strftime("%Y-%m")
        meses[clave] = meses.get(clave, 0) + 1

    graficas = {
        "estado": conteo_por(Queja.estado),
        "severidad": conteo_por(Queja.severidad),
        "categoria": conteo_por(Queja.categoria),
        "mes": dict(sorted(meses.items())),
    }

    recientes = Queja.query.order_by(Queja.id.desc()).limit(5).all()
    return stats, graficas, recientes

@app.route("/usuario/dashboard")
def usuario_dashboard():
    if not requiere_login():
        return redirect(url_for("inicio"))
    stats, graficas, recientes = datos_dashboard()
    return render_template(
        "usuario/dashboard.html",
        stats=stats,
        recientes=recientes,
        graficas=graficas,
    )

@app.route ("/usuario/quejas")
def usuario_quejas():

    if not requiere_login():
        return redirect(url_for("inicio"))

    if "csrf_quejas" not in session:
        session["csrf_quejas"] = secrets.token_hex(32)

    quejas = Queja.query.order_by(Queja.id.desc()).all()

    return render_template("usuario/quejas.html", quejas=quejas)

# ========= CAMBIAR ESTADO DE UNA QUEJA ===============

@app.route("/usuario/quejas/<string:folio>/estado", methods=["POST"])
def cambiar_estado_queja(folio):

    if not requiere_login():
        return redirect(url_for("inicio"))

    if session.get("rol") not in ["usuario", "admin"]:
        flash("No tienes permiso para modificar quejas", "error")
        return redirect(url_for("inicio"))

    # VALIDAR TOKEN DE SEGURIDAD

    token = session.get("csrf_quejas")

    if not token or request.form.get("csrf_token") != token:
        flash("Solicitud no válida", "error")
        return redirect(url_for("usuario_quejas"))

    # BUSCAR LA QUEJA

    queja = Queja.query.filter_by(
        folio=folio
    ).first_or_404()

    # OBTENER DATOS DEL FORMULARIO

    nuevo_estado = request.form.get("estado")

    comentario = request.form.get(
        "comentario_resolucion", ""
    ).strip()

    # VALIDAR ESTADO

    if nuevo_estado not in ["Pendiente", "Resuelta"]:

        flash("Estado no válido", "error")

        return redirect(url_for("usuario_quejas"))

    # VALIDAR COMENTARIO SOLAMENTE AL RESOLVER

    if nuevo_estado == "Resuelta":

        if len(comentario) < 10:

            flash(
                "Escribe un comentario de al menos 10 caracteres",
                "error"
            )

            return redirect(url_for("usuario_quejas"))

        if len(comentario) > 2000:

            flash(
                "El comentario no puede superar los 2000 caracteres",
                "error"
            )

            return redirect(url_for("usuario_quejas"))

    # ACTUALIZAR ESTADO

    try:

        if nuevo_estado == "Resuelta":

            queja.estado = "Resuelta"

            queja.comentario_resolucion = comentario

            queja.fecha_resolucion = datetime.now()

            queja.responsable_resolucion = session.get(
                "nombre", "Usuario SIAQ"
            )

            mensaje = (
                f"La queja {folio} fue resuelta correctamente"
            )

        else:

            queja.estado = "Pendiente"

            # Conservar los datos de la última resolución

            mensaje = (
                f"La queja {folio} fue reabierta correctamente"
            )

        # GUARDAR EN SQL SERVER

        db.session.commit()

        flash(mensaje, "success")

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Error al actualizar la queja"
        )

        flash(
            "Ocurrió un error al actualizar la queja",
            "error"
        )

    return redirect(url_for("usuario_quejas"))


# ==========================================================
# MÓDULO DE ANÁLISIS ESTADÍSTICO
# ==========================================================

@app.route("/usuario/analisis")
def usuario_analisis():

    if not requiere_login():
        return redirect(url_for("inicio"))

    # OBTENER FILTROS
    fecha_inicio = request.args.get("fecha_inicio", "")
    fecha_fin = request.args.get("fecha_fin", "")
    severidad = request.args.get("severidad", "")
    estado = request.args.get("estado", "")

    consulta = Queja.query

    # FILTRAR POR FECHAS
    try:

        if fecha_inicio:
            inicio = datetime.strptime(
                fecha_inicio, "%Y-%m-%d"
            ).date()

            consulta = consulta.filter(
                Queja.fecha >= inicio
            )

        if fecha_fin:
            fin = datetime.strptime(
                fecha_fin, "%Y-%m-%d"
            ).date()

            consulta = consulta.filter(
                Queja.fecha <= fin
            )

    except ValueError:

        flash("Las fechas no son válidas", "error")

        return redirect(url_for("usuario_analisis"))

    # FILTRAR POR SEVERIDAD
    if severidad:
        consulta = consulta.filter(
            Queja.severidad == severidad
        )

    # FILTRAR POR ESTADO
    if estado:
        consulta = consulta.filter(
            Queja.estado == estado
        )

    quejas = consulta.all()

    # INDICADORES GENERALES
    total = len(quejas)

    resueltas = sum(
        1 for q in quejas
        if q.estado in ["Resuelta", "Cerrada"]
    )

    pendientes = sum(
        1 for q in quejas
        if q.estado in ["Pendiente", "Abierta"]
    )

    en_proceso = sum(
        1 for q in quejas
        if q.estado == "En proceso"
    )

    prioritarias = sum(
        1 for q in quejas
        if q.severidad in ["Alta", "Crítica"]
    )

    porcentaje = round(
        resueltas * 100 / total, 1
    ) if total else 0

    # DICCIONARIOS PARA LAS GRÁFICAS
    por_mes = {}
    por_severidad = {}
    por_categoria = {}
    por_modelo = {}
    por_asesor = {}
    por_area = {}
    por_estado = {}

    def acumular(diccionario, valor):

        clave = (valor or "").strip()

        if not clave:
            clave = "Sin clasificar"

        diccionario[clave] = (
            diccionario.get(clave, 0) + 1
        )

    # PROCESAR LAS QUEJAS
    for q in quejas:

        if q.fecha:

            mes = q.fecha.strftime("%Y-%m")

            acumular(por_mes, mes)

        acumular(por_severidad, q.severidad)
        acumular(por_categoria, q.categoria)
        acumular(por_modelo, q.modelo)
        acumular(por_asesor, q.asesor)
        acumular(por_area, q.area)
        acumular(por_estado, q.estado)

    # ORDENAR MESES
    por_mes = dict(sorted(por_mes.items()))

    # ORDENAR DE MAYOR A MENOR
    def ordenar(datos):

        return dict(
            sorted(
                datos.items(),
                key=lambda x: x[1],
                reverse=True
            )
        )

    por_categoria = ordenar(por_categoria)
    por_modelo = ordenar(por_modelo)
    por_asesor = ordenar(por_asesor)
    por_area = ordenar(por_area)

    # PRINCIPALES INCIDENCIAS
    categoria_principal = max(
        por_categoria,
        key=por_categoria.get
    ) if por_categoria else "Sin datos"

    mes_principal = max(
        por_mes,
        key=por_mes.get
    ) if por_mes else "Sin datos"

    modelo_principal = max(
        por_modelo,
        key=por_modelo.get
    ) if por_modelo else "Sin datos"

    # INDICADORES
    indicadores = {
        "total": total,
        "resueltas": resueltas,
        "pendientes": pendientes,
        "en_proceso": en_proceso,
        "prioritarias": prioritarias,
        "porcentaje": porcentaje
    }

    # DATOS PARA LAS GRÁFICAS
    graficas = {
        "mes": por_mes,
        "severidad": por_severidad,
        "categoria": por_categoria,
        "modelo": por_modelo,
        "asesor": por_asesor,
        "area": por_area,
        "estado": por_estado
    }

    # INTERPRETACIÓN
    analisis = {
        "categoria_principal": categoria_principal,
        "mes_principal": mes_principal,
        "modelo_principal": modelo_principal
    }

    print("EJECUTANDO NUEVO MODULO DE ANALISIS")
    print("INDICADORES:", indicadores)

    return render_template(
        "usuario/analisis.html",
        indicadores=indicadores,
        graficas=graficas,
        analisis=analisis
    )

# ==========================================================
# CLASIFICACIÓN AUTOMÁTICA DE SEVERIDAD
# ==========================================================

PALABRAS_SEVERIDAD = {

    "Crítica": [
        "sin frenos",
        "frenos no responden",
        "falla de frenos",
        "perdida de frenos",
        "airbag encendido",
        "falla de airbag",
        "incendio",
        "humo del motor",
        "fuga de combustible",
        "fuga de gasolina",
        "perdida de direccion",
        "accidente",
        "choque",
        "aceleracion involuntaria",
        "se apaga en marcha",
        "rueda desprendida",
        "riesgo de seguridad",
        "falla de proteccion proactiva",
        "averia en sistema de proteccion proactiva",
        "peligro"
    ],

    "Alta": [
        "check engine",
        "falla de motor",
        "motor dañado",
        "transmision",
        "caja de velocidades",
        "no enciende",
        "no arranca",
        "perdida de potencia",
        "falla electrica",
        "sobrecalentamiento",
        "fuga de aceite",
        "fuga de anticongelante",
        "bateria descargada",
        "averia",
        "testigo encendido",
        "reparacion incorrecta",
        "vehiculo detenido",
        "falla mecanica",
        "falla recurrente",
        "no funciona",
        "testigo de motor"
    ],

    "Media": [
        "retraso",
        "mala atencion",
        "tiempo de espera",
        "ruido",
        "vibracion",
        "inconformidad",
        "incumplimiento",
        "mala comunicacion",
        "demora",
        "rayones",
        "golpes",
        "servicio deficiente",
        "refacciones pendientes",
        "falta de seguimiento",
        "entrega tardia",
        "cobro incorrecto",
        "mala experiencia",
        "no contestan",
        "cliente molesto",
        "trabajo incompleto",
        "revision de vida de frenos"
    ],

    "Baja": [
        "lavado",
        "limpieza",
        "factura",
        "facturacion",
        "cotizacion",
        "informacion",
        "consulta",
        "documentacion",
        "cita",
        "accesorios",
        "mantenimiento preventivo",
        "servicio de mantenimiento",
        "servicio de cortesia",
        "actualizacion de datos",
        "solicitud de documentos",
        "revision general",
        "programacion de cita",
        "duplicado de factura"
    ]
}

@app.route("/usuario/calidad")
def usuario_calidad():

    if not requiere_login():
        return redirect(url_for("inicio"))

    calidad = datos_calidad()

    print(
        "CAMPOS DE CALIDAD:",
        list(calidad.keys()),
        flush=True
    )

    return render_template(
        "usuario/calidad.html",
        calidad=calidad
    )

def normalizar(texto):
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return t.strip().lower()

def clasificar_severidad(descripcion):

    if not descripcion or not descripcion.strip():
        return "Sin clasificar"

    descripcion = normalizar(descripcion)

    descripcion = re.sub(r"[^a-z0-9\s]", " ", descripcion)

    descripcion = " ".join(descripcion.split())

    for severidad, palabras in PALABRAS_SEVERIDAD.items():

        for palabra in palabras:

            palabra = normalizar(palabra)

            patron = r"\b" + re.escape(palabra) + r"\b"

            if re.search(patron, descripcion):
                return severidad

    return "Sin clasificar"

def actualizar_severidades():

    quejas = Queja.query.all()

    actualizadas = 0

    try:

        for queja in quejas:

            severidad_actual = normalizar(
                queja.severidad or ""
            )

            if severidad_actual in [
                "",
                "sin asignar",
                "sin clasificar",
                "none",
                "null",
                "nan"
            ]:

                descripcion = normalizar(
                    queja.descripcion or ""
                )

                if descripcion in [
                    "", "none", "null", "nan"
                ]:
                    continue

                nueva_severidad = clasificar_severidad(
                    queja.descripcion
                )

                if normalizar(nueva_severidad or "") in [
                    "baja", "media", "alta", "critica"
                ]:

                    queja.severidad = nueva_severidad

                    actualizadas += 1

        db.session.commit()

        return actualizadas

    except Exception:

        db.session.rollback()

        raise

def clasificar_motivo(descripcion):

    texto = normalizar(descripcion or "")

    motivos = {
        "Demora en la entrega": [
            "retraso", "demora", "tardanza",
            "entrega tardia", "mucho tiempo",
            "no entregan", "tiempo de espera"
        ],

        "Mala atención al cliente": [
            "mala atencion", "grosero",
            "prepotente", "mal trato",
            "descortes", "falta de respeto"
        ],

        "Fallas mecánicas": [
            "motor", "transmision", "frenos",
            "vibracion", "ruido", "falla mecanica",
            "no enciende", "sobrecalentamiento"
        ],

        "Falta de comunicación": [
            "no responde", "no contesta",
            "no informa", "sin informacion",
            "no me llamaron", "falta de comunicacion",
            "no avisaron"
        ],

        "Problemas de facturación": [
            "factura", "facturacion",
            "cfdi", "cobro incorrecto",
            "cobro duplicado"
        ],

        "Costos elevados": [
            "caro", "precio elevado",
            "costo excesivo", "muy costoso",
            "precio excesivo"
        ],

        "Problemas con refacciones": [
            "refacciones", "repuestos",
            "falta de piezas", "sin piezas"
        ],

        "Problemas de garantía": [
            "garantia", "cobertura",
            "rechazo de garantia"
        ],

        "Calidad del servicio": [
            "mala reparacion", "trabajo incompleto",
            "mal servicio", "servicio deficiente",
            "no solucionaron", "sigue fallando"
        ],

        "Limpieza del vehículo": [
            "sucio", "manchas", "lavado",
            "polvo", "mala limpieza"
        ],

        "Daños al vehículo": [
            "rayon", "golpe", "abolladura",
            "danaron", "vehiculo danado",
            "pintura danada"
        ]
    }

    coincidencias = {}

    for motivo, palabras in motivos.items():

        puntos = sum(
            1 for palabra in palabras
            if palabra in texto
        )

        if puntos > 0:
            coincidencias[motivo] = puntos

    if coincidencias:
        return max(
            coincidencias,
            key=coincidencias.get
        )

    return "Sin clasificar"

def datos_reportes():

    fecha_inicio = request.args.get("fecha_inicio", "")
    fecha_fin = request.args.get("fecha_fin", "")
    area_filtro = request.args.get("area", "")
    severidad_filtro = request.args.get("severidad", "")
    estado_filtro = request.args.get("estado", "")

    # Una sola consulta a la base de datos
    todas_quejas = Queja.query.all()

    areas_disponibles = sorted({
        str(q.area).strip()
        for q in todas_quejas
        if q.area and str(q.area).strip()
    })

    def convertir_fecha(valor):
        try:
            return datetime.strptime(
                valor, "%Y-%m-%d"
            ).date()
        except (ValueError, TypeError):
            return None

    inicio = convertir_fecha(fecha_inicio)
    fin = convertir_fecha(fecha_fin)

    quejas = []

    # Aplicar filtros
    for q in todas_quejas:

        fecha = q.fecha

        if isinstance(fecha, datetime):
            fecha = fecha.date()

        if inicio and (not fecha or fecha < inicio):
            continue

        if fin and (not fecha or fecha > fin):
            continue

        if area_filtro and normalizar(q.area or "") != normalizar(area_filtro):
            continue

        if severidad_filtro and normalizar(q.severidad or "") != normalizar(severidad_filtro):
            continue

        if estado_filtro and normalizar(q.estado or "") != normalizar(estado_filtro):
            continue

        quejas.append(q)

    total = len(quejas)

    resueltas = 0
    pendientes = 0
    en_proceso = 0
    prioritarias = 0

    areas = Counter()
    motivos = Counter()
    severidades = Counter()
    estados = Counter()
    asesores = Counter()
    modelos = Counter()
    meses = Counter()
    categorias = Counter()

    def limpiar(valor, defecto):
        if valor is None:
            return defecto

        texto = str(valor).strip()

        if texto.lower() in ["", "none", "nan", "null"]:
            return defecto

        return texto

    for q in quejas:

        area = limpiar(q.area, "Sin área")
        asesor = limpiar(q.asesor, "Sin asesor")
        modelo = limpiar(q.modelo, "Sin modelo")
        categoria = limpiar(q.categoria, "Sin categoría")

        severidad = limpiar(
            q.severidad,
            "Sin clasificar"
        ).capitalize()

        estado = limpiar(
            q.estado,
            "Sin estado"
        ).capitalize()

        motivo = clasificar_motivo(q.descripcion)

        areas[area] += 1
        motivos[motivo] += 1
        severidades[severidad] += 1
        estados[estado] += 1
        asesores[asesor] += 1
        modelos[modelo] += 1
        categorias[categoria] += 1

        estado_normalizado = normalizar(estado)

        if estado_normalizado in ["resuelta", "resuelto"]:
            resueltas += 1

        elif estado_normalizado == "pendiente":
            pendientes += 1

        elif estado_normalizado == "en proceso":
            en_proceso += 1

        if normalizar(severidad) in ["alta", "critica"]:
            prioritarias += 1

        if q.fecha:
            mes = q.fecha.strftime("%Y-%m")
            meses[mes] += 1

    porcentaje = round(
        resueltas * 100 / total, 1
    ) if total else 0

    def preparar_grafica(contador, limite=None):

        elementos = contador.most_common(limite)

        return {
            "labels": [
                nombre for nombre, cantidad in elementos
            ],
            "values": [
                cantidad for nombre, cantidad in elementos
            ]
        }

    ranking_areas = []

    for posicion, (nombre, cantidad) in enumerate(
        areas.most_common(), start=1
    ):

        ranking_areas.append({
            "posicion": posicion,
            "nombre": nombre,
            "cantidad": cantidad,
            "porcentaje": round(
                cantidad * 100 / total, 1
            ) if total else 0
        })

    ranking_motivos = []

    for posicion, (nombre, cantidad) in enumerate(
        motivos.most_common(), start=1
    ):

        ranking_motivos.append({
            "posicion": posicion,
            "nombre": nombre,
            "cantidad": cantidad,
            "porcentaje": round(
                cantidad * 100 / total, 1
            ) if total else 0
        })

    area_principal = (
        areas.most_common(1)[0][0]
        if areas else "Sin información"
    )

    cantidad_area = (
        areas.most_common(1)[0][1]
        if areas else 0
    )

    motivos_identificados = Counter({
        nombre: cantidad
        for nombre, cantidad in motivos.items()
        if nombre != "Sin clasificar"
    })

    motivo_principal = (
        motivos_identificados.most_common(1)[0][0]
        if motivos_identificados else "Sin identificar"
    )

    cantidad_motivo = (
        motivos_identificados.most_common(1)[0][1]
        if motivos_identificados else 0
    )

    meses_ordenados = sorted(meses.items())

    return {

        "total": total,
        "resueltas": resueltas,
        "pendientes": pendientes,
        "en_proceso": en_proceso,
        "prioritarias": prioritarias,
        "porcentaje": porcentaje,

        "areas_disponibles": areas_disponibles,

        "filtros": {
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin,
            "area": area_filtro,
            "severidad": severidad_filtro,
            "estado": estado_filtro
        },

        "graficas": {
            "areas": preparar_grafica(areas),
            "motivos": preparar_grafica(motivos),
            "severidad": preparar_grafica(severidades),
            "estado": preparar_grafica(estados),
            "asesores": preparar_grafica(asesores, 10),
            "modelos": preparar_grafica(modelos, 10),
            "categorias": preparar_grafica(categorias),

            "meses": {
                "labels": [
                    mes for mes, cantidad in meses_ordenados
                ],
                "values": [
                    cantidad for mes, cantidad in meses_ordenados
                ]
            }
        },

        "ranking_areas": ranking_areas,
        "ranking_motivos": ranking_motivos,

        "conclusiones": {
            "area_principal": area_principal,
            "cantidad_area": cantidad_area,
            "motivo_principal": motivo_principal,
            "cantidad_motivo": cantidad_motivo,
            "sin_clasificar": motivos.get(
                "Sin clasificar", 0
            ),

            "porcentaje_area": round(
                cantidad_area * 100 / total, 1
            ) if total else 0,

            "porcentaje_motivo": round(
                cantidad_motivo * 100 / total, 1
            ) if total else 0
        }
    }

def texto(valor):
    if valor is None or pd.isna(valor):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def calcular_hash(orden, cliente, fecha, descripcion):
    base = "|".join([orden, cliente, str(fecha or ""), descripcion]).lower()
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


@app.route("/usuario/importar", methods=["GET", "POST"])
def usuario_importar():
    if not requiere_login():
        return redirect(url_for("inicio"))

    if not tiene_permiso("importar"):
        abort(403)

    if request.method == "POST":
        archivo = request.files.get("archivo")
        if not archivo or archivo.filename == "":
            flash("Selecciona un archivo Excel", "error")
            return redirect(url_for("usuario_importar"))

        try:
            df = pd.read_excel(archivo, dtype=object)
        except Exception as e:
            flash(f"No se pudo leer el archivo: {e}", "error")
            return redirect(url_for("usuario_importar"))

        df.columns = [normalizar(c) for c in df.columns]
        nuevas = 0
        duplicadas = 0

        for _, fila in df.iterrows():
            orden = texto(fila.get("orden"))
            cliente = texto(fila.get("cliente"))
            descripcion = texto(fila.get("observaciones"))

            fecha_ts = pd.to_datetime(fila.get("fecha alta"), errors="coerce", dayfirst=True)
            fecha = fecha_ts.date() if pd.notna(fecha_ts) else None

            if not (orden or cliente):
                continue  # fila vacía

            h = calcular_hash(orden, cliente, fecha, descripcion)
            if Queja.query.filter_by(hash_duplicado=h).first():
                duplicadas += 1
                continue

            telefono = (texto(fila.get("telefono movil"))
                        or texto(fila.get("telefono 1"))
                        or texto(fila.get("telefono 2")))

            queja = Queja(
                fecha=fecha,
                orden=orden,
                cliente=cliente,
                telefono=telefono,
                correo=texto(fila.get("correo electronico")),
                modelo=texto(fila.get("modelo")),
                placas=texto(fila.get("placas")),
                asesor=texto(fila.get("asesor")),
                descripcion=descripcion,
                categoria=texto(fila.get("tipo")),
                area=texto(fila.get("agencia")),
                severidad=clasificar_severidad(descripcion),
                estado="Pendiente",
                hash_duplicado=h,
            )
            db.session.add(queja)
            db.session.flush()
            queja.folio = f"SIAQ-{datetime.now().year}-{queja.id:06d}"
            nuevas += 1

        db.session.commit()
        flash(f"Importación completa: {nuevas} nuevas, {duplicadas} duplicadas (omitidas).", "success")
        return redirect(url_for("usuario_importar"))

    return render_template("usuario/importar.html")

@app.route("/usuario/reportes")
def usuario_reportes():
    if not requiere_login():
        return redirect(url_for("inicio"))
    reportes = datos_reportes()

    if not tiene_permiso("reportes"):
        abort(403)

    return render_template(
        "usuario/reportes.html",
        reportes=reportes
    )

@app.route("/usuario/perfil")
def usuario_perfil():
    if not requiere_login():
        return redirect(url_for("inicio"))

    usuario = Usuario.query.get(session.get("usuario_id"))
    return render_template(
        "usuario/perfil.html", 
        usuario=usuario, 
        current_user_foto = usuario.foto if usuario else None)

# =============== ELIMINAR ===============

@app.route("/admin/usuarios/<int:id>/eliminar", methods=["POST"])
def admin_eliminar_usuario(id):

    if not requiere_admin():
        return redirect(url_for("inicio"))

    usuario = Usuario.query.get_or_404(id)

    # IMPEDIR ELIMINAR LA PROPIA CUENTA

    if session.get("usuario_id") == usuario.id:

        flash(
            "No puedes eliminar tu propia cuenta",
            "error"
        )

        return redirect(url_for("admin_usuarios"))

    # PROTEGER AL ULTIMO ADMINISTRADOR

    if usuario.rol == "admin":

        total_admin = Usuario.query.filter_by(
            rol="admin"
        ).count()

        if total_admin <= 1:

            flash(
                "No puedes eliminar al último administrador",
                "error"
            )

            return redirect(url_for("admin_usuarios"))

    # ELIMINAR USUARIO

    try:

        nombre = usuario.nombre

        db.session.delete(usuario)
        db.session.commit()

        flash(
            f"Usuario {nombre} eliminado correctamente",
            "success"
        )

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Error al eliminar usuario"
        )

        flash(
            "No se pudo eliminar el usuario",
            "error"
        )

    return redirect(url_for("admin_usuarios"))

# ============== EDITAR ==================


@app.route("/admin/usuarios/<int:id>/editar", methods=["GET", "POST"])
def admin_editar_usuario(id):

    if not requiere_admin():
        return redirect(url_for("inicio"))

    usuario = Usuario.query.get_or_404(id)

    if request.method == "POST":
        csrf.protect()
        nombre = request.form.get("nombre", "").strip()
        email = request.form.get("email", "").strip()
        rol = request.form.get("rol", "usuario")
        cambiar_password = (
            request.form.get("cambiar_password") == "1"
        )

        password = request.form.get("password", "")

        # VALIDAR DATOS OBLIGATORIOS

        if not nombre or not email:
            flash(
                "Nombre y correo son obligatorios",
                "error"
            )
            return redirect(
                url_for("admin_editar_usuario", id=id)
            )

        # VALIDAR ROL

        if rol not in ["usuario", "admin"]:

            flash("El rol seleccionado no es válido", "error")

            return redirect(
                url_for("admin_editar_usuario", id=id)
            )

        # PROTEGER EL ROL DEL ADMINISTRADOR

        if usuario.rol == "admin" and rol != "admin":

            if session.get("usuario_id") == usuario.id:

                flash(
                    "No puedes cambiar tu propio rol de administrador",
                    "error"
                )

                return redirect(
                    url_for("admin_editar_usuario", id=id)
                )

            total_admin = Usuario.query.filter_by(
                rol="admin"
            ).count()

            if total_admin <= 1:

                flash(
                    "El sistema debe conservar al menos un administrador",
                    "error"
                )

                return redirect(
                    url_for("admin_editar_usuario", id=id)
                )

        # EVITAR CORREOS DUPLICADOS

        otro = Usuario.query.filter(
            Usuario.email == email,
            Usuario.id != id
        ).first()

        if otro:

            flash("Ese correo ya está en uso", "error")

            return redirect(
                url_for("admin_editar_usuario", id=id)
            )

        # VALIDAR CAMBIO DE CONTRASEÑA

        if cambiar_password:

            if len(password) < 8:

                flash(
                    "La contraseña debe tener al menos 8 caracteres",
                    "error"
                )

                return redirect(
                    url_for("admin_editar_usuario", id=id)
                )

        # ACTUALIZAR INFORMACION

        try:

            usuario.nombre = nombre
            usuario.email = email
            usuario.rol = rol

            # CAMBIAR CONTRASEÑA SOLO SI FUE AUTORIZADO

            if cambiar_password:

                usuario.password = generate_password_hash(
                    password
                )

            db.session.commit()

            if cambiar_password:

                flash(
                    "Usuario y contraseña actualizados correctamente",
                    "success"
                )

            else:

                flash(
                    "Usuario actualizado correctamente",
                    "success"
                )

        except Exception:

            db.session.rollback()

            app.logger.exception(
                "Error al actualizar usuario"
            )

            flash(
                "No se pudieron guardar los cambios",
                "error"
            )

            return redirect(
                url_for("admin_editar_usuario", id=id)
            )

        return redirect(url_for("admin_usuarios"))

    return render_template(
        "admin/editar_usuario.html",
        usuario=usuario
    )

# ==========================================
# ERROR 403 - ACCESO DENEGADO
# ==========================================

@app.errorhandler(403)
def acceso_denegado(error):

    return render_template("errores/403.html"), 403

# ==========================================================
# EJECUTAR
# ==========================================================

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5001,
        debug=True,
        use_reloader=False,
        threaded=True
    )
