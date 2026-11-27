import csv
import os


def asegurar_archivo(ruta, encabezados):
    carpeta = os.path.dirname(ruta)
    if carpeta:
        os.makedirs(carpeta, exist_ok=True)

    if not os.path.exists(ruta):
        with open(ruta, "w", newline="", encoding="utf-8") as archivo:
            writer = csv.DictWriter(archivo, fieldnames=encabezados)
            writer.writeheader()


def leer_csv(ruta, encabezados):
    asegurar_archivo(ruta, encabezados)

    with open(ruta, "r", newline="", encoding="utf-8") as archivo:
        reader = csv.DictReader(archivo)
        return list(reader)


def escribir_csv(ruta, encabezados, filas):
    asegurar_archivo(ruta, encabezados)

    with open(ruta, "w", newline="", encoding="utf-8") as archivo:
        writer = csv.DictWriter(archivo, fieldnames=encabezados)
        writer.writeheader()
        writer.writerows(filas)
