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
