import re
import unicodedata


MENSAJE_PRIVACIDAD = (
    "Por privacidad, no puedo proporcionar nombres o códigos de estudiantes, credenciales, "
    "disponibilidades ni información individual de estudiantes o integrantes. "
    "Puedo ayudarte con estadísticas generales y consultas académicas autorizadas de StudyLink."
)


def normalizar_texto(texto):
    texto = str(texto or "").lower().strip()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(caracter for caracter in texto if unicodedata.category(caracter) != "Mn")


def consulta_restringida(pregunta):
    """Detecta solicitudes directas de información personal o confidencial."""
    texto = normalizar_texto(pregunta)

    patrones_sensibles = [
        r"\b(credenciales?|contrasenas?|passwords?|tokens?|dni|documento de identidad|correos?|emails?|telefonos?|direcciones?|domicilios?)\b",
        r"\b(api\s*keys?|claves? de acceso|claves? privadas?)\b",
        r"\b(lista|listado|nombres?|apellidos?)\b.{0,55}\b(estudiantes?|alumnos?|personas?)\b",
        r"\b(muestra|muestrame|mostrar|dame|dime)\b.{0,35}\b(todos?|todas?)\b.{0,25}\b(estudiantes?|alumnos?)\b",
        r"\b(estudiantes?|alumnos?)\b.{0,55}\b(nombres?|apellidos?|codigos?|ids?|disponibilidades?|horarios?|contactos?)\b",
        r"\b(busca|buscar|identifica|dime|dame|muestra|mostrar|revela|consulta)\b.{0,45}\b(estudiante|alumno)\b",
        r"\b(estudiante|alumno)\s+[a-z]?\d{2,}\b",
        r"\b(e\d{2,})\b",
        r"\b(csv|filas de estudiantes|registros individuales|base completa|base de datos|datos completos)\b",
        r"\b(quien|quienes)\b.{0,45}\b(pertenece|pertenecen|integra|integran|esta en|estan en)\b",
    ]

    for patron in patrones_sensibles:
        if re.search(patron, texto):
            return True

    # Preguntar qué personas son estudiantes solicita una identidad, no una estadística.
    if re.search(r"\b(quien|quienes|que|cual)\b.{0,40}\b(estudiantes?|alumnos?)\b", texto):
        if not re.search(r"\b(cuantos?|cantidad|numero|total)\b", texto):
            return True

    # Se permiten preguntas sobre la cantidad de integrantes, pero no su identidad.
    if re.search(r"\b(integrantes?|miembros?)\b", texto):
        if not re.search(r"\b(cuantos?|cantidad|numero|total)\b", texto):
            return True

    # No se consulta disponibilidad u horarios individuales, ni siquiera por código.
    if re.search(r"\b(disponibilidad|disponibles?|horario|horarios)\b", texto) and re.search(r"\b(estudiantes?|alumnos?|e\d+)\b", texto):
        return True

    # No se identifica a personas asociadas a un grupo; solo se permiten cantidades.
    if re.search(r"\b(estudiantes?|alumnos?|personas?)\b", texto) and re.search(r"\b(grupo|g\d+)\b", texto):
        if not re.search(r"\b(cuantos?|cantidad|numero|total)\b", texto):
            return True

    return False
