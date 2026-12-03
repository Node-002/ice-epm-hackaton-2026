"""Pruebas de C5 con datos SINTÉTICOS. Uso (desde 03_MODELOS): python -m unittest discover -s tests_c5 -t ."""
import unittest

import c5  # noqa: F401
from c4.ejecutar import analizar as analizar_c4
from c5.ejecutar import render
from c5.nino import escenario, expansion_n2, expuestos


def filas(n=12):
    return {f"Z{i:02d}": {"consumo_diario_kwh": 4.0 + i * 0.5, "carga_base_kwh_h": 0.08 + 0.01 * i,
                          "fraccion_base": (0.08 + 0.01 * i) * 24 / (4.0 + i * 0.5), "punta": 0.2 + 0.01 * i}
            for i in range(n)}


class TestC5(unittest.TestCase):
    def test_unidades_y_escalamiento(self):
        f = filas()
        recs, _ = analizar_c4(f, {h: 800 for h in f})
        e = escenario(recs, 6)
        self.assertAlmostEqual(e.gwh, e.kwh / 1e6)
        self.assertAlmostEqual(e.mw_punta, e.kw_punta / 1000)
        n2 = expansion_n2(e, len(f), 1200)
        self.assertAlmostEqual(n2.kwh, e.kwh * 100)
        self.assertAlmostEqual(escenario(recs, 12).kwh, 2 * e.kwh)

    def test_expuestos_con_definicion_explicita(self):
        f = filas()
        prob = {h: (0.5 if i % 2 == 0 else 0.1) for i, h in enumerate(sorted(f))}
        ex = expuestos(f, prob, {h: 800 for h in f})
        self.assertTrue(all(prob[h] >= 0.3 for h in ex))
        mediana = sorted(x["consumo_diario_kwh"] for x in f.values())[6]
        self.assertTrue(all(f[h]["consumo_diario_kwh"] >= 4.0 for h in ex))
        self.assertGreater(mediana, 0)

    def test_reporte_sin_identificadores(self):
        f = filas()
        recs, _ = analizar_c4(f, {h: 800 for h in f})
        texto, _ = render(recs, {}, len(recs), {})
        for h in f:
            self.assertNotIn(h, texto)
        self.assertIn("GWh", texto)
        self.assertIn("ilustrativo", texto)

    def test_clasificacion_e004_por_metrica(self):
        f = filas()
        recs, _ = analizar_c4(f, {h: 800 for h in f})
        texto, _ = render(recs, {}, len(recs), {})
        self.assertEqual(texto.count("| **Parcial** |"), 3)
        self.assertIn("suma teórica", texto)
        self.assertNotIn("coincidente en la muestra", texto)

    def test_cop_incompleto_sin_tarifa(self):
        f = filas()
        tarifas = {h: 800 for h in f}
        tarifas["Z11"] = None
        recs, _ = analizar_c4(f, tarifas)
        self.assertIsNone(escenario(recs, 6).cop)  # COP incompleto, nunca 0 ni error
        texto, _ = render(recs, {}, len(recs), {})  # no debe fallar
        self.assertIn("E-004", texto)

    def test_expuesto_sin_tarifa_cuenta_en_el_grupo(self):
        f = filas()
        prob = {h: 0.9 for h in f}
        tarifas = {h: 800 for h in f}
        tarifas["Z11"] = None
        ex = expuestos(f, prob, tarifas)
        self.assertIn("Z11", ex)
        self.assertIsNone(ex["Z11"])

    def test_expuestos_pocos_se_suprimen(self):
        f = filas()
        recs, _ = analizar_c4(f, {h: 800 for h in f})
        texto, sup = render(recs, {"Z00": 1000.0, "Z01": 900.0}, len(recs), {})
        self.assertIn("expuestos", sup)


if __name__ == "__main__":
    unittest.main()
