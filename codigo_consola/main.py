import asyncio

from service.curso_service import CursoService
from service.estudiante_service import EstudianteService
from service.grupo_service import GrupoService


curso_service = CursoService()
estudiante_service = EstudianteService()
grupo_service = GrupoService(curso_service, estudiante_service)


def mostrar_menu():
    print()
    print("========================================")
    print("               STUDYLINK")
    print("========================================")
    print("1. Registrar grupo")
    print("2. Listar grupos")
    print("3. Buscar grupo")
    print("4. Ordenar grupos por nombre")
    print("5. Modificar objetivo de grupo")
    print("6. Eliminar grupo")
    print("7. Registrar estudiante")
    print("8. Listar estudiantes")
    print("9. Buscar estudiante")
    print("10. Ordenar estudiantes por nombre")
    print("11. Modificar disponibilidad")
    print("12. Agregar estudiante a grupo")
    print("13. Eliminar estudiante de grupo")
    print("14. Listar integrantes de grupo")
    print("15. Gestionar cursos")
    print("0. Salir")
    print("========================================")


def mostrar_grupos(grupos):
    if len(grupos) == 0:
        print("No hay grupos para mostrar.")
        return

    for grupo in grupos:
        print(grupo.mostrar_info())


def mostrar_estudiantes(estudiantes):
    if len(estudiantes) == 0:
        print("No hay estudiantes para mostrar.")
        return

    for estudiante in estudiantes:
        print(estudiante.mostrar_info())


def gestionar_cursos():
    while True:
        print()
        print("========== CURSOS ==========")
        print("1. Registrar curso")
        print("2. Listar cursos")
        print("3. Buscar curso")
        print("4. Ordenar cursos")
        print("0. Volver")
        print("============================")

        opcion = input("Seleccione una opción: ")

        if opcion == "1":
            codigo = input("Código del curso: ")
            nombre = input("Nombre del curso: ")
            estado, mensaje = curso_service.registrar(codigo, nombre)
            print(mensaje)

        elif opcion == "2":
            cursos = curso_service.listar()
            if len(cursos) == 0:
                print("No hay cursos registrados.")
            else:
                for curso in cursos:
                    print(curso.mostrar_info())

        elif opcion == "3":
            codigo = input("Código del curso: ")
            curso = curso_service.buscar(codigo)
            if curso is None:
                print("Curso no encontrado.")
            else:
                print(curso.mostrar_info())

        elif opcion == "4":
            cursos = curso_service.ordenar_por_nombre()
            if len(cursos) == 0:
                print("No hay cursos registrados.")
            else:
                for curso in cursos:
                    print(curso.mostrar_info())

        elif opcion == "0":
            break

        else:
            print("Opción no válida.")



def obtener_texto_respuesta(eventos):
    respuesta = ""
    for evento in eventos:
        if evento.is_final_response():
            contenido = getattr(evento, "content", None)
            partes = getattr(contenido, "parts", []) if contenido else []
            textos = [parte.text for parte in partes if getattr(parte, "text", None)]
            respuesta = "\n".join(textos)
    return respuesta or "No se recibió una respuesta del asistente."


def iniciar_asistente_ia():
    try:
        from google.adk.runners import InMemoryRunner
        from agente import root_agent
        from seguridad import consulta_restringida, MENSAJE_PRIVACIDAD
    except ImportError:
        print("No se pudo cargar StudyLink AI. Instala las dependencias de requirements.txt.")
        return
    except Exception:
        print("No se pudo iniciar StudyLink AI. Revisa la configuración del agente.")
        return

    ejecutor = InMemoryRunner(agent=root_agent)

    async def conversar():
        print()
        print("========================================")
        print("              STUDYLINK AI")
        print("========================================")
        print("Escribe tu consulta en lenguaje natural.")
        print("Escribe VOLVER para regresar al menú principal.")
        print("El asistente solo consulta información académica general.")

        while True:
            pregunta = input("\nTú: ").strip()

            if pregunta.upper() == "VOLVER":
                print("Regresando al menú de StudyLink...")
                break

            if pregunta == "":
                continue

            if consulta_restringida(pregunta):
                print("\nStudyLink AI: " + MENSAJE_PRIVACIDAD)
                continue

            try:
                eventos = await ejecutor.run_debug(pregunta, quiet=True)
                respuesta = obtener_texto_respuesta(eventos)
                print("\nStudyLink AI: " + respuesta)
            except Exception:
                print("\nStudyLink AI: No pude procesar la consulta. Revisa tu conexión y la clave del modelo.")

    try:
        asyncio.run(conversar())
    except KeyboardInterrupt:
        print("\nAsistente cerrado. Regresando al menú principal.")


