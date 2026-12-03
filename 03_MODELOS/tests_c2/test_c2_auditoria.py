"""Pruebas de las correcciones de la auditoría de Codex sobre C2 (datos SINTÉTICOS)."""
import unittest
from datetime import date, timedelta

import c2  # noqa: F401
from c2.ejecutar import construir_facturas, render
from c2.salud_pago import ParametrosC2, ajustar_logit, analizar
from tests_c2.test_c2 import P, fac, sintetico


class TablaFalsa:
    def __init__(self, columnas, filas):
        self.columnas, self.filas = columnas, filas

    def indice(self, c):
        return self.columnas.index(c)


FAC_COLS = ["id_service", "id_account", "date", "date_expiration", "date_payment", "state", "payment_value",
            "concepts", "platform_payments"]


class TestEnlaceMora(unittest.TestCase):
    def test_no_se_propaga_a_facturas_ambiguas_ni_a_bill_con_varios_hogares(self):
        fac_t = TablaFalsa(FAC_COLS, [
            ["Z01", "C1", "2026-05-01", "2026-05-20", "2026-05-10", "Pagada", "1", "[]", "[]"],
            ["Z01", "C1", "2026-05-02", "2026-05-20", "", "Pendiente", "1", "[]", "[]"],  # mismo vencimiento
            ["Z02", "C2", "2026-05-01", "2026-05-20", "2026-05-10", "Pagada", "1", "[]", "[]"]])
        mora_t = TablaFalsa(["id_bill", "due_date", "days"], [["F1", "2026-05-20", "1"], ["F2", "2026-05-20", "1"]])
        fp_t = TablaFalsa(["id_bill", "id_service"], [["F1", "Z01"], ["F2", "Z02"], ["F2", "Z03"]])
        fs = construir_facturas(fac_t, mora_t, fp_t)
        self.assertFalse(any(f.en_mora for f in fs))
        self.assertEqual(construir_facturas.enlace, {"enlazados": 0, "sin_hogar_unico": 1, "sin_factura_unica": 1})


class TestPrivacidadC2(unittest.TestCase):
    def test_nunca_una_sola_categoria_oculta(self):
        fs = sintetico(n_hogares=10)
        fs[0].categoria, fs[0].clase = "CAL", None  # una sola factura CAL en un hogar
        texto, sup = render(analizar(fs, P), {})
        ocultas = [s for s in sup if s.startswith("categoria_")]
        self.assertNotEqual(len(ocultas), 1)

    def test_prevalencia_suprimida_si_positivas_de_pocos_hogares(self):
        fs = []
        for i in range(10):
            for m in range(12):
                E = date(2025, 4, 1) + timedelta(days=30 * m)
                V = E + timedelta(days=15)
                tarde = i == 0  # solo un hogar paga tarde
                fs.append(fac(f"Z{i:02d}", E, V, V + timedelta(days=5) if tarde else V - timedelta(days=1)))
        texto, sup = render(analizar(fs, P), {})
        self.assertIn("prevalencia", sup)


class TestConvergencia(unittest.TestCase):
    def test_logit_sin_convergencia_devuelve_none(self):
        p = ParametrosC2(iteraciones_logit=10)
        X = [[0.0, 1.0], [1.0, 2.0], [0.5, 1.0], [0.2, 3.0]]
        self.assertIsNone(ajustar_logit(X, [0, 1, 1, 0], p))

    def test_logit_sin_paso_no_devuelve_modelo(self):
        X = [[i / 10, 1.0] for i in range(10)]
        self.assertIsNone(ajustar_logit(X, [0, 0, 0, 1, 0, 1, 1, 0, 1, 1], ParametrosC2(paso_logit=0)))

    def test_b0_se_declara_no_alcanzado(self):
        from c2.ejecutar import render as rend
        r = analizar(sintetico(), P)
        r["elegido"] = "B0"
        texto, _ = rend(r, {})
        self.assertIn("No alcanzado", texto)

    def test_logit_converge_en_caso_simple(self):
        X = [[i / 10, 1.0] for i in range(10)]
        y = [0, 0, 0, 1, 0, 1, 1, 0, 1, 1]
        self.assertIsNotNone(ajustar_logit(X, y, ParametrosC2()))


if __name__ == "__main__":
    unittest.main()
