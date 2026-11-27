from pathlib import Path
from modelo.estudiante import Estudiante
from utils.csv_utils import leer_csv, escribir_csv


class EstudianteRepository:
    def __init__(self):
        base = Path(__file__).resolve().parent.parent
        self.ruta = str(base / "data" / "estudiantes.csv")
        self.encabezados = ["codigo", "nombre", "disponibilidad"]

    def cargar_todos(self):
        filas = leer_csv(self.ruta, self.encabezados)
        estudiantes = []

        for fila in filas:
            estudiantes.append(
                Estudiante(fila["codigo"], fila["nombre"], fila["disponibilidad"])
            )

        return estudiantes

    def guardar_todos(self, estudiantes):
        filas = []

        for estudiante in estudiantes:
            filas.append({
                "codigo": estudiante.codigo,
                "nombre": estudiante.nombre,
                "disponibilidad": estudiante.disponibilidad
            })

        escribir_csv(self.ruta, self.encabezados, filas)
