from modelo.curso import Curso
from repository.curso_repository import CursoRepository


class CursoService:
    def __init__(self):
        self.repository = CursoRepository()

    def registrar(self, codigo, nombre):
        cursos = self.repository.cargar_todos()

        for curso in cursos:
            if curso.codigo.lower() == codigo.lower():
                return False, "Ya existe un curso con ese código."

        cursos.append(Curso(codigo, nombre))
        self.repository.guardar_todos(cursos)

        return True, "Curso registrado correctamente."

    def listar(self):
        return self.repository.cargar_todos()

    def buscar(self, codigo):
        cursos = self.repository.cargar_todos()

        for curso in cursos:
            if curso.codigo.lower() == codigo.lower():
                return curso

        return None

    def ordenar_por_nombre(self):
        cursos = self.repository.cargar_todos()
        return sorted(cursos, key=lambda curso: curso.nombre.lower())
