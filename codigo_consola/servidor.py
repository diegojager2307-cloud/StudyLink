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
from datetime import datetime, timezone, timedelta

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from google.adk.runners import InMemoryRunner

from agente import web_agent
from seguridad import consulta_restringida, MENSAJE_PRIVACIDAD


logger = logging.getLogger("studylink")

app = FastAPI(title="StudyLink", version="2.1.0")
CARPETA = Path(__file__).resolve().parent
PAGINA = CARPETA / "static" / "index.html"
DATOS_WEB = CARPETA / "data" / "web"
ARCHIVO_USUARIOS = DATOS_WEB / "usuarios.csv"
ARCHIVO_GRUPOS = DATOS_WEB / "grupos_publicos.csv"
ARCHIVO_SOLICITUDES = DATOS_WEB / "solicitudes.csv"
ARCHIVO_CURSOS = CARPETA / "data" / "cursos.csv"
NOMBRE_COOKIE = "studylink_session"
DURACION_SESION = 60 * 60 * 24 * 7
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
}


def asegurar_archivos():
    DATOS_WEB.mkdir(parents=True, exist_ok=True)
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
    return correo.strip().lower()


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
    return {
        "id": usuario["id"],
        "nombre": usuario["nombre"],
        "correo": usuario["correo"],
        "institucion": usuario["institucion"],
        "tipo_institucion": usuario["tipo_institucion"],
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


@app.on_event("startup")
def iniciar_datos_web():
    asegurar_archivos()


@app.get("/")
def mostrar_pagina():
    return FileResponse(PAGINA, headers={"Cache-Control": "no-store"})


@app.get("/api/cursos")
def listar_cursos():
    return obtener_cursos_plataforma()


@app.get("/api/dashboard")
def consultar_dashboard():
    return obtener_dashboard()


@app.get("/api/grupos")
def listar_grupos(curso: str = "", institucion: str = "", modalidad: str = ""):
    grupos = leer_filas(ARCHIVO_GRUPOS)
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    resultado = []
    for grupo in grupos:
        if grupo["activo"] != "1":
            continue
        dato = grupo_publico(grupo, solicitudes)
        if dato["vacantes"] <= 0:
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
    grupos = leer_filas(ARCHIVO_GRUPOS)
    grupo = next((g for g in grupos if g["id"] == grupo_id and g["activo"] == "1"), None)
    if grupo is None:
        raise HTTPException(status_code=404, detail="El grupo ya no está disponible.")
    if grupo["creador_id"] == usuario["id"]:
        raise HTTPException(status_code=400, detail="No puedes solicitar unirte a tu propio grupo.")
    if grupo["alcance"] == "institucion" and grupo["institucion"].lower() != usuario["institucion"].lower():
        raise HTTPException(status_code=403, detail="Este grupo está dirigido a estudiantes de su institución.")
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    if any(s["grupo_id"] == grupo_id and s["estudiante_id"] == usuario["id"] and s["estado"] in ["pendiente", "aceptada"] for s in solicitudes):
        raise HTTPException(status_code=409, detail="Ya tienes una solicitud pendiente o aceptada para este grupo.")
    dato = grupo_publico(grupo, solicitudes)
    if dato["vacantes"] <= 0:
        raise HTTPException(status_code=409, detail="El grupo ya completó sus vacantes.")
    nueva = {"id": uuid.uuid4().hex, "grupo_id": grupo_id, "estudiante_id": usuario["id"], "mensaje": datos.mensaje.strip(), "estado": "pendiente", "fecha": ahora()}
    solicitudes.append(nueva)
    guardar_filas(ARCHIVO_SOLICITUDES, solicitudes)
    return {"mensaje": "Solicitud enviada. El creador del grupo podrá revisarla."}


@app.get("/api/mi-espacio")
def mi_espacio(request: Request):
    usuario = exigir_usuario(request)
    grupos = leer_filas(ARCHIVO_GRUPOS)
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    mis_grupos = [
        grupo_publico(g, solicitudes)
        for g in grupos
        if g["creador_id"] == usuario["id"] and g.get("activo") == "1"
    ]
    solicitudes_enviadas = []
    solicitudes_recibidas = []
    for solicitud in solicitudes:
        grupo = next((g for g in grupos if g["id"] == solicitud["grupo_id"]), None)
        if grupo is None or grupo.get("activo") != "1":
            continue
        if solicitud["estudiante_id"] == usuario["id"]:
            solicitudes_enviadas.append({"id": solicitud["id"], "grupo": grupo["nombre"], "curso": grupo["curso"], "estado": solicitud["estado"], "fecha": solicitud["fecha"]})
        if grupo["creador_id"] == usuario["id"]:
            solicitante = next((u for u in leer_filas(ARCHIVO_USUARIOS) if u["id"] == solicitud["estudiante_id"]), None)
            solicitudes_recibidas.append({"id": solicitud["id"], "grupo": grupo["nombre"], "nombre": solicitante["nombre"] if solicitante else "Estudiante", "institucion": solicitante["institucion"] if solicitante else "", "mensaje": solicitud["mensaje"], "estado": solicitud["estado"]})
    return {"grupos": mis_grupos, "solicitudes_enviadas": solicitudes_enviadas, "solicitudes_recibidas": solicitudes_recibidas}


@app.post("/api/solicitudes/{solicitud_id}/decision")
def decidir_solicitud(solicitud_id: str, datos: DecisionSolicitud, request: Request):
    usuario = exigir_usuario(request)
    solicitudes = leer_filas(ARCHIVO_SOLICITUDES)
    grupos = leer_filas(ARCHIVO_GRUPOS)
    solicitud = next((s for s in solicitudes if s["id"] == solicitud_id), None)
    if solicitud is None:
        raise HTTPException(status_code=404, detail="No se encontró la solicitud.")
    grupo = next((g for g in grupos if g["id"] == solicitud["grupo_id"]), None)
    if grupo is None or grupo["creador_id"] != usuario["id"]:
        raise HTTPException(status_code=403, detail="No tienes permiso para gestionar esta solicitud.")
    if solicitud["estado"] != "pendiente":
        raise HTTPException(status_code=409, detail="Esta solicitud ya fue atendida.")
    if datos.decision == "aceptada":
        dato = grupo_publico(grupo, solicitudes)
        if dato["vacantes"] <= 0:
            raise HTTPException(status_code=409, detail="El grupo ya no tiene vacantes.")
    solicitud["estado"] = datos.decision
    guardar_filas(ARCHIVO_SOLICITUDES, solicitudes)
    return {"mensaje": "Solicitud " + datos.decision + "."}


@app.post("/chat")
async def chat(pregunta: Pregunta):
    texto = pregunta.texto.strip()
    if not texto:
        raise HTTPException(status_code=400, detail="Escribe una pregunta.")
    if consulta_restringida(texto):
        return {"respuesta": MENSAJE_PRIVACIDAD}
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
        return {"respuesta": respuesta or "No se recibió una respuesta del asistente."}
    except Exception:
        logger.exception("Error al procesar una consulta de StudyLink AI en /chat")
        return {"respuesta": "No pude procesar tu consulta. Revisa la terminal del servidor para identificar el error de configuración o conexión de IA."}
