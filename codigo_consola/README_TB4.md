# StudyLink TB4 — Grupo 7

## Descripción
StudyLink es una aplicación académica para gestionar cursos, estudiantes y grupos de estudio mediante una aplicación de consola. En TB4 se incorpora StudyLink AI, un agente de IA generativa que responde consultas en lenguaje natural usando herramientas Python conectadas a los servicios originales.

## Funcionalidades de la consola
Se conservan las 15 funcionalidades originales del menú. La opción 15 contiene las cuatro operaciones de cursos. El asistente se abre escribiendo `IA` en el mismo campo de selección; no se agrega una opción numerada ni una opción 16. Dentro del chat se escribe `VOLVER` para regresar al menú.

## Componentes del agente
- **Modelo:** Gemini `gemini-flash-lite-latest` por defecto.
- **Instrucciones:** manual `INSTRUCCION` en `agente.py`.
- **Herramientas:** funciones Python de consulta general sobre cursos y grupos.
- **Runner:** `InMemoryRunner` y `run_debug`, siguiendo el laboratorio de HAMP Code.
- **Interfaz:** la consola utiliza `root_agent` con las cinco herramientas originales; la página web utiliza `web_agent`, con consultas de solo lectura sobre los registros públicos de la plataforma.

## Privacidad
El agente no tiene herramientas para registrar, modificar ni eliminar datos. Tampoco dispone de herramientas para consultar nombres o códigos de estudiantes, disponibilidad, horarios ni listas individuales de integrantes. Sus herramientas solo devuelven estadísticas agregadas e información académica general de cursos y grupos. Además, la consola y el servidor web validan solicitudes sensibles antes de enviarlas al modelo.

La aplicación de consola mantiene sus funcionalidades originales de administración. La restricción descrita se aplica al agente de IA.

## Estructura
- `main.py`: aplicación original de consola, con acceso al asistente mediante `IA`.
- `agente.py`: modelo, servicios, herramientas e instrucciones de `root_agent` (consola) y `web_agent` (página web).
- `seguridad.py`: filtro de consultas sensibles.
- `servidor.py`: servidor FastAPI para la página web.
- `static/index.html`: interfaz web en HTML, CSS y JavaScript puro.
- `modelo/`, `service/`, `repository/`, `utils/`, `data/`: estructura original de StudyLink.
- `../codigo_analisis/`: análisis y dashboard de TB3, conservados.

## Instalación en Windows
Abre una terminal dentro de `codigo_consola` y ejecuta:

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Copia `.env.example` como `.env` y coloca tu clave de Gemini en `GEMINI_API_KEY`. No compartas ni subas el archivo `.env`.

## Ejecutar la aplicación de consola

```powershell
python main.py
```

Para abrir el agente, escribe `IA` en el campo de selección. Para regresar al menú escribe `VOLVER`.

## Ejecutar la página web
En otra terminal, activa el mismo entorno virtual y ejecuta:

```powershell
python -m uvicorn servidor:app --reload
```

Abre `http://127.0.0.1:8000` en Edge o Chrome. El micrófono utiliza el reconocimiento de voz del navegador y convierte la pregunta a texto. El agente responde en texto.

También puedes probar el endpoint en `http://127.0.0.1:8000/docs`.

## Pruebas de privacidad
Desde `codigo_consola` ejecuta:

```powershell
python -m unittest discover -s tests -v
```

Las pruebas comprueban que se bloqueen solicitudes de credenciales, códigos y datos individuales, y que se permitan consultas agregadas.

## Los tres productos digitales de StudyLink

1. **Aplicación de consola:** permite administrar cursos, estudiantes y grupos mediante las 15 funcionalidades originales.
2. **Dashboard de análisis:** presenta indicadores y visualizaciones construidos con los datos de TB3 para comprender la distribución de cursos, grupos y participaciones.
3. **StudyLink AI:** permite consultar en lenguaje natural la información académica general mediante un agente con tool calling.

Los tres productos se complementan: la consola organiza la información, el dashboard ayuda a interpretarla y el agente facilita encontrar respuestas sin recorrer manualmente los registros.

## Negocio, importancia y código

### Negocio
StudyLink puede plantearse como una solución digital para tres segmentos: estudiantes que organizan sus actividades académicas, líderes que coordinan grupos de estudio e instituciones educativas que requieren una visión general de su organización académica. Una posibilidad comercial es ofrecer una versión básica para grupos pequeños y una licencia institucional con administración centralizada. Es una hipótesis de negocio que requiere entrevistas y validación con usuarios; no se presentan ventas ni ingresos no comprobados.

