# Auditoría funcional — StudyLink Web 2.1

## Alcance

Se integró el panel académico con las funciones de la plataforma web, conservando la estructura original del proyecto y los componentes de consola. La página utiliza HTML, CSS y JavaScript; el servidor usa FastAPI y los servicios existentes de StudyLink.

## Funcionalidades

1. Panel con estadísticas reales de las cuentas y grupos de la plataforma web.
2. Catálogo con los cursos de referencia y asignaturas utilizadas en grupos publicados.
3. Registro e inicio de sesión de estudiantes de universidades, institutos y colegios.
4. Contraseñas protegidas con PBKDF2-HMAC-SHA256 y salt individual.
5. Publicación de grupos por cualquier estudiante registrado.
6. Grupos dirigidos a la institución del creador o abiertos a cualquier institución.
7. Búsqueda y filtros por curso, institución y modalidad.
8. Solicitudes para unirse a grupos y aceptación/rechazo por parte del creador.
9. Espacio personal con grupos publicados y solicitudes enviadas/recibidas.
10. StudyLink AI web con herramientas de consulta de solo lectura sobre los datos públicos de la plataforma.
11. Actualización automática del panel y de la lista de grupos cada 15 segundos.
12. Diseño responsive para escritorio, tabletas y celulares.

## Separación de datos

- Los CSV originales de `data/` continúan siendo el conjunto académico de referencia de la aplicación de consola.
- Los CSV de `data/web/` almacenan cuentas, grupos públicos y solicitudes.
- La página comienza con cero cuentas, grupos y participaciones públicas. Los cursos de referencia siguen disponibles y las asignaturas nuevas aparecen al publicarse grupos.
- `root_agent` conserva las cinco herramientas originales de consola. `web_agent` es el asistente de la página y consulta los datos públicos de la plataforma.

## Pruebas ejecutadas

- `python -m py_compile servidor.py agente.py`: correcto.
- `node --check` sobre el JavaScript de `static/index.html`: correcto.
- `python -m unittest discover -s tests -v`: 28 pruebas aprobadas.
- Pruebas de flujo web: dashboard vacío, registro, publicación, segunda cuenta, solicitud de unión, aceptación y actualización de estadísticas.

## Límites conocidos

- La persistencia usa CSV y es apropiada para el MVP académico, no para alta concurrencia.
- No incluye verificación de correo, recuperación de contraseña ni panel central de moderación.
- Antes de desplegar, configurar una clave de sesión aleatoria, HTTPS y revisar las obligaciones de privacidad si se registrarán menores de edad.
- La compatibilidad móvil se debe validar en dispositivos y navegadores reales después de desplegar.
