
# StudyLink
### Plataforma de apoyo académico colaborativo

**Trabajo académico – TB4 | UPC | Ciclo 2026-20**

StudyLink es una plataforma orientada al aprendizaje colaborativo que permite a los estudiantes encontrar compañeros, crear grupos de estudio, gestionar solicitudes de participación y compartir información académica.

El proyecto integra una aplicación de consola, una plataforma web y un asistente de inteligencia artificial para facilitar las consultas sobre la información disponible.

## Acceso a la plataforma

**Demo web:** https://studylink-1fxk.onrender.com/

La versión web está publicada para demostración y validación de las funcionalidades del proyecto.

## Estructura del repositorio

El repositorio contiene dos componentes principales:

### 1. codigo_consola

Contiene la aplicación desarrollada en Python y su integración con la plataforma web.

Incluye:

- Aplicación de consola con sus funcionalidades.
- Modelos y repositorios para la gestión de información.
- Servicios de la aplicación.
- Servidor web desarrollado con FastAPI.
- Interfaz web en HTML, CSS y JavaScript.
- Asistente StudyLink AI integrado con Gemini.
- Herramientas de consulta de información mediante Tool Calling.
- Gestión de usuarios, grupos y solicitudes.
- Espacio de grupo con publicaciones y documentos.
- Pruebas automatizadas.

### 2. codigo_analisis

Contiene el trabajo correspondiente al análisis de datos desarrollado en TB3.

Incluye:

- Notebook `StudyLink_analisis_TB3.ipynb`.
- Dataset utilizado para el análisis.
- Resultados y evidencias gráficas.
- Métricas descriptivas y visualizaciones.

Este componente se mantiene separado de la aplicación web y no es necesario para ejecutar el servidor de Render.

## Funcionalidades principales

- Registro e ingreso de estudiantes.
- Publicación y exploración de grupos de estudio.
- Búsqueda por asignatura, institución y modalidad.
- Envío y gestión de solicitudes para unirse a grupos.
- Administración de grupos publicados.
- Espacio colaborativo para los integrantes.
- Publicación de mensajes, preguntas y opiniones.
- Compartir documentos dentro de los grupos.
- Consultas académicas mediante StudyLink AI.
- Consulta de información de la plataforma mediante herramientas integradas.

## Integración de inteligencia artificial – TB4

Se incorporó un asistente de inteligencia artificial generativa mediante Gemini.

El agente utiliza herramientas para consultar información de la plataforma y elaborar respuestas basadas en los datos disponibles.

La integración contempla:

- Configuración del proveedor de IA.
- Conexión mediante API Key.
- Definición y utilización de herramientas.
- Consultas sobre estudiantes, grupos y cursos.
- Respuestas a preguntas de los usuarios.

## Tecnologías utilizadas

| Componente | Tecnologías |
|---|---|
| Lenguaje principal | Python |
| Servidor web | FastAPI |
| Interfaz | HTML, CSS y JavaScript |
| Persistencia | Archivos CSV |
| Inteligencia artificial | Google Gemini |
| Análisis de datos | Pandas y Matplotlib |
| Despliegue web | Render |
| Control de versiones | Git y GitHub |

## Ejecución local

Para ejecutar el proyecto en Windows:

**1. Ingresar a la carpeta de la aplicación:**

```bash
cd codigo_consola
```

**2. Crear el entorno virtual:**

```bash
py -m venv .venv
```

**3. Activar el entorno virtual:**

```bash
.venv\Scripts\activate
```

**4. Instalar las dependencias:**

```bash
pip install -r requirements.txt
```

**5. Configurar las variables de entorno:**

Copiar `.env.example` como `.env` y configurar las credenciales necesarias, incluyendo una API Key válida de Gemini y una clave secreta propia para la aplicación.

No publicar el archivo `.env` ni compartir credenciales privadas.

**6. Ejecutar la aplicación de consola:**

```bash
python main.py
```

**7. Ejecutar el servidor web:**

En otra terminal, dentro de `codigo_consola`:

```bash
python -m uvicorn servidor:app --reload --host 127.0.0.1 --port 8001
```

**8. Abrir la plataforma:**

http://127.0.0.1:8001

## Pruebas y validación técnica

Durante la revisión técnica de la versión final se reportaron las siguientes comprobaciones:

- Compilación de los principales archivos Python.
- Validación sintáctica del JavaScript de la interfaz.
- 28 pruebas automatizadas aprobadas.
- Pruebas del menú de consola.
- Pruebas de herramientas del agente.
- Pruebas de privacidad y seguridad.
- Pruebas de endpoints y operaciones de la plataforma.

La validación automatizada del agente utiliza una simulación para las pruebas correspondientes; la conexión real con el proveedor requiere credenciales válidas.

## Consideraciones técnicas

- Las credenciales se configuran mediante variables de entorno.
- La aplicación utiliza archivos CSV para la persistencia de información, dentro del alcance de un MVP académico.
- El análisis de datos de TB3 se mantiene independiente de la ejecución web.
- El despliegue público requiere configurar correctamente las claves de seguridad y HTTPS.
- La compatibilidad debe verificarse en los dispositivos y navegadores que se utilicen para la demostración.

---

**StudyLink – Plataforma de apoyo académico colaborativo**

**UPC | Ciclo académico 2026-20**
