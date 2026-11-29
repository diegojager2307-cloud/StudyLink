from pathlib import Path
import csv
import os
import json
import hmac
import base64
import hashlib
import secrets
import uuid
import threading
import logging
import base64
import mimetypes
import unicodedata
import re
from datetime import datetime, timezone, timedelta

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from google.adk.runners import InMemoryRunner

from agente import (
    web_agent,
    consultar_cursos_plataforma,
    consultar_resumen_plataforma,
    consultar_grupos_por_curso_plataforma,
    consultar_grupos_publicados,
)
from seguridad import consulta_restringida, MENSAJE_PRIVACIDAD


logger = logging.getLogger("studylink")

app = FastAPI(title="StudyLink", version="2.1.0")


@app.get("/health", include_in_schema=False)
def health_check():
    """Endpoint liviano para la comprobación de salud de Render."""
    return {"status": "ok"}
CARPETA = Path(__file__).resolve().parent
PAGINA = CARPETA / "static" / "index.html"
DATOS_WEB = CARPETA / "data" / "web"
ARCHIVO_USUARIOS = DATOS_WEB / "usuarios.csv"
ARCHIVO_GRUPOS = DATOS_WEB / "grupos_publicos.csv"
ARCHIVO_SOLICITUDES = DATOS_WEB / "solicitudes.csv"
ARCHIVO_PUBLICACIONES = DATOS_WEB / "publicaciones.csv"
CARPETA_DOCUMENTOS = DATOS_WEB / "documentos"
MAX_DOCUMENTO_BYTES = 4 * 1024 * 1024
EXTENSIONES_DOCUMENTO = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".txt"}
ARCHIVO_CURSOS = CARPETA / "data" / "cursos.csv"
NOMBRE_COOKIE = "studylink_session"
DURACION_SESION = 60 * 60 * 24 * 7
CORREO_ADMIN = "diego.monterogeri@gmail.com"
CLAVE_SESION = os.getenv("STUDYLINK_SECRET_KEY", "cambiar-esta-clave-antes-de-publicar-studyLink")
ES_PRODUCCION = os.getenv("STUDYLINK_HTTPS", "false").lower() == "true"
if ES_PRODUCCION and (
    len(CLAVE_SESION) < 32
    or "cambiar" in CLAVE_SESION.lower()
    or "pega_aqui" in CLAVE_SESION.lower()
):
    raise RuntimeError("Configura STUDYLINK_SECRET_KEY con una clave aleatoria larga antes de publicar StudyLink con HTTPS.")
BLOQUEO_ARCHIVOS = threading.Lock()

ENCABEZADOS = {
    ARCHIVO_USUARIOS: ["id", "nombre", "correo", "institucion", "tipo_institucion", "salt", "password_hash", "fecha_registro"],
    ARCHIVO_GRUPOS: ["id", "creador_id", "nombre", "curso", "institucion", "alcance", "modalidad", "horario", "max_integrantes", "descripcion", "fecha_creacion", "activo"],
    ARCHIVO_SOLICITUDES: ["id", "grupo_id", "estudiante_id", "mensaje", "estado", "fecha"],
    ARCHIVO_PUBLICACIONES: ["id", "grupo_id", "autor_id", "tipo", "contenido", "archivo_nombre", "archivo_ruta", "fecha"],
}


def asegurar_archivos():
    DATOS_WEB.mkdir(parents=True, exist_ok=True)
    CARPETA_DOCUMENTOS.mkdir(parents=True, exist_ok=True)
    for ruta, encabezados in ENCABEZADOS.items():
        if not ruta.exists():
            with ruta.open("w", newline="", encoding="utf-8") as archivo:
                csv.DictWriter(archivo, fieldnames=encabezados).writeheader()


def leer_filas(ruta):
    asegurar_archivos()
    with ruta.open("r", newline="", encoding="utf-8") as archivo:
        return list(csv.DictReader(archivo))


def guardar_filas(ruta, filas):
    asegurar_archivos()
    encabezados = ENCABEZADOS[ruta]
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    with temporal.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=encabezados)
        escritor.writeheader()
        escritor.writerows(filas)
    temporal.replace(ruta)


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def correo_normalizado(correo):
    return str(correo or "").strip().lower()


def es_administrador(usuario):
    """El correo configurado identifica al administrador global de StudyLink."""
    return bool(usuario and correo_normalizado(usuario.get("correo")) == CORREO_ADMIN)


def es_administrador_id(usuario_id):
    """Comprueba el rol por ID sin confiar en datos enviados por el navegador."""
    if not usuario_id:
        return False
    return any(
        usuario.get("id") == usuario_id and es_administrador(usuario)
        for usuario in leer_filas(ARCHIVO_USUARIOS)
    )


def crear_hash_contrasena(contrasena, salt=None):
    salt = salt or secrets.token_hex(16)
    resultado = hashlib.pbkdf2_hmac("sha256", contrasena.encode("utf-8"), bytes.fromhex(salt), 310000)
    return salt, resultado.hex()


def verificar_contrasena(contrasena, salt, hash_guardado):
    _, hash_actual = crear_hash_contrasena(contrasena, salt)
    return hmac.compare_digest(hash_actual, hash_guardado)


def codificar_token(usuario_id):
    carga = json.dumps({"sub": usuario_id, "exp": int((datetime.now(timezone.utc) + timedelta(seconds=DURACION_SESION)).timestamp())}, separators=(",", ":")).encode("utf-8")
    cuerpo = base64.urlsafe_b64encode(carga).decode("ascii").rstrip("=")
    firma = hmac.new(CLAVE_SESION.encode("utf-8"), cuerpo.encode("ascii"), hashlib.sha256).digest()
    firma_txt = base64.urlsafe_b64encode(firma).decode("ascii").rstrip("=")
    return cuerpo + "." + firma_txt


