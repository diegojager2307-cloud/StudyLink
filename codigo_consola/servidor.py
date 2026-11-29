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
