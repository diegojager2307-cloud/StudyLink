class Estudiante:
    def __init__(self, codigo, nombre, disponibilidad=""):
        self.codigo = codigo
        self.nombre = nombre
        self.disponibilidad = disponibilidad

    def mostrar_info(self):
        return f"{self.codigo} - {self.nombre} - Disponibilidad: {self.disponibilidad}"