def leer_token(token):
    try:
        cuerpo, firma_txt = token.split(".", 1)
        firma = base64.urlsafe_b64decode(firma_txt + "=" * (-len(firma_txt) % 4))
        firma_esperada = hmac.new(CLAVE_SESION.encode("utf-8"), cuerpo.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(firma, firma_esperada):
            return None
        carga = base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4))
        datos = json.loads(carga.decode("utf-8"))
        if int(datos.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return datos.get("sub")
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def usuario_actual(request: Request):
    token = request.cookies.get(NOMBRE_COOKIE)
    if not token:
        return None
    usuario_id = leer_token(token)
    if not usuario_id:
        return None
    for usuario in leer_filas(ARCHIVO_USUARIOS):
        if usuario["id"] == usuario_id:
            return usuario
    return None


def exigir_usuario(request: Request):
    usuario = usuario_actual(request)
    if usuario is None:
        raise HTTPException(status_code=401, detail="Inicia sesión para realizar esta acción.")
    return usuario


def datos_usuario(usuario):
    administrador = es_administrador(usuario)
    return {
        "id": usuario["id"],
        "nombre": usuario["nombre"],
        "correo": usuario["correo"],
        "institucion": usuario["institucion"],
        "tipo_institucion": usuario["tipo_institucion"],
        "es_admin": administrador,
        "rol": "administrador" if administrador else "estudiante",
    }


def obtener_cursos():
    if not ARCHIVO_CURSOS.exists():
        return []
    with ARCHIVO_CURSOS.open("r", newline="", encoding="utf-8") as archivo:
        return list(csv.DictReader(archivo))


def obtener_cursos_plataforma():
    """Combina el catálogo inicial con las asignaturas usadas en grupos publicados."""
    cursos = {}
    for curso in obtener_cursos():
        nombre = curso.get("nombre", "").strip()
        if nombre:
            cursos[nombre.casefold()] = {
                "codigo": curso.get("codigo", ""),
                "nombre": nombre,
            }

    for grupo in leer_filas(ARCHIVO_GRUPOS):
        if grupo.get("activo") == "1":
            nombre = grupo.get("curso", "").strip()
            if nombre and nombre.casefold() not in cursos:
                cursos[nombre.casefold()] = {"codigo": "", "nombre": nombre}

    return sorted(cursos.values(), key=lambda fila: fila["nombre"].casefold())


def obtener_dashboard():
    """Devuelve estadísticas agregadas de las cuentas y grupos de la plataforma web."""
    cursos = obtener_cursos_plataforma()
    usuarios = leer_filas(ARCHIVO_USUARIOS)
    grupos = [g for g in leer_filas(ARCHIVO_GRUPOS) if g.get("activo") == "1"]
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)

    conteo_grupos = {}
    conteo_participaciones = {}
    nombres_curso = {c["nombre"].casefold(): c for c in cursos}

    for grupo in grupos:
        nombre = grupo.get("curso", "Sin curso").strip() or "Sin curso"
        clave = nombre.casefold()
        if clave not in nombres_curso:
            nombres_curso[clave] = {"codigo": "", "nombre": nombre}
        conteo_grupos[clave] = conteo_grupos.get(clave, 0) + 1
        aceptadas = sum(
            1 for solicitud in solicitudes
            if solicitud["grupo_id"] == grupo["id"] and solicitud["estado"] == "aceptada"
        )
        conteo_participaciones[clave] = conteo_participaciones.get(clave, 0) + 1 + aceptadas

    cursos = sorted(nombres_curso.values(), key=lambda fila: fila["nombre"].casefold())
    grupos_por_curso = []
    participaciones_por_curso = []

    for curso in cursos:
        clave = curso["nombre"].casefold()
        grupos_por_curso.append({
            "codigo_curso": curso["codigo"],
            "curso": curso["nombre"],
            "cantidad_grupos": conteo_grupos.get(clave, 0),
        })
        cantidad = conteo_participaciones.get(clave, 0)
        if cantidad > 0:
            participaciones_por_curso.append({
                "curso": curso["nombre"],
                "cantidad_participaciones": cantidad,
            })

    return {
        "resumen": {
            "total_cursos": len(cursos),
            "total_estudiantes": len(usuarios),
            "total_grupos": len(grupos),
            "total_participaciones": sum(conteo_participaciones.values()),
        },
        "cursos": {"cantidad": len(cursos), "cursos": cursos},
        "grupos_por_curso": grupos_por_curso,
        "participaciones_por_curso": participaciones_por_curso,
        "actualizado_en": ahora(),
    }


def grupo_publico(grupo, solicitudes):
    aceptadas = sum(1 for s in solicitudes if s["grupo_id"] == grupo["id"] and s["estado"] == "aceptada")
    max_integrantes = int(grupo["max_integrantes"])
    ocupados = 1 + aceptadas  # El creador ocupa una plaza.
    return {
        "id": grupo["id"],
        "nombre": grupo["nombre"],
        "curso": grupo["curso"],
        "institucion": grupo["institucion"] if grupo["alcance"] == "institucion" else "Abierto a estudiantes de cualquier institución",
        "alcance": grupo["alcance"],
        "modalidad": grupo["modalidad"],
        "horario": grupo["horario"],
        "max_integrantes": max_integrantes,
        "integrantes_actuales": ocupados,
        "vacantes": max(0, max_integrantes - ocupados),
        "descripcion": grupo["descripcion"],
        "activo": grupo["activo"] == "1",
        "fecha_creacion": grupo["fecha_creacion"],
    }


def tiene_acceso_grupo(grupo, usuario_id, solicitudes):
    """El creador, el administrador global y los integrantes aceptados tienen acceso."""
    if grupo["creador_id"] == usuario_id or es_administrador_id(usuario_id):
        return True
    return any(
        solicitud["grupo_id"] == grupo["id"]
        and solicitud["estudiante_id"] == usuario_id
        and solicitud["estado"] == "aceptada"
        for solicitud in solicitudes
    )


def normalizar_texto(texto):
    texto = unicodedata.normalize("NFD", str(texto or "").casefold())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


class Pregunta(BaseModel):
    texto: str = Field(min_length=1, max_length=500)


