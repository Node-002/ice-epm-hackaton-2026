"""Pruebas de C2 con datos SINTÉTICOS. Uso (desde 03_MODELOS): python -m unittest discover -s tests_c2 -t ."""
import random
import unittest
from datetime import date, timedelta

import c2  # noqa: F401
from c2.ejecutar import render
from c2.salud_pago import K, Factura, ParametrosC2, analizar, clasificar_final, historial, resultado_en, utilizable_en

P = ParametrosC2(iteraciones_logit=300)


def fac(h, E, V, P_=None, estado="Pagada", mora=False):
    f = Factura(h, E, V, P_, estado if (P_ or estado != "Pagada") else "Pendiente", mora)
    clasificar_final(f, P)
    return f


class TestCapaB(unittest.TestCase):
    def test_casos_del_documento(self):
        V = date(2026, 3, 10)
        self.assertEqual(fac("Z", date(2026, 3, 1), V, date(2026, 3, 8)).categoria, "Negativa")  # P < U
        self.assertEqual(fac("Z", date(2026, 3, 1), V, V).categoria, "Negativa")  # P = U
        self.assertEqual(fac("Z", date(2026, 3, 1), V, date(2026, 3, 12)).categoria, "Positiva")  # P > U
        self.assertEqual(fac("Z", date(2026, 8, 1), date(2026, 8, 20)).categoria, "Positiva")  # sin P, U < K
        self.assertEqual(fac("Z", date(2026, 9, 1), K).categoria, "No observable")  # U = K
        self.assertEqual(fac("Z", date(2026, 9, 1), date(2026, 9, 30)).categoria, "No observable")  # U > K
        self.assertEqual(fac("Z", date(2026, 8, 1), date(2026, 8, 20), K).categoria, "AMB-K")
        self.assertEqual(fac("Z", date(2026, 8, 1), date(2026, 8, 20), estado="Cancelada").categoria, "FUERA-D013")
        f = Factura("Z", date(2026, 3, 1), date(2026, 3, 20), None, "Pagada")
        clasificar_final(f, P)
        self.assertEqual(f.categoria, "CAL")
        g = Factura("Z", date(2026, 3, 1), date(2026, 3, 20), date(2026, 3, 5), "Pagada", en_mora=True)
        clasificar_final(g, P)
        self.assertEqual(g.categoria, "CAL")


class TestCapaA(unittest.TestCase):
    def test_pago_en_K_no_es_visible_antes_de_K(self):
        j = fac("Z", date(2026, 6, 1), date(2026, 6, 20), K)  # final AMB-K
        self.assertEqual(j.categoria, "AMB-K")
        t = date(2026, 8, 1)
        self.assertTrue(utilizable_en(j, t))
        self.assertEqual(resultado_en(j, t, P), 1)  # sin pago visible y U < t → positiva en t

    def test_cancelada_y_mora_no_alteran_el_historial(self):
        a = fac("Z", date(2026, 5, 1), date(2026, 5, 20), estado="Cancelada")
        b = fac("Z", date(2026, 6, 1), date(2026, 6, 20), date(2026, 7, 5), mora=True)  # CAL al corte
        objetivo = fac("Z", date(2026, 8, 1), date(2026, 8, 20), date(2026, 8, 10))
        h1, h2 = historial([a, b, objetivo], objetivo, objetivo.E, P)
        self.assertEqual((h1, h2), (2, 2))

    def test_no_resuelta_si_umbral_no_ha_pasado(self):
        j = fac("Z", date(2026, 7, 25), date(2026, 8, 10))
        self.assertIsNone(resultado_en(j, date(2026, 8, 1), P))


def sintetico(n_hogares=10, meses=17, semilla=1):
    """Hogares con distinta propensión a pagar tarde (Z00…)."""
    rng = random.Random(semilla)
    fs = []
    for i in range(n_hogares):
        prop = 0.6 if i < n_hogares // 2 else 0.1
        for m in range(meses):
            E = date(2025, 4, 1) + timedelta(days=30 * m)
            V = E + timedelta(days=15)
            if V >= K:
                fs.append(fac(f"Z{i:02d}", E, V))
                continue
            tarde = rng.random() < prop
            P_ = V + timedelta(days=rng.randint(3, 20)) if tarde else V - timedelta(days=rng.randint(0, 5))
            if P_ >= K:
                P_ = None
            fs.append(fac(f"Z{i:02d}", E, V, P_))
    return fs


class TestModelos(unittest.TestCase):
    def test_entrenamiento_y_evaluacion_separados_y_regla(self):
        r = analizar(sintetico(), P)
        C = P.corte_entrenamiento
        self.assertTrue(all(f.E < C for f in r["train"]))
        self.assertTrue(all(f.E >= C for f in r["evalu"]))
        self.assertIn("B0", r["briers"])
        self.assertIn(r["elegido"], ("B0", "B1", "M"))
        if r["elegido"] == "B1":
            self.assertLess(r["briers"]["B1"], r["briers"]["B0"])
        self.assertEqual(len(r["proximas"]), 10)

    def test_historial_predice_mejor_que_prevalencia(self):
        r = analizar(sintetico(n_hogares=12), P)
        self.assertLess(r["briers"]["B1"], r["briers"]["B0"])

    def test_reporte_sin_identificadores(self):
        r = analizar(sintetico(), P)
        texto, _ = render(r, {"Prueba": "sintética"})
        for i in range(10):
            self.assertNotIn(f"Z{i:02d}", texto)
        self.assertIn("Clasificación de C2", texto)

    def test_proporcion_suprimida_si_una_clase_lo_esta(self):
        """Solo 2 de 10 hogares tienen facturas negativas: «Negativa» se suprime y la proporción también,
        porque junto con las positivas permitiría despejar el conteo suprimido."""
        fs = []
        for i in range(10):
            for m in range(6):
                E = date(2025, 5, 1) + timedelta(days=30 * m)
                V = E + timedelta(days=15)
                P_ = V - timedelta(days=1) if i < 2 else V + timedelta(days=5)
                fs.append(fac(f"Z{i:02d}", E, V, P_))
        texto, sup = render(analizar(fs, P), {})
        self.assertIn("categoria_Negativa", sup)
        self.assertIn("proporcion_mora", sup)
        self.assertNotIn("%) (descriptivo)", texto.replace("suprimido (<5 hogares) (descriptivo)", ""))

    def test_pocos_hogares_suprime_metricas(self):
        r = analizar(sintetico(n_hogares=4), P)
        texto, _ = render(r, {})
        self.assertIn("suprimido", texto)


if __name__ == "__main__":
    unittest.main()
