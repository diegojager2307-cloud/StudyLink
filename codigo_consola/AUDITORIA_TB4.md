# Auditoría técnica inicial — StudyLink TB4, Grupo 7

## Fuente utilizada

Se utilizó como base `StudyLink_TB4_inicio.zip`, trabajando únicamente sobre su carpeta `TB4_work`. La carpeta `TB3_original` no se incorporó al ZIP final ni se modificó.

## Integridad de TB3 y datos originales

- Cursos: 4 registros.
- Estudiantes: 45 registros sintéticos.
- Grupos: 20 registros.
- Participaciones de estudiantes en grupos: 73.
- Los tres CSV de `codigo_consola/data` coinciden byte a byte con los tres CSV de `codigo_analisis/dataset`.
- Los modelos, servicios, repositorios, utilidades y CSV originales de la consola se conservaron sin cambios.
- El notebook y los resultados de análisis de TB3 se conservaron; solo se excluyó el archivo de metadatos `.DS_Store`.

## Integración de TB4

- Se definió un único `root_agent` en `agente.py`.
- La consola y la web importan ese mismo `root_agent`.
- Se conservan las 15 opciones numeradas originales y la opción 0 para salir.
- El asistente se abre escribiendo `IA` en el mismo campo de selección; no existe una opción 16.
- El chat de consola permite volver al menú escribiendo `VOLVER`.
- El servidor web está en `servidor.py`, separado del `main.py` original de consola.
- La interfaz web usa HTML, CSS y JavaScript puro, con reconocimiento de voz del navegador y respuestas únicamente en texto.

## Herramientas disponibles para el agente

1. `consultar_resumen_general`
2. `consultar_cursos`
3. `consultar_grupos_por_curso`
4. `consultar_grupos`
5. `consultar_detalle_grupo`

Las cinco herramientas consultan los servicios originales y devuelven datos generales o agregados. Ninguna registra, modifica o elimina información. Ninguna devuelve nombres, códigos, disponibilidad u horarios individuales de estudiantes ni listas de integrantes.

## Pruebas ejecutadas

- Compilación sintáctica de los archivos Python: correcta.
- Pruebas automatizadas: 25 aprobadas.
- Pruebas de herramientas con los CSV originales: correctas.
- Pruebas de privacidad: bloquean consultas de credenciales, códigos individuales, nombres de estudiantes, horarios y listas de integrantes; permiten preguntas agregadas.
- Pruebas HTTP de la página y del endpoint `/chat`: correctas usando un Runner simulado.
- Prueba del menú: conserva las opciones 1–15 y 0; no muestra opción 16.
- Prueba de las ramas originales 1–15 en una copia temporal: correcta. Los cambios de prueba no afectaron los CSV del proyecto.
- Sintaxis JavaScript del frontend: correcta.

## Límites de esta auditoría

El entorno de construcción no tiene instalado Google ADK y no se proporcionó una clave de Gemini para realizar una llamada real. Por ello, las pruebas del Runner y del servidor utilizaron un sustituto controlado; no se afirma que la conexión real a Gemini ya haya sido verificada.

Para completar la prueba real, instala `requirements.txt`, copia `.env.example` a `.env`, coloca tu clave de Gemini localmente en `GEMINI_API_KEY` y ejecuta las pruebas desde tu computador. No compartas la clave en el chat ni la subas a GitHub.

La aplicación tampoco está publicada todavía en Render. El proyecto queda preparado para esa etapa, pero no se afirma que exista una URL pública.
