from pathlib import Path
from modelo.grupo_estudio import GrupoEstudio
from utils.csv_utils import leer_csv, escribir_csv


class GrupoRepository:
    def __init__(self):
        base = Path(__file__).resolve().parent.parent
        self.ruta = str(base / "data" / "grupos.csv")
        self.encabezados = [
            "codigo",
            "nombre",
            "codigo_curso",
            "objetivo",
            "integrantes"
        ]

    def cargar_todos(self):
        filas = leer_csv(self.ruta, self.encabezados)
        grupos = []

        for fila in filas:
            integrantes = []
            if fila["integrantes"].strip() != "":
                integrantes = fila["integrantes"].split(";")

            grupos.append(
                GrupoEstudio(
                    fila["codigo"],
                    fila["nombre"],
                    fila["codigo_curso"],
                    fila["objetivo"],
                    integrantes
                )
            )

        return grupos

    def guardar_todos(self, grupos):
        filas = []

        for grupo in grupos:
            filas.append({
                "codigo": grupo.codigo,
                "nombre": grupo.nombre,
                "codigo_curso": grupo.codigo_curso,
                "objetivo": grupo.objetivo,
                "integrantes": ";".join(grupo.integrantes)
            })

        escribir_csv(self.ruta, self.encabezados, filas)
