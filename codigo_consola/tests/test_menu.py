import io
import re
import unittest
from contextlib import redirect_stdout
import main


class PruebasMenu(unittest.TestCase):
    def test_conserva_quince_opciones_y_salida(self):
        salida = io.StringIO()
        with redirect_stdout(salida):
            main.mostrar_menu()
        texto = salida.getvalue()
        opciones = re.findall(r"^([0-9]+)\. ", texto, flags=re.MULTILINE)
        self.assertEqual(opciones, [str(numero) for numero in range(1, 16)] + ["0"])
        self.assertNotIn("16.", texto)


if __name__ == "__main__":
    unittest.main()
