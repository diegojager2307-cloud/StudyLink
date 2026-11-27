from pathlib import Path
from modelo.curso import Curso
from utils.csv_utils import leer_csv, escribir_csv


class CursoRepository:
    def __init__(self):
        base = Path(__file__).resolve().parent.parent
        self.ruta = str(base / "data" / "cursos.csv")
        self.encabezados = ["codigo", "nombre"]

    def cargar_todos(self):
        filas = leer_csv(self.ruta, self.encabezados)
        cursos = []

        for fila in filas:
            cursos.append(Curso(fila["codigo"], fila["nombre"]))

        return cursos

    def guardar_todos(self, cursos):
        filas = []

        for curso in cursos:
            filas.append({"codigo": curso.codigo, "nombre": curso.nombre})

        escribir_csv(self.ruta, self.encabezados, filas)
