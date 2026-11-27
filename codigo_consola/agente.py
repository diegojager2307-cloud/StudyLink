resumen.sort(key=lambda fila: fila["cantidad_grupos"], reverse=True)
    return {"resumen": resumen}


def consultar_grupos() -> dict:
    """Lista información general de los grupos, sin revelar identidades de integrantes."""
    grupos = grupo_service.ordenar_por_nombre()
    cursos = curso_service.listar()
    nombres_cursos = {curso.codigo.lower(): curso.nombre for curso in cursos}

    lista = []
    for grupo in grupos:
        lista.append({
            "codigo": grupo.codigo,
            "nombre": grupo.nombre,
            "curso": nombres_cursos.get(grupo.codigo_curso.lower(), grupo.codigo_curso),
            "objetivo": grupo.objetivo,
            "cantidad_integrantes": len(grupo.integrantes),
        })

    return {"cantidad": len(lista), "grupos": lista}


def consultar_detalle_grupo(codigo_grupo: str) -> dict:
    """Consulta el objetivo y la cantidad de integrantes de un grupo por su código."""
    grupos = grupo_service.listar()
    grupo_encontrado = None

    for grupo in grupos:
        if grupo.codigo.lower() == codigo_grupo.strip().lower():
            grupo_encontrado = grupo
            break

    if grupo_encontrado is None:
        return {"error": "No se encontró un grupo con ese código."}

    curso = curso_service.buscar(grupo_encontrado.codigo_curso)
    nombre_curso = curso.nombre if curso is not None else grupo_encontrado.codigo_curso

    return {
        "codigo": grupo_encontrado.codigo,
        "nombre": grupo_encontrado.nombre,
        "curso": nombre_curso,
        "objetivo": grupo_encontrado.objetivo,
        "cantidad_integrantes": len(grupo_encontrado.integrantes),
    }


def leer_datos_web(nombre_archivo):
    """Lee los registros públicos necesarios para las consultas del asistente web."""
    ruta = Path(__file__).resolve().parent / "data" / "web" / nombre_archivo
    if not ruta.exists():
        return []
    with ruta.open("r", newline="", encoding="utf-8") as archivo:
        return list(csv.DictReader(archivo))


def consultar_cursos_plataforma() -> dict:
    """Lista el catálogo de referencia y las asignaturas usadas en grupos web."""
    cursos = {}
    for curso in curso_service.listar():
        cursos[curso.nombre.casefold()] = {"codigo": curso.codigo, "nombre": curso.nombre}

    grupos = leer_datos_web("grupos_publicos.csv")
    for grupo in grupos:
        if grupo.get("activo") == "1":
            nombre = grupo.get("curso", "").strip()
            if nombre and nombre.casefold() not in cursos:
                cursos[nombre.casefold()] = {"codigo": "", "nombre": nombre}

    lista = sorted(cursos.values(), key=lambda fila: fila["nombre"].casefold())
    return {"cantidad": len(lista), "cursos": lista}


def consultar_resumen_plataforma() -> dict:
    """Devuelve cantidades agregadas de cuentas y grupos publicados en la web."""
    usuarios = leer_datos_web("usuarios.csv")
    grupos = [g for g in leer_datos_web("grupos_publicos.csv") if g.get("activo") == "1"]
    solicitudes = leer_datos_web("solicitudes.csv")
    participaciones = 0

    for grupo in grupos:
        aceptadas = sum(
            1 for solicitud in solicitudes
            if solicitud["grupo_id"] == grupo["id"] and solicitud["estado"] == "aceptada"
        )
        participaciones += 1 + aceptadas

    cursos = {g.get("curso", "").strip().casefold() for g in grupos if g.get("curso", "").strip()}
    cursos_base = {c.nombre.casefold() for c in curso_service.listar()}

    return {
        "estudiantes_registrados": len(usuarios),
        "grupos_publicados": len(grupos),
        "participaciones": participaciones,
        "cursos_conocidos": len(cursos_base | cursos),
    }


def consultar_grupos_por_curso_plataforma() -> dict:
    """Cuenta los grupos públicos activos por asignatura, sin datos personales."""
    grupos = [g for g in leer_datos_web("grupos_publicos.csv") if g.get("activo") == "1"]
    cantidades = {}
    for grupo in grupos:
        curso = grupo.get("curso", "Sin curso").strip() or "Sin curso"
        cantidades[curso] = cantidades.get(curso, 0) + 1

    resumen = [
        {"curso": curso, "cantidad_grupos": cantidad}
        for curso, cantidad in sorted(cantidades.items(), key=lambda fila: fila[0].casefold())
    ]
    return {"cantidad": len(grupos), "resumen": resumen}



def normalizar_busqueda(texto: str) -> str:
    texto = str(texto or "").strip().casefold()
    return "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto)
        if unicodedata.category(caracter) != "Mn"
    )


def consultar_grupos_publicados(curso: str = "") -> dict:
    """Lista grupos activos con vacantes y permite buscar por curso o nombre del grupo."""
    grupos = [
        g for g in leer_datos_web("grupos_publicos.csv")
        if g.get("activo") == "1"
    ]

    solicitudes = leer_datos_web("solicitudes.csv")
    criterio = normalizar_busqueda(curso)
    resultado = []

    for grupo in grupos:
        nombre_curso = grupo.get("curso", "")
        nombre_grupo = grupo.get("nombre", "")
        descripcion = grupo.get("descripcion", "")

        texto_busqueda = normalizar_busqueda(
            f"{nombre_curso} {nombre_grupo} {descripcion}"
        )

        if criterio and criterio not in texto_busqueda:
            continue

        aceptadas = sum(
            1 for solicitud in solicitudes
            if solicitud["grupo_id"] == grupo["id"]
            and solicitud["estado"] == "aceptada"
        )

        max_integrantes = int(grupo.get("max_integrantes", "0"))
        actuales = 1 + aceptadas
        vacantes = max(0, max_integrantes - actuales)

        if vacantes <= 0:
            continue
