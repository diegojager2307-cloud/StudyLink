import importlib.util
import sys
import types
import unittest


def instalar_adk_falso_si_no_existe():
    try:
        import google.adk.agents  # noqa: F401
        return
    except ImportError:
        pass

    google = types.ModuleType("google")
    google.__path__ = []
    adk = types.ModuleType("google.adk")
    adk.__path__ = []
    agents = types.ModuleType("google.adk.agents")

    class AgentFalso:
        def __init__(self, **kwargs):
            self.configuracion = kwargs

    agents.Agent = AgentFalso
    sys.modules["google"] = google
    sys.modules["google.adk"] = adk
    sys.modules["google.adk.agents"] = agents


instalar_adk_falso_si_no_existe()
import agente


class PruebasHerramientas(unittest.TestCase):
    def test_resumen_general(self):
        resultado = agente.consultar_resumen_general()
        self.assertEqual(resultado["total_cursos"], 4)
        self.assertEqual(resultado["total_estudiantes"], 45)
        self.assertEqual(resultado["total_grupos"], 20)
        self.assertEqual(resultado["total_participaciones"], 73)

    def test_catalogo_cursos(self):
        resultado = agente.consultar_cursos()
        self.assertEqual(resultado["cantidad"], 4)
        self.assertTrue(all("codigo" in curso and "nombre" in curso for curso in resultado["cursos"]))

    def test_grupos_por_curso(self):
        resultado = agente.consultar_grupos_por_curso()
        self.assertEqual(sum(fila["cantidad_grupos"] for fila in resultado["resumen"]), 20)

    def test_detalle_grupo_no_expone_integrantes(self):
        resultado = agente.consultar_detalle_grupo("G05")
        self.assertIn("objetivo", resultado)
        self.assertIn("cantidad_integrantes", resultado)
        self.assertNotIn("integrantes", resultado)
        self.assertNotIn("estudiantes", resultado)

    def test_lista_grupos_no_expone_codigos_de_estudiantes(self):
        resultado = agente.consultar_grupos()
        self.assertEqual(resultado["cantidad"], 20)
        for grupo in resultado["grupos"]:
            self.assertNotIn("integrantes", grupo)
            self.assertNotIn("estudiantes", grupo)
            self.assertNotIn("disponibilidad", grupo)

    def test_agente_tiene_un_root_agent_y_herramientas_solo_lectura(self):
        self.assertIsNotNone(agente.root_agent)
        herramientas = agente.root_agent.tools
        self.assertEqual(len(herramientas), 5)
        self.assertTrue(all(callable(herramienta) for herramienta in herramientas))


if __name__ == "__main__":
    unittest.main()
