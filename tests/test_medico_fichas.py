"""El médico rehace fichas y catálogos después de cambiar qué productos se ven (vuelta 19, 18/12)."""
import os
import unittest

WF = os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "medico-y-mejora.yml")


class MedicoFichas(unittest.TestCase):
    def test_fichas_despues_de_calidad_y_antes_de_guardar(self):
        s = open(WF, encoding="utf-8").read()
        calidad, mejora = s.index("scripts/calidad.py"), s.index("scripts/mejora_web.py")
        vig, fichas, guardar = s.index("scripts/vigilante.py"), s.index("scripts/feeds_and_pages.py"), s.index("3. Guardar cambios")
        self.assertTrue(calidad < mejora < vig < fichas < guardar)


if __name__ == "__main__":
    unittest.main()
