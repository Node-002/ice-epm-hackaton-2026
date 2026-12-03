"""Pruebas de C4 con datos SINTÉTICOS. Uso (desde 03_MODELOS): python -m unittest discover -s tests_c4 -t ."""
import unittest

import c4  # noqa: F401
from c4.ejecutar import analizar, render, totales
from c4.recomendador import ACCIONES, recomendar, tarifa_de_facturas


def fila(consumo, base, punta):
    return {"consumo_diario_kwh": consumo, "carga_base_kwh_h": base, "fraccion_base": base * 24 / consumo, "punta": punta}


class TestRecomendador(unittest.TestCase):
    def test_calculos_y_orden(self):
        u = {"fraccion_base": 0.3, "consumo_diario_kwh": 5.0, "punta": 0.2}
        rs = recomendar(fila(10.0, 0.2, 0.3), u, tarifa=800)
        self.assertEqual([r.accion.clave for r in rs][:2], ["carga_base", "intensidad"])
        base = next(r for r in rs if r.accion.clave == "carga_base")
        self.assertAlmostEqual(base.kwh_mes, 0.2 * 24 * 30 * 0.15)
        self.assertAlmostEqual(base.cop_mes, base.kwh_mes * 800)
        punta = next(r for r in rs if r.accion.clave == "punta")
        self.assertEqual(punta.kwh_mes, 0.0)  # desplazar no ahorra energía
        self.assertGreater(punta.kw_punta, 0)
        self.assertLessEqual(len(rs), 3)

    def test_sin_doble_conteo_entre_carga_base_e_intensidad(self):
        u = {"fraccion_base": 0.1, "consumo_diario_kwh": 5.0, "punta": 0.9}
        rs = {r.accion.clave: r for r in recomendar(fila(10.0, 2 / 24, 0.2), u, tarifa=800)}
        self.assertAlmostEqual(rs["carga_base"].kwh_mes, 2 * 30 * 0.15)
        self.assertAlmostEqual(rs["intensidad"].kwh_mes, (10 - 2) * 30 * 0.05)  # solo consumo variable

    def test_sin_tarifa_cop_none(self):
        u = {"fraccion_base": 0.1, "consumo_diario_kwh": 5.0, "punta": 0.9}
        self.assertTrue(all(r.cop_mes is None for r in recomendar(fila(10.0, 0.2, 0.2), u, tarifa=None)))

    def test_reporte_no_publica_hogares_por_accion(self):
        filas = {f"Z{i:02d}": fila(4.0 + i, 0.1 + 0.01 * i, 0.2 + 0.01 * i) for i in range(12)}
        recs, _ = analizar(filas, {h: 800 for h in filas})
        texto, _ = render(recs, {h: 800 for h in filas}, filas, {}, {1.0: None})
        self.assertNotIn("| Hogares |", texto)
        self.assertNotIn("al menos una recomendación", texto)

    def test_sin_senales_sin_recomendaciones(self):
        u = {"fraccion_base": 0.9, "consumo_diario_kwh": 50.0, "punta": 0.9}
        self.assertEqual(recomendar(fila(5.0, 0.1, 0.1), u, tarifa=800), [])

    def test_tarifa_ignora_canceladas_y_valores_invalidos(self):
        ea = lambda v: [{"concept": "Energía activa", "quantity": 100, "unit_value": v, "total": 1}]
        fs = [("Pagada", ea(800)), ("Pagada", ea(900)), ("Cancelada", ea(5000)), ("Pagada", ea("x")), ("Pagada", None)]
        self.assertEqual(tarifa_de_facturas(fs), 850)

    def test_totales_ocultan_el_total_si_una_accion_se_suprime(self):
        filas = {f"Z{i:02d}": fila(4.0 + i, 0.1 + 0.01 * i, 0.2 + 0.01 * i) for i in range(12)}
        recs, _ = analizar(filas, {h: 800 for h in filas})
        recs["Z00"] = []  # forzamos casos variados
        por, ocultas, tot = totales(recs, len(recs))
        if ocultas:
            self.assertIsNone(tot)
        texto, _ = render(recs, {h: 800 for h in filas}, filas, {}, {1.0: tot})
        for h in filas:
            self.assertNotIn(h, texto)
        self.assertIn("propuestas del equipo", texto)

    def test_accion_de_pocos_hogares_suprimida(self):
        filas = {f"Z{i:02d}": fila(5.0, 0.05, 0.1) for i in range(10)}
        filas["Z00"] = fila(5.0, 0.15, 0.1)  # solo un hogar con carga base alta... la mediana decide
        recs = {h: [] for h in filas}
        u = {"fraccion_base": 0.5, "consumo_diario_kwh": 100, "punta": 1}
        recs["Z00"] = recomendar(filas["Z00"], u, 800)  # 1 hogar con acción de carga base
        por, ocultas, tot = totales(recs, len(recs))
        self.assertIn("carga_base", ocultas)
        self.assertIsNone(tot)


if __name__ == "__main__":
    unittest.main()
