from modelo.estudiante import Estudiante
from repository.estudiante_repository import EstudianteRepository


class EstudianteService:
    def __init__(self):
        self.repository = EstudianteRepository()

    def registrar(self, codigo, nombre, disponibilidad):
        estudiantes = self.repository.cargar_todos()

        for estudiante in estudiantes:
            if estudiante.codigo.lower() == codigo.lower():
                return False, "Ya existe un estudiante con ese código."

        estudiantes.append(Estudiante(codigo, nombre, disponibilidad))
        self.repository.guardar_todos(estudiantes)

        return True, "Estudiante registrado correctamente."

    def listar(self):
        return self.repository.cargar_todos()

    def buscar(self, codigo):
        estudiantes = self.repository.cargar_todos()

        for estudiante in estudiantes:
            if estudiante.codigo.lower() == codigo.lower():
                return estudiante

        return None

    def ordenar_por_nombre(self):
        estudiantes = self.repository.cargar_todos()
        return sorted(estudiantes, key=lambda estudiante: estudiante.nombre.lower())

    def modificar_disponibilidad(self, codigo, nueva_disponibilidad):
        estudiantes = self.repository.cargar_todos()

        for estudiante in estudiantes:
            if estudiante.codigo.lower() == codigo.lower():
                estudiante.disponibilidad = nueva_disponibilidad
                self.repository.guardar_todos(estudiantes)
                return True, "Disponibilidad actualizada correctamente."

        return False, "Estudiante no encontrado."