### Importancia
El proyecto busca reducir el tiempo que los usuarios dedican a localizar información de cursos y grupos, facilitar consultas en lenguaje natural y ofrecer una visión general de la organización académica. La privacidad se considera desde el diseño: el agente solo recibe información agregada y datos académicos generales.

### Código
La solución reutiliza Python y la programación orientada a objetos de la aplicación original, con modelos, servicios y repositorios que trabajan sobre CSV. Google ADK incorpora el agente y el tool calling. FastAPI conecta la página con el agente, mientras que HTML, CSS y JavaScript implementan la interfaz y el reconocimiento de voz.

## Publicación
El servidor queda preparado para Render con el comando:

```bash
uvicorn servidor:app --host 0.0.0.0 --port $PORT
```

Configura `GEMINI_API_KEY` y `PROVEEDOR` como variables de entorno en el servicio. No publiques `.env` ni claves en GitHub. La publicación no se considera realizada hasta comprobar una URL real.

## Plataforma web StudyLink (primera versión funcional)

La página web incorpora una experiencia de plataforma para estudiantes, además del asistente académico que ya existía:

- Inicio público y diseño adaptable a computadoras, tabletas y celulares.
- Registro e inicio de sesión con correo y contraseña. La contraseña no se guarda en texto plano: se almacena un hash PBKDF2.
- Exploración de grupos por asignatura, institución y modalidad.
- Publicación de grupos con horario, modalidad, alcance y número máximo de integrantes.
- Solicitudes para unirse y revisión de solicitudes por parte del creador del grupo.
- Espacio personal para consultar grupos publicados y solicitudes.
- StudyLink AI continúa disponible en la misma página y conserva sus herramientas de consulta.

### Datos y compatibilidad con el proyecto anterior

La plataforma web utiliza archivos CSV separados en `data/web/` (`usuarios.csv`, `grupos_publicos.csv` y `solicitudes.csv`). No modifica los CSV originales de cursos, estudiantes y grupos, ni cambia la aplicación de consola o el notebook de TB3.

La página comienza sin cuentas, grupos ni participaciones públicas. El catálogo muestra los cuatro cursos de referencia del proyecto; cuando un estudiante publica un grupo de una asignatura nueva, esa asignatura también aparece en el catálogo y en las estadísticas. Los grupos antiguos de la consola no se publican automáticamente porque no contienen vacantes, horarios ni reglas de acceso.

El público objetivo incluye universidades, institutos y colegios. Cualquier estudiante registrado puede publicar un grupo y decidir si lo abre a estudiantes de cualquier institución o solo a su institución. Otros estudiantes pueden solicitar unirse; el creador acepta o rechaza las solicitudes desde “Mi espacio”.

El panel muestra cantidades reales de la plataforma web: cuentas registradas, grupos publicados y participaciones confirmadas. La página consulta los datos al abrirse, al pulsar “Actualizar información” y automáticamente cada 15 segundos. No se usan cifras de ejemplo para las cuentas o grupos públicos.

### Ejecutar localmente

Desde `codigo_consola`, activa el entorno virtual, instala `requirements.txt`, configura `.env` y ejecuta:

```powershell
python -m uvicorn servidor:app --reload
```

Abre `http://127.0.0.1:8000`. Registra una cuenta, publica un grupo y prueba la solicitud de unión con otra cuenta. Los datos se guardan en `data/web/`.

Para comprobar el proyecto y sus operaciones web, ejecuta:

```powershell
python -m unittest discover -s tests -v
```

### Preparación para publicación

Antes de desplegar en un dominio público, configura en el proveedor de hosting las variables `GEMINI_API_KEY`, `STUDYLINK_SECRET_KEY` y `STUDYLINK_HTTPS=true`. Genera una clave de sesión aleatoria larga con:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

No reutilices la clave de ejemplo ni subas `.env` a GitHub. Usa HTTPS.

**Alcance de esta versión:** es un MVP académico con persistencia CSV, registro, inicio de sesión, publicación de grupos y solicitudes. Todavía no incluye verificación de correo, recuperación de contraseña ni un panel central de moderación. Antes de usarlo con muchos usuarios, migra los registros a una base de datos y añade controles adicionales de seguridad. Si se permite el registro de menores de edad, revisa los requisitos de privacidad y autorización aplicables antes de publicarlo. Los CSV son adecuados para la demostración y pruebas del curso, no para concurrencia alta ni operación comercial a escala.
