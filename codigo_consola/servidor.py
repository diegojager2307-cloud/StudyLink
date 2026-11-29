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
