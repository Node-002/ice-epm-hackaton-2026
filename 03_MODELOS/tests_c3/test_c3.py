"""Pruebas de C3 con datos SINTÉTICOS. Uso (desde 03_MODELOS): python -m unittest discover -s tests_c3 -t ."""
import unittest

import c3  # noqa: F401
from c1.ejecutar import analizar
from c3.ejecutar import render
from c3.ice import calcular, rango_percentil, sensibilidad, spearman
from tests_c1.test_c1 import P_RAPIDO, hogares


def aptos(grupos):
    r = analizar(hogares(grupos), P_RAPIDO)
    return [s for s in r["senales"] if s.apto_segmentacion]


class TestICE(unittest.TestCase):
    def test_rango_percentil_con_empates(self):
        self.assertEqual(rango_percentil([1, 2, 3]), [0.0, 0.5, 1.0])
        self.assertEqual(rango_percentil([5, 5, 9]), [0.25, 0.25, 1.0])
        self.assertEqual(rango_percentil([7]), [0.5])

    def test_rango_0_100_y_orientacion(self):
        s = aptos({"noche": 5, "manana": 5, "base": 5})
        r = calcular(s)
        self.assertTrue(all(0 <= x <= 100 for x in r.ice))
        # El hogar de mayor consumo diario tiene el menor subíndice de intensidad.
        i_max = max(range(len(s)), key=lambda i: s[i].consumo_diario_kwh)
        self.assertEqual(r.subindices["intensidad"][i_max], min(r.subindices["intensidad"]))
        # Los de carga base alta (patrón «base») puntúan peor en carga base que los de patrón «noche».
        base = [r.subindices["carga_base"][i] for i, x in enumerate(s) if x.fraccion_base > 0.8]
        otros = [r.subindices["carga_base"][i] for i, x in enumerate(s) if x.fraccion_base <= 0.8]
        self.assertLess(max(base), min(otros) + 1e-9)

    def test_sensibilidad_y_spearman(self):
        s = aptos({"noche": 5, "manana": 5, "base": 5})
        r = calcular(s)
        sens = sensibilidad(s, r)
        self.assertIn("punta 19–23 h", sens)
        self.assertAlmostEqual(spearman(r.ice, r.ice), 1.0)
        self.assertTrue(all(-1 <= rho <= 1 for rho, _ in sens.values()))

    def test_reporte_sin_identificadores_y_bandas_controladas(self):
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        s = [x for x in analizar(datos, P_RAPIDO)["senales"] if x.apto_segmentacion]
        r = calcular(s)
        texto, _ = render(r, sensibilidad(s, r), {})
        for h in datos:
            self.assertNotIn(h, texto)
        self.assertIn("ICE medio", texto)

    def test_variable_constante_no_rompe_el_reporte(self):
        s = aptos({"noche": 6})
        for x in s:
            x.perfil = [1 / 24] * 24  # punta idéntica en todos
        r = calcular(s)
        texto, _ = render(r, sensibilidad(s, r), {})
        self.assertIn("n/c", texto)

    def test_limites_de_bandas(self):
        from c3.ejecutar import BANDAS
        idx = lambda x: next(i for i, (a, b, _) in enumerate(BANDAS) if a <= x < b)
        self.assertEqual((idx(39.99), idx(40), idx(59.99), idx(60), idx(100)), (0, 1, 1, 2, 2))

    def test_menos_de_cinco_hogares_suprime(self):
        s = aptos({"noche": 3})
        texto, sup = render(calcular(s), {}, {})
        self.assertIn("suprimido", texto)


if __name__ == "__main__":
    unittest.main()
