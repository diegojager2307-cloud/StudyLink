class GrupoEstudio:
    def __init__(self, codigo, nombre, codigo_curso, objetivo, integrantes=None):
        self.codigo = codigo
        self.nombre = nombre
        self.codigo_curso = codigo_curso
        self.objetivo = objetivo
        self.integrantes = integrantes if integrantes is not None else []

    def mostrar_info(self):
        return (
            f"{self.codigo} - {self.nombre} | "
            f"Curso: {self.codigo_curso} | "
            f"Objetivo: {self.objetivo} | "
            f"Integrantes: {len(self.integrantes)}"
        )
