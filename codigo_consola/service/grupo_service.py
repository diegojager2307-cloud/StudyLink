from modelo.grupo_estudio import GrupoEstudio
from repository.grupo_repository import GrupoRepository


class GrupoService:
    def __init__(self, curso_service, estudiante_service):
        self.repository = GrupoRepository()
        self.curso_service = curso_service
        self.estudiante_service = estudiante_service

    def registrar(self, codigo, nombre, codigo_curso, nombre_curso, objetivo):
        grupos = self.repository.cargar_todos()

        for grupo in grupos:
            if grupo.codigo.lower() == codigo.lower():
                return False, "Ya existe un grupo con ese código."

        curso = self.curso_service.buscar(codigo_curso)

        if curso is None:
            self.curso_service.registrar(codigo_curso, nombre_curso)

        grupos.append(
            GrupoEstudio(codigo, nombre, codigo_curso, objetivo)
        )
        self.repository.guardar_todos(grupos)

        return True, "Grupo registrado correctamente."

    def listar(self):
        return self.repository.cargar_todos()

    def buscar(self, criterio):
        grupos = self.repository.cargar_todos()
        encontrados = []
        criterio = criterio.lower()

        for grupo in grupos:
            if (
                criterio in grupo.codigo.lower()
                or criterio in grupo.nombre.lower()
                or criterio in grupo.codigo_curso.lower()
            ):
                encontrados.append(grupo)

        return encontrados

    def ordenar_por_nombre(self):
        grupos = self.repository.cargar_todos()
        return sorted(grupos, key=lambda grupo: grupo.nombre.lower())

    def modificar_objetivo(self, codigo_grupo, nuevo_objetivo):
        grupos = self.repository.cargar_todos()

        for grupo in grupos:
            if grupo.codigo.lower() == codigo_grupo.lower():
                grupo.objetivo = nuevo_objetivo
                self.repository.guardar_todos(grupos)
                return True, "Objetivo actualizado correctamente."

        return False, "Grupo no encontrado."

    def eliminar(self, codigo_grupo):
        grupos = self.repository.cargar_todos()

        for grupo in grupos:
            if grupo.codigo.lower() == codigo_grupo.lower():
                grupos.remove(grupo)
                self.repository.guardar_todos(grupos)
                return True, "Grupo eliminado correctamente."

        return False, "Grupo no encontrado."

    def agregar_estudiante(self, codigo_grupo, codigo_estudiante):
        grupos = self.repository.cargar_todos()
        estudiante = self.estudiante_service.buscar(codigo_estudiante)

        if estudiante is None:
            return False, "El estudiante no existe. Regístralo primero."

        for grupo in grupos:
            if grupo.codigo.lower() == codigo_grupo.lower():
                for codigo in grupo.integrantes:
                    if codigo.lower() == codigo_estudiante.lower():
                        return False, "El estudiante ya pertenece al grupo."

                grupo.integrantes.append(codigo_estudiante)
                self.repository.guardar_todos(grupos)
                return True, "Estudiante agregado al grupo correctamente."

        return False, "Grupo no encontrado."

    def eliminar_estudiante(self, codigo_grupo, codigo_estudiante):
        grupos = self.repository.cargar_todos()

        for grupo in grupos:
            if grupo.codigo.lower() == codigo_grupo.lower():
                codigo_encontrado = None

                for codigo in grupo.integrantes:
                    if codigo.lower() == codigo_estudiante.lower():
                        codigo_encontrado = codigo
                        break

                if codigo_encontrado is None:
                    return False, "El estudiante no pertenece al grupo."

                grupo.integrantes.remove(codigo_encontrado)
                self.repository.guardar_todos(grupos)
                return True, "Estudiante eliminado del grupo."

        return False, "Grupo no encontrado."

    def listar_integrantes(self, codigo_grupo):
        grupos = self.repository.cargar_todos()

        for grupo in grupos:
            if grupo.codigo.lower() == codigo_grupo.lower():
                estudiantes = []

                for codigo in grupo.integrantes:
                    estudiante = self.estudiante_service.buscar(codigo)
                    if estudiante is not None:
                        estudiantes.append(estudiante)

                return estudiantes

        return None
