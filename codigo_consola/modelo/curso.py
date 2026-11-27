class Curso:
    def __init__(self, codigo, nombre):
        self.codigo = codigo
        self.nombre = nombre

    def mostrar_info(self):
        return f"{self.codigo} - {self.nombre}"