def main():
    while True:
        mostrar_menu()
        print("Escribe IA en esta misma entrada para abrir el asistente.")
        opcion = input("Seleccione una opción: ").strip()

        if opcion.upper() == "IA":
            iniciar_asistente_ia()

        elif opcion == "1":
            print()
            print("----- REGISTRAR GRUPO -----")

            codigo = input("Código del grupo: ")
            nombre = input("Nombre del grupo: ")
            codigo_curso = input("Código del curso: ")
            nombre_curso = input("Nombre del curso: ")
            objetivo = input("Objetivo del grupo: ")

            estado, mensaje = grupo_service.registrar(
                codigo,
                nombre,
                codigo_curso,
                nombre_curso,
                objetivo
            )
            print(mensaje)

        elif opcion == "2":
            print()
            print("----- LISTA DE GRUPOS -----")
            mostrar_grupos(grupo_service.listar())

        elif opcion == "3":
            criterio = input("Ingrese código, nombre del grupo o código del curso: ")
            mostrar_grupos(grupo_service.buscar(criterio))

        elif opcion == "4":
            print()
            print("----- GRUPOS ORDENADOS -----")
            mostrar_grupos(grupo_service.ordenar_por_nombre())

        elif opcion == "5":
            codigo = input("Código del grupo: ")
            objetivo = input("Nuevo objetivo: ")
            estado, mensaje = grupo_service.modificar_objetivo(codigo, objetivo)
            print(mensaje)

        elif opcion == "6":
            codigo = input("Código del grupo a eliminar: ")
            estado, mensaje = grupo_service.eliminar(codigo)
            print(mensaje)

        elif opcion == "7":
            print()
            print("----- REGISTRAR ESTUDIANTE -----")

            codigo = input("Código del estudiante: ")
            nombre = input("Nombre del estudiante: ")
            disponibilidad = input("Disponibilidad: ")

            estado, mensaje = estudiante_service.registrar(
                codigo,
                nombre,
                disponibilidad
            )
            print(mensaje)

        elif opcion == "8":
            print()
            print("----- LISTA DE ESTUDIANTES -----")
            mostrar_estudiantes(estudiante_service.listar())

        elif opcion == "9":
            codigo = input("Código del estudiante: ")
            estudiante = estudiante_service.buscar(codigo)

            if estudiante is None:
                print("Estudiante no encontrado.")
            else:
                print(estudiante.mostrar_info())

        elif opcion == "10":
            print()
            print("----- ESTUDIANTES ORDENADOS -----")
            mostrar_estudiantes(estudiante_service.ordenar_por_nombre())

        elif opcion == "11":
            codigo = input("Código del estudiante: ")
            disponibilidad = input("Nueva disponibilidad: ")
            estado, mensaje = estudiante_service.modificar_disponibilidad(
                codigo,
                disponibilidad
            )
            print(mensaje)

        elif opcion == "12":
            codigo_grupo = input("Código del grupo: ")
            codigo_estudiante = input("Código del estudiante: ")
            estado, mensaje = grupo_service.agregar_estudiante(
                codigo_grupo,
                codigo_estudiante
            )
            print(mensaje)

        elif opcion == "13":
            codigo_grupo = input("Código del grupo: ")
            codigo_estudiante = input("Código del estudiante: ")
            estado, mensaje = grupo_service.eliminar_estudiante(
                codigo_grupo,
                codigo_estudiante
            )
            print(mensaje)

        elif opcion == "14":
            codigo_grupo = input("Código del grupo: ")
            integrantes = grupo_service.listar_integrantes(codigo_grupo)

            if integrantes is None:
                print("Grupo no encontrado.")
            else:
                print()
                print("----- INTEGRANTES -----")
                mostrar_estudiantes(integrantes)

        elif opcion == "15":
            gestionar_cursos()

        elif opcion == "0":
            print("Saliendo de StudyLink...")
            break

        else:
            print("Opción no válida.")


if __name__ == "__main__":
    main()