class Registro(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    correo: str = Field(min_length=5, max_length=120)
    institucion: str = Field(min_length=2, max_length=120)
    tipo_institucion: str = Field(min_length=2, max_length=40)
    contrasena: str = Field(min_length=8, max_length=100)


class Acceso(BaseModel):
    correo: str = Field(min_length=5, max_length=120)
    contrasena: str = Field(min_length=8, max_length=100)


class NuevoGrupo(BaseModel):
    nombre: str = Field(min_length=3, max_length=80)
    curso: str = Field(min_length=2, max_length=80)
    alcance: str = Field(pattern="^(institucion|abierto)$")
    modalidad: str = Field(pattern="^(Presencial|Virtual|Híbrida)$")
    horario: str = Field(min_length=3, max_length=100)
    max_integrantes: int = Field(ge=2, le=20)
    descripcion: str = Field(min_length=10, max_length=500)


class SolicitudUnion(BaseModel):
    mensaje: str = Field(default="Hola, me gustaría unirme a este grupo.", max_length=300)


class DecisionSolicitud(BaseModel):
    decision: str = Field(pattern="^(aceptada|rechazada)$")


class NuevaPublicacion(BaseModel):
    tipo: str = Field(pattern="^(mensaje|pregunta|opinion|aviso|documento)$")
    contenido: str = Field(default="", max_length=2000)
    archivo_nombre: str = Field(default="", max_length=180)
    archivo_base64: str = Field(default="", max_length=6000000)


@app.on_event("startup")
def iniciar_datos_web():
    asegurar_archivos()


@app.get("/")
def mostrar_pagina():
    return FileResponse(PAGINA, headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache", "Expires": "0"})


@app.get("/api/cursos")
def listar_cursos():
    return obtener_cursos_plataforma()


@app.get("/api/dashboard")
def consultar_dashboard():
    return obtener_dashboard()


@app.get("/api/grupos")
def listar_grupos(request: Request, curso: str = "", institucion: str = "", modalidad: str = ""):
    grupos = leer_filas(ARCHIVO_GRUPOS)
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    usuario = usuario_actual(request)
    resultado = []
    for grupo in grupos:
        if grupo["activo"] != "1":
            continue
        # Los grupos privados solo aparecen a usuarios de la misma institución.
        administrador = es_administrador(usuario)
        if grupo.get("alcance") == "institucion":
            if not administrador and (usuario is None or usuario.get("institucion", "").casefold() != grupo.get("institucion", "").casefold()):
                continue
        dato = grupo_publico(grupo, solicitudes)
        solicitud_usuario = next((
            s for s in reversed(solicitudes)
            if usuario is not None and s["grupo_id"] == grupo["id"]
            and s["estudiante_id"] == usuario["id"]
        ), None)
        dato["estado_solicitud"] = "aceptada" if administrador else (solicitud_usuario["estado"] if solicitud_usuario else "")
        dato["es_creador"] = bool(usuario and grupo["creador_id"] == usuario["id"])
        dato["es_admin"] = administrador
        dato["tiene_acceso"] = bool(usuario and (administrador or tiene_acceso_grupo(grupo, usuario["id"], solicitudes)))
        if dato["vacantes"] <= 0 and not dato["tiene_acceso"]:
            continue
        if curso and curso.lower() not in dato["curso"].lower():
            continue
        if institucion and grupo["alcance"] != "abierto" and institucion.lower() not in grupo["institucion"].lower():
            continue
        if modalidad and modalidad != dato["modalidad"]:
            continue
        resultado.append(dato)
    resultado.sort(key=lambda fila: fila["fecha_creacion"], reverse=True)
    return {"cantidad": len(resultado), "grupos": resultado}


@app.get("/api/grupos/{grupo_id}/detalle")
def detalle_grupo_publico(grupo_id: str, request: Request):
    """Muestra los datos públicos del grupo sin exponer identidades de estudiantes."""
    grupo = next(
        (g for g in leer_filas(ARCHIVO_GRUPOS) if g["id"] == grupo_id and g.get("activo") == "1"),
        None,
    )
    if grupo is None:
        raise HTTPException(status_code=404, detail="No se encontró un grupo disponible.")

    usuario = usuario_actual(request)
    if grupo.get("alcance") == "institucion":
        if not es_administrador(usuario) and (usuario is None or usuario.get("institucion", "").casefold() != grupo.get("institucion", "").casefold()):
            raise HTTPException(status_code=404, detail="No se encontró un grupo disponible.")

    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    dato = grupo_publico(grupo, solicitudes)
    return {
        "id": dato["id"],
        "nombre": dato["nombre"],
        "curso": dato["curso"],
        "institucion": dato["institucion"],
        "alcance": dato["alcance"],
        "modalidad": dato["modalidad"],
        "horario": dato["horario"],
        "max_integrantes": dato["max_integrantes"],
        "integrantes_actuales": dato["integrantes_actuales"],
        "vacantes": dato["vacantes"],
        "descripcion": dato["descripcion"],
        "fecha_creacion": dato["fecha_creacion"],
    }


@app.post("/api/registro")
def registrar_usuario(datos: Registro, response: Response):
    correo = correo_normalizado(datos.correo)
    if "@" not in correo or correo.startswith("@") or correo.endswith("@"):
        raise HTTPException(status_code=400, detail="Ingresa un correo válido.")
    if datos.tipo_institucion not in ["Universidad", "Instituto", "Colegio"]:
        raise HTTPException(status_code=400, detail="Selecciona Universidad, Instituto o Colegio.")
    with BLOQUEO_ARCHIVOS:
        usuarios = leer_filas(ARCHIVO_USUARIOS)
        if any(u["correo"].lower() == correo for u in usuarios):
            raise HTTPException(status_code=409, detail="Ese correo ya tiene una cuenta. Inicia sesión.")
        salt, password_hash = crear_hash_contrasena(datos.contrasena)
        usuario = {
            "id": uuid.uuid4().hex,
            "nombre": datos.nombre.strip(),
            "correo": correo,
            "institucion": datos.institucion.strip(),
            "tipo_institucion": datos.tipo_institucion,
            "salt": salt,
            "password_hash": password_hash,
            "fecha_registro": ahora(),
        }
        usuarios.append(usuario)
        guardar_filas(ARCHIVO_USUARIOS, usuarios)
    response.set_cookie(NOMBRE_COOKIE, codificar_token(usuario["id"]), httponly=True, secure=ES_PRODUCCION, samesite="lax", max_age=DURACION_SESION, path="/")
    return {"mensaje": "Cuenta creada correctamente.", "usuario": datos_usuario(usuario)}


@app.post("/api/login")
def iniciar_sesion(datos: Acceso, response: Response):
    correo = correo_normalizado(datos.correo)
    for usuario in leer_filas(ARCHIVO_USUARIOS):
        if usuario["correo"].lower() == correo and verificar_contrasena(datos.contrasena, usuario["salt"], usuario["password_hash"]):
            response.set_cookie(NOMBRE_COOKIE, codificar_token(usuario["id"]), httponly=True, secure=ES_PRODUCCION, samesite="lax", max_age=DURACION_SESION, path="/")
            return {"mensaje": "Sesión iniciada.", "usuario": datos_usuario(usuario)}
    raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos.")


@app.post("/api/logout")
def cerrar_sesion(response: Response):
    response.delete_cookie(NOMBRE_COOKIE, path="/")
    return {"mensaje": "Sesión cerrada."}


@app.get("/api/me")
def obtener_sesion(request: Request):
    usuario = usuario_actual(request)
    return {"autenticado": usuario is not None, "usuario": datos_usuario(usuario) if usuario else None}


@app.post("/api/grupos")
def crear_grupo(datos: NuevoGrupo, request: Request):
    usuario = exigir_usuario(request)
    if datos.alcance == "institucion":
        institucion = usuario["institucion"]
    else:
        institucion = "Todas las instituciones"
    nuevo = {
        "id": uuid.uuid4().hex,
        "creador_id": usuario["id"],
        "nombre": datos.nombre.strip(),
        "curso": datos.curso.strip(),
        "institucion": institucion,
        "alcance": datos.alcance,
        "modalidad": datos.modalidad,
        "horario": datos.horario.strip(),
        "max_integrantes": str(datos.max_integrantes),
        "descripcion": datos.descripcion.strip(),
        "fecha_creacion": ahora(),
        "activo": "1",
    }
    with BLOQUEO_ARCHIVOS:
        grupos = leer_filas(ARCHIVO_GRUPOS)
        grupos.append(nuevo)
        guardar_filas(ARCHIVO_GRUPOS, grupos)
    return {"mensaje": "Tu grupo ya está publicado.", "grupo": grupo_publico(nuevo, leer_filas(ARCHIVO_SOLICITUDES))}


@app.delete("/api/grupos/{grupo_id}")
def eliminar_grupo(grupo_id: str, request: Request):
    """Desactiva un grupo únicamente cuando la solicitud la realiza su creador."""
    usuario = exigir_usuario(request)
    with BLOQUEO_ARCHIVOS:
        grupos = leer_filas(ARCHIVO_GRUPOS)
        grupo = next((g for g in grupos if g["id"] == grupo_id), None)
        if grupo is None or grupo.get("activo") != "1":
            raise HTTPException(status_code=404, detail="No se encontró un grupo activo con ese identificador.")
        if grupo["creador_id"] != usuario["id"]:
            raise HTTPException(status_code=403, detail="Solo el creador del grupo puede eliminarlo.")

        # Se conserva el registro como histórico y se oculta de las publicaciones.
        grupo["activo"] = "0"
        guardar_filas(ARCHIVO_GRUPOS, grupos)

        # Las solicitudes pendientes dejan de estar vigentes al desactivar el grupo.
        solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
        for solicitud in solicitudes:
            if solicitud["grupo_id"] == grupo_id and solicitud["estado"] == "pendiente":
                solicitud["estado"] = "rechazada"
        guardar_filas(ARCHIVO_SOLICITUDES, solicitudes)

    return {"mensaje": "El grupo se eliminó correctamente."}


@app.post("/api/grupos/{grupo_id}/solicitudes")
def solicitar_union(grupo_id: str, datos: SolicitudUnion, request: Request):
    usuario = exigir_usuario(request)
    with BLOQUEO_ARCHIVOS:
        grupos = leer_filas(ARCHIVO_GRUPOS)
        grupo = next((g for g in grupos if g["id"] == grupo_id and g["activo"] == "1"), None)
        if grupo is None:
            raise HTTPException(status_code=404, detail="El grupo ya no está disponible.")
        if es_administrador(usuario):
            return {
                "mensaje": "Tienes acceso de administrador a este grupo.",
                "estado": "aceptada", "solicitud_id": "", "grupo_id": grupo_id,
            }
        if grupo["creador_id"] == usuario["id"]:
            raise HTTPException(status_code=400, detail="No puedes solicitar unirte a tu propio grupo.")
        if grupo["alcance"] == "institucion" and grupo["institucion"].casefold() != usuario["institucion"].casefold():
            raise HTTPException(status_code=403, detail="Este grupo está dirigido a estudiantes de su institución.")

        solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
        existente = next((s for s in reversed(solicitudes)
                          if s["grupo_id"] == grupo_id and s["estudiante_id"] == usuario["id"]), None)
        if existente and existente["estado"] in ["pendiente", "aceptada"]:
            return {
                "mensaje": "Ya tienes una solicitud pendiente." if existente["estado"] == "pendiente" else "Ya formas parte de este grupo.",
                "estado": existente["estado"], "solicitud_id": existente["id"], "grupo_id": grupo_id,
            }

        if grupo_publico(grupo, solicitudes)["vacantes"] <= 0:
            raise HTTPException(status_code=409, detail="El grupo ya completó sus vacantes.")

        if existente and existente["estado"] == "rechazada":
            existente["estado"] = "pendiente"
            existente["mensaje"] = datos.mensaje.strip()
            existente["fecha"] = ahora()
            solicitud_id = existente["id"]
        else:
            nueva = {
                "id": uuid.uuid4().hex, "grupo_id": grupo_id,
                "estudiante_id": usuario["id"], "mensaje": datos.mensaje.strip(),
                "estado": "pendiente", "fecha": ahora(),
            }
            solicitudes.append(nueva)
            solicitud_id = nueva["id"]
        guardar_filas(ARCHIVO_SOLICITUDES, solicitudes)

    return {
        "mensaje": "Solicitud enviada. El creador del grupo podrá revisarla.",
        "estado": "pendiente", "solicitud_id": solicitud_id, "grupo_id": grupo_id,
    }


@app.get("/api/mi-espacio")
def mi_espacio(request: Request):
    usuario = exigir_usuario(request)
    grupos = leer_filas(ARCHIVO_GRUPOS)
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    usuarios = {u["id"]: u for u in leer_filas(ARCHIVO_USUARIOS)}

    mis_grupos = [grupo_publico(g, solicitudes) for g in grupos
                  if g["creador_id"] == usuario["id"] and g.get("activo") == "1"]
    grupos_acceso = []
    for grupo in grupos:
        if grupo.get("activo") != "1" or not tiene_acceso_grupo(grupo, usuario["id"], solicitudes):
            continue
        dato = grupo_publico(grupo, solicitudes)
        dato["rol"] = "administrador" if es_administrador(usuario) else ("creador" if grupo["creador_id"] == usuario["id"] else "integrante")
        grupos_acceso.append(dato)
    grupos_acceso.sort(key=lambda fila: fila["fecha_creacion"], reverse=True)

    solicitudes_enviadas = []
    solicitudes_recibidas = []
    for solicitud in solicitudes:
        grupo = next((g for g in grupos if g["id"] == solicitud["grupo_id"]), None)
        if grupo is None or grupo.get("activo") != "1":
            continue
        if solicitud["estudiante_id"] == usuario["id"] and not es_administrador(usuario):
            solicitudes_enviadas.append({
                "id": solicitud["id"], "grupo_id": grupo["id"], "grupo": grupo["nombre"],
                "curso": grupo["curso"], "estado": solicitud["estado"], "fecha": solicitud["fecha"],
            })
        if grupo["creador_id"] == usuario["id"] or es_administrador(usuario):
            if solicitud["estudiante_id"] == usuario["id"]:
                continue
            solicitante = usuarios.get(solicitud["estudiante_id"])
            solicitudes_recibidas.append({
                "id": solicitud["id"], "grupo_id": grupo["id"], "grupo": grupo["nombre"],
                "nombre": solicitante["nombre"] if solicitante else "Estudiante",
                "institucion": solicitante["institucion"] if solicitante else "",
                "mensaje": solicitud["mensaje"], "estado": solicitud["estado"],
            })

    return {
        "grupos": mis_grupos,
        "grupos_acceso": grupos_acceso,
        "solicitudes_enviadas": solicitudes_enviadas,
        "solicitudes_recibidas": solicitudes_recibidas,
    }


@app.post("/api/solicitudes/{solicitud_id}/decision")
def decidir_solicitud(solicitud_id: str, datos: DecisionSolicitud, request: Request):
    usuario = exigir_usuario(request)
    with BLOQUEO_ARCHIVOS:
        solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
        grupos = leer_filas(ARCHIVO_GRUPOS)
        solicitud = next((s for s in solicitudes if s["id"] == solicitud_id), None)
        if solicitud is None:
            raise HTTPException(status_code=404, detail="No se encontró la solicitud.")
        grupo = next((g for g in grupos if g["id"] == solicitud["grupo_id"]), None)
        if grupo is None or (grupo["creador_id"] != usuario["id"] and not es_administrador(usuario)):
            raise HTTPException(status_code=403, detail="No tienes permiso para gestionar esta solicitud.")
        if solicitud["estado"] != "pendiente":
            raise HTTPException(status_code=409, detail="Esta solicitud ya fue atendida.")
        if datos.decision == "aceptada" and grupo_publico(grupo, solicitudes)["vacantes"] <= 0:
            raise HTTPException(status_code=409, detail="El grupo ya no tiene vacantes.")
        solicitud["estado"] = datos.decision
        guardar_filas(ARCHIVO_SOLICITUDES, solicitudes)
    return {"mensaje": "Solicitud " + datos.decision + ".", "estado": datos.decision}


@app.get("/api/grupos/{grupo_id}/espacio")
def consultar_espacio_grupo(grupo_id: str, request: Request):
    usuario = exigir_usuario(request)
    grupos = leer_filas(ARCHIVO_GRUPOS)
    grupo = next((g for g in grupos if g["id"] == grupo_id and g.get("activo") == "1"), None)
    if grupo is None:
        raise HTTPException(status_code=404, detail="No se encontró el grupo.")
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    if not tiene_acceso_grupo(grupo, usuario["id"], solicitudes):
        raise HTTPException(status_code=403, detail="Solo el creador y los integrantes aceptados pueden ver este espacio.")

    usuarios = {u["id"]: u["nombre"] for u in leer_filas(ARCHIVO_USUARIOS)}
    resultado = []
    for publicacion in leer_filas(ARCHIVO_PUBLICACIONES):
        if publicacion["grupo_id"] != grupo_id:
            continue
        resultado.append({
            "id": publicacion["id"], "tipo": publicacion["tipo"],
            "contenido": publicacion["contenido"], "archivo_nombre": publicacion["archivo_nombre"],
            "autor": usuarios.get(publicacion["autor_id"], "Integrante"),
            "fecha": publicacion["fecha"],
        })
    resultado.sort(key=lambda fila: fila["fecha"], reverse=True)
    return {"grupo": grupo_publico(grupo, solicitudes), "publicaciones": resultado}


@app.post("/api/grupos/{grupo_id}/publicaciones")
def publicar_en_grupo(grupo_id: str, datos: NuevaPublicacion, request: Request):
    usuario = exigir_usuario(request)
    grupos = leer_filas(ARCHIVO_GRUPOS)
    grupo = next((g for g in grupos if g["id"] == grupo_id and g.get("activo") == "1"), None)
    if grupo is None:
        raise HTTPException(status_code=404, detail="No se encontró el grupo.")
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    if not tiene_acceso_grupo(grupo, usuario["id"], solicitudes):
        raise HTTPException(status_code=403, detail="Solo los integrantes aceptados pueden publicar en este grupo.")

    contenido = datos.contenido.strip()
    archivo_nombre = datos.archivo_nombre.replace("\\", "/").split("/")[-1].strip()
    archivo_ruta = ""
    if datos.archivo_base64:
        extension = Path(archivo_nombre).suffix.lower()
        if not archivo_nombre or extension not in EXTENSIONES_DOCUMENTO:
            raise HTTPException(status_code=400, detail="Adjunta un documento PDF, Word, PowerPoint, Excel o TXT.")
        try:
            contenido_archivo = base64.b64decode(datos.archivo_base64, validate=True)
        except (ValueError, base64.binascii.Error):
            raise HTTPException(status_code=400, detail="No se pudo leer el documento adjunto.")
        if not contenido_archivo or len(contenido_archivo) > MAX_DOCUMENTO_BYTES:
            raise HTTPException(status_code=400, detail="El documento debe pesar como máximo 4 MB.")
        archivo_ruta = uuid.uuid4().hex + extension
        (CARPETA_DOCUMENTOS / archivo_ruta).write_bytes(contenido_archivo)
    elif archivo_nombre:
        raise HTTPException(status_code=400, detail="No se recibió el contenido del documento adjunto.")
    if not contenido and not archivo_ruta:
        raise HTTPException(status_code=400, detail="Escribe un mensaje o adjunta un documento.")

    nueva = {
        "id": uuid.uuid4().hex, "grupo_id": grupo_id, "autor_id": usuario["id"],
        "tipo": datos.tipo, "contenido": contenido,
        "archivo_nombre": archivo_nombre if archivo_ruta else "",
        "archivo_ruta": archivo_ruta, "fecha": ahora(),
    }
    with BLOQUEO_ARCHIVOS:
        publicaciones = leer_filas(ARCHIVO_PUBLICACIONES)
        publicaciones.append(nueva)
        guardar_filas(ARCHIVO_PUBLICACIONES, publicaciones)
    return {"mensaje": "Publicación compartida correctamente.", "publicacion_id": nueva["id"]}


@app.get("/api/grupos/{grupo_id}/publicaciones/{publicacion_id}/archivo")
def descargar_documento_grupo(grupo_id: str, publicacion_id: str, request: Request):
    usuario = exigir_usuario(request)
    grupos = leer_filas(ARCHIVO_GRUPOS)
    grupo = next((g for g in grupos if g["id"] == grupo_id and g.get("activo") == "1"), None)
    if grupo is None:
        raise HTTPException(status_code=404, detail="No se encontró el grupo.")
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    if not tiene_acceso_grupo(grupo, usuario["id"], solicitudes):
        raise HTTPException(status_code=403, detail="No tienes permiso para descargar este documento.")
    publicacion = next((p for p in leer_filas(ARCHIVO_PUBLICACIONES)
                        if p["id"] == publicacion_id and p["grupo_id"] == grupo_id), None)
    if publicacion is None or not publicacion.get("archivo_ruta"):
        raise HTTPException(status_code=404, detail="No se encontró el documento.")
    ruta = CARPETA_DOCUMENTOS / Path(publicacion["archivo_ruta"]).name
    if not ruta.is_file():
        raise HTTPException(status_code=404, detail="El archivo ya no está disponible.")
    tipo_archivo = mimetypes.guess_type(publicacion["archivo_nombre"])[0] or "application/octet-stream"
    return FileResponse(ruta, filename=publicacion["archivo_nombre"], media_type=tipo_archivo)

def grupos_visibles_para_chat(usuario=None):
    """Obtiene los grupos activos que el usuario puede consultar en la plataforma."""
    grupos_activos = [
        grupo for grupo in leer_filas(ARCHIVO_GRUPOS)
        if grupo.get("activo", "").strip() == "1"
    ]
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    visibles = []

    for grupo in grupos_activos:
        alcance = grupo.get("alcance", "abierto").strip().casefold()
        if alcance == "abierto":
            visibles.append(grupo)
            continue

        if usuario is None:
            continue
        if es_administrador(usuario):
            visibles.append(grupo)
            continue

        es_creador = grupo.get("creador_id") == usuario.get("id")
        misma_institucion = (
            alcance == "institucion"
            and usuario.get("institucion", "").strip().casefold()
            == grupo.get("institucion", "").strip().casefold()
        )
        es_integrante_aceptado = tiene_acceso_grupo(
            grupo, usuario.get("id", ""), solicitudes
        )

        if es_creador or misma_institucion or es_integrante_aceptado:
            visibles.append(grupo)

    return visibles, solicitudes


def vacantes_grupo_chat(grupo, solicitudes):
    """Calcula las vacantes de un grupo sin exponer datos de sus integrantes."""
    try:
        max_integrantes = int(grupo.get("max_integrantes", "0") or 0)
    except (TypeError, ValueError):
        max_integrantes = 0
    aceptadas = sum(
        1 for solicitud in solicitudes
        if solicitud.get("grupo_id") == grupo.get("id")
        and solicitud.get("estado") == "aceptada"
    )
    return max(0, max_integrantes - (1 + aceptadas))


def respuesta_datos_actuales(texto: str, usuario=None):
    """Responde consultas de grupos con datos actuales y respetando el acceso del usuario."""
    consulta = normalizar_texto(texto)
    tokens = re.findall(r"[a-z0-9]+", consulta)
    grupos, solicitudes = grupos_visibles_para_chat(usuario)

    palabras_vacias = {
        "a", "al", "algo", "algun", "alguna", "algunos", "algunas",
        "como", "con", "cual", "cuales", "cuan", "cuando", "cuanto",
        "cuantos", "cuanta", "cuantas", "de", "del", "dime", "donde",
        "el", "ella", "ellas", "ellos", "en", "es", "esta", "estan",
        "este", "estos", "hay", "la", "las", "lo", "los", "me", "mi",
        "mostrar", "muestra", "necesito", "numero", "para", "por", "puede",
        "puedes", "que", "quiero", "saber", "son", "tiene", "tienen",
        "un", "una", "unos", "unas", "ver", "grupo", "grupos", "curso",
        "cursos", "asignatura", "asignaturas", "materia", "materias",
        "publicado", "publicados", "publicada", "publicadas", "disponible",
        "disponibles", "vacante", "vacantes", "total", "cantidad", "actualmente",
        "plataforma", "studylink", "encontrar", "lista", "listar", "cuales",
        "horario", "modalidad", "objetivo", "institucion", "disponibilidad",
        "integrante", "integrantes", "miembro", "miembros", "participante", "participantes",
        "abierto", "abiertos", "hay", "registrado", "registrados"
    }
    terminos = [palabra for palabra in tokens if palabra not in palabras_vacias and len(palabra) > 1]

    pregunta_grupos = "grupo" in tokens or "grupos" in tokens
    pregunta_cantidad = any(
        palabra in tokens
        for palabra in ("cuanto", "cuantos", "cuanta", "cuantas", "cantidad", "total", "numero", "hay")
    )
    pregunta_disponibilidad = any(
        palabra in tokens for palabra in ("disponible", "disponibles", "vacante", "vacantes", "libre", "libres")
    )
    pregunta_por_curso = pregunta_grupos and "por" in tokens and "curso" in tokens

    def coincide(grupo, criterios):
        if not criterios:
            return True
        contenido = " ".join((
            grupo.get("nombre", ""),
            grupo.get("curso", ""),
            grupo.get("descripcion", ""),
            grupo.get("modalidad", ""),
            grupo.get("horario", ""),
        ))
        palabras = set(re.findall(r"[a-z0-9]+", normalizar_texto(contenido)))
        return all(criterio in palabras for criterio in criterios)

    def detalle(grupo):
        vacantes = vacantes_grupo_chat(grupo, solicitudes)
        nombre = grupo.get("nombre", "Grupo sin nombre").strip() or "Grupo sin nombre"
        curso = grupo.get("curso", "No especificado").strip() or "No especificado"
        modalidad = grupo.get("modalidad", "No especificada").strip() or "No especificada"
        horario = grupo.get("horario", "No especificado").strip() or "No especificado"
        objetivo = grupo.get("descripcion", "No especificado").strip() or "No especificado"
        return (
            f"* **Nombre:** {nombre}\n"
            f"* **Curso:** {curso}\n"
            f"* **Modalidad:** {modalidad}\n"
            f"* **Horario:** {horario}\n"
            f"* **Vacantes disponibles:** {vacantes}\n"
            f"* **Objetivo:** {objetivo}"
        )

    # Resumen por asignatura: considera todos los grupos visibles para esta cuenta.
    if pregunta_por_curso:
        if not grupos:
            return "Todavía no hay grupos publicados disponibles para tu cuenta."
        conteo = {}
        for grupo in grupos:
            curso = grupo.get("curso", "Sin curso").strip() or "Sin curso"
            conteo[curso] = conteo.get(curso, 0) + 1
        detalle_cursos = "; ".join(
            f"**{curso}:** {cantidad}"
            for curso, cantidad in sorted(conteo.items(), key=lambda fila: fila[0].casefold())
        )
        cantidad_texto = "grupo" if len(grupos) == 1 else "grupos"
        return f"Grupos publicados por curso: {detalle_cursos}. En total tienes acceso a **{len(grupos)} {cantidad_texto}**."

    coincidencias = [grupo for grupo in grupos if coincide(grupo, terminos)] if terminos else []

    # Si la consulta contiene un nombre de grupo o asignatura, el resultado se
    # obtiene de los registros reales y no de una estimación del modelo.
    if terminos and coincidencias:
        if pregunta_cantidad or pregunta_grupos:
            cantidad = len(coincidencias)
            nombre_consulta = " ".join(terminos)
            unidad = "grupo" if cantidad == 1 else "grupos"
            if pregunta_disponibilidad:
                coincidencias = [
                    grupo for grupo in coincidencias
                    if vacantes_grupo_chat(grupo, solicitudes) > 0
                ]
                cantidad = len(coincidencias)
                unidad = "grupo disponible" if cantidad == 1 else "grupos disponibles"
                if cantidad == 0:
                    return f"No hay grupos disponibles con vacantes relacionados con **{nombre_consulta}**."
                relacion = "relacionado" if cantidad == 1 else "relacionados"
                respuesta = f"Hay **{cantidad} {unidad}** {relacion} con **{nombre_consulta}** en StudyLink."
            else:
                relacion = "relacionado" if cantidad == 1 else "relacionados"
                respuesta = f"Hay **{cantidad} {unidad}** {relacion} con **{nombre_consulta}** en StudyLink."
            if cantidad == 1:
                respuesta += "\n\n" + detalle(coincidencias[0])
            elif cantidad > 1:
                respuesta += "\n\n" + "\n\n".join(detalle(grupo) for grupo in coincidencias)
            return respuesta

        if len(coincidencias) == 1:
            return "Encontré este grupo publicado:\n\n" + detalle(coincidencias[0])
        return f"Encontré **{len(coincidencias)} grupos** relacionados con tu búsqueda:\n\n" + "\n\n".join(
            detalle(grupo) for grupo in coincidencias
        )

    # Consultas de cantidad general. Los grupos institucionales solo se incluyen
    # cuando el usuario inició sesión y tiene acceso a ellos.
    if pregunta_grupos and pregunta_cantidad:
        considerados = grupos
        if pregunta_disponibilidad:
            considerados = [
                grupo for grupo in grupos
                if vacantes_grupo_chat(grupo, solicitudes) > 0
            ]
        cantidad = len(considerados)
        unidad = "grupo" if cantidad == 1 else "grupos"
        if pregunta_disponibilidad:
            if usuario is not None:
                return f"Actualmente hay **{cantidad} {unidad}** con vacantes disponibles para tu cuenta en StudyLink."
            return f"Actualmente hay **{cantidad} {unidad}** públicos con vacantes en StudyLink."
        if usuario is not None:
            adjetivo = "publicado" if cantidad == 1 else "publicados"
            referencia = "al que tienes acceso" if cantidad == 1 else "a los que tienes acceso"
            return f"Actualmente hay **{cantidad} {unidad} {adjetivo}** {referencia} en StudyLink."
        adjetivo = "público publicado" if cantidad == 1 else "públicos publicados"
        return f"Actualmente hay **{cantidad} {unidad} {adjetivo}** en StudyLink."

    # Listado general de grupos visibles o disponibles.
    if pregunta_grupos and any(
        palabra in tokens
        for palabra in ("ver", "lista", "listar", "mostrar", "muestra", "publicado", "publicados", "disponible", "disponibles", "vacante", "vacantes")
    ):
        considerados = grupos
        if pregunta_disponibilidad:
            considerados = [
                grupo for grupo in grupos
                if vacantes_grupo_chat(grupo, solicitudes) > 0
            ]
        if not considerados:
            return "Actualmente no hay grupos publicados disponibles para tu cuenta."
        unidad = "grupo" if len(considerados) == 1 else "grupos"
        adjetivo = "disponible" if len(considerados) == 1 else "disponibles"
        encabezado = f"Encontré **{len(considerados)} {unidad}** {adjetivo} para consultar:"
        lineas = []
        for grupo in considerados:
            lineas.append(
                f"* **{grupo.get('nombre', 'Grupo sin nombre')}** — "
                f"{grupo.get('curso', 'Sin curso')}; "
                f"{grupo.get('modalidad', 'No especificada')}; "
                f"{vacantes_grupo_chat(grupo, solicitudes)} vacantes"
            )
        return encabezado + "\n\n" + "\n".join(lineas)

    # Si se pregunta por un término que corresponde a una publicación activa,
    # pero no es visible para esta cuenta, no se filtran sus detalles.
    if terminos and (pregunta_grupos or len(tokens) <= 3):
        todos_activos = [
            grupo for grupo in leer_filas(ARCHIVO_GRUPOS)
            if grupo.get("activo", "").strip() == "1"
        ]
        hay_restringido = any(coincide(grupo, terminos) for grupo in todos_activos)
        if hay_restringido:
            return "Encontré una coincidencia que no está disponible para tu cuenta. Los grupos con alcance institucional solo se muestran a estudiantes autorizados."
        if pregunta_grupos:
            return f"No encontré grupos publicados que coincidan con **{' '.join(terminos)}** entre los disponibles para tu cuenta."

    return None

def respuesta_respaldo_web(texto: str) -> str:
    """Responde consultas frecuentes con herramientas de lectura si el modelo no conecta."""
    import unicodedata

    consulta = "".join(
        caracter for caracter in unicodedata.normalize("NFD", texto.casefold())
        if unicodedata.category(caracter) != "Mn"
    )
    resumen = consultar_resumen_plataforma()

    if "por curso" in consulta and "grupo" in consulta:
        datos = consultar_grupos_por_curso_plataforma()["resumen"]
        if not datos:
            return "Todavía no hay grupos publicados en la plataforma."
        detalle = "; ".join(f"{fila['curso']}: {fila['cantidad_grupos']}" for fila in datos)
        return "Grupos publicados por curso: " + detalle + "."

    if "curso" in consulta and any(palabra in consulta for palabra in ("cuales", "catalogo", "lista", "hay", "cuantos")):
        cursos = consultar_cursos_plataforma()["cursos"]
        nombres = ", ".join(fila["nombre"] for fila in cursos) or "ninguno registrado"
        return f"StudyLink tiene {len(cursos)} cursos en el catálogo: {nombres}."

    if "grupo" in consulta and any(palabra in consulta for palabra in ("disponible", "vacante", "publicado", "ver grupo", "que grupos", "cuales grupos")):
        grupos = consultar_grupos_publicados()["grupos"]
        if not grupos:
            return "Todavía no hay grupos publicados con vacantes disponibles."
        lineas = [f"{g['nombre']} — {g['curso']}, {g['modalidad']}, {g['vacantes']} vacantes" for g in grupos]
        return "Grupos disponibles: " + "; ".join(lineas) + "."

    if "estudiante" in consulta and any(palabra in consulta for palabra in ("cuantos", "cantidad", "total", "registrado")):
        return f"Hay {resumen['estudiantes_registrados']} estudiantes registrados en la plataforma web."
    if "participacion" in consulta:
        return f"La plataforma registra {resumen['participaciones']} participaciones confirmadas en grupos publicados."
    if "grupo" in consulta and any(palabra in consulta for palabra in ("cuantos", "cantidad", "total")):
        return f"Hay {resumen['grupos_publicados']} grupos publicados en la plataforma web."
    if "curso" in consulta and any(palabra in consulta for palabra in ("cuantos", "cantidad", "total")):
        return f"El catálogo y las publicaciones incluyen {resumen['cursos_conocidos']} cursos o asignaturas."

    return (
        "El modelo generativo no pudo conectarse en este momento. Puedo consultar los datos disponibles "
        "de forma directa: prueba con estudiantes registrados, grupos publicados, grupos por curso, "
        "cursos del catálogo o grupos disponibles."
    )


@app.post("/chat")
async def chat(pregunta: Pregunta, request: Request):
    texto = pregunta.texto.strip()
    if not texto:
        raise HTTPException(status_code=400, detail="Escribe una pregunta.")
    if consulta_restringida(texto):
        return {"respuesta": MENSAJE_PRIVACIDAD}
    usuario = usuario_actual(request)
    respuesta_actual = respuesta_datos_actuales(texto, usuario)
    if respuesta_actual is not None:
        return {"respuesta": respuesta_actual}
    try:
        ejecutor = InMemoryRunner(agent=web_agent)
        eventos = await ejecutor.run_debug(texto, quiet=True)
        respuesta = ""
        for evento in eventos:
            if evento.is_final_response():
                contenido = getattr(evento, "content", None)
                partes = getattr(contenido, "parts", []) if contenido else []
                textos = [parte.text for parte in partes if getattr(parte, "text", None)]
                respuesta = "\n".join(textos)
        if respuesta:
            return {"respuesta": respuesta}
        return {"respuesta": respuesta_respaldo_web(texto)}
    except Exception:
        logger.exception("Error al procesar una consulta de StudyLink AI en /chat")
        return {"respuesta": respuesta_respaldo_web(texto)}
