"""Pruebas de C1 con datos SINTÉTICOS (ningún dato de EPM).

Uso (desde 03_MODELOS):  python -m unittest discover -s tests_c1 -t .
"""
import random
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import c1  # noqa: F401  (añade el ETL al path)
from c1.config_c1 import ParametrosC1
from c1.ejecutar import analizar, ejecutar_c1
from c1.perfiles import senales_hogar
from c1.reporte_c1 import render
from c1.segmentacion import ari

INICIO = datetime(2025, 4, 1)
P_RAPIDO = ParametrosC1(reinicios=10, remuestreos=20)


def patron(tipo, hora):
    if tipo == "noche":
        return 1.5 if 18 <= hora < 24 else 0.2
    if tipo == "manana":
        return 1.5 if 6 <= hora < 12 else 0.2
    return 0.8 + (0.2 if 19 <= hora < 21 else 0.0)  # "base": carga base alta y casi plana


def lecturas(tipo, dias=60, semilla=0, ceros=None):
    rng = random.Random(semilla)
    out = []
    for k in range(dias * 24):
        m = INICIO + timedelta(hours=k)
        cons = round(patron(tipo, m.hour) * (1 + rng.uniform(-0.05, 0.05)), 4)
        if ceros and ceros[0] <= k < ceros[1]:
            cons = 0.0
        out.append((m, cons, 0.0))
    return out


def hogares(grupos):
    """grupos: {"noche": n, ...} → {id: lecturas}. Identificadores sintéticos Z00…"""
    datos, i = {}, 0
    for tipo, n in grupos.items():
        for _ in range(n):
            datos[f"Z{i:02d}"] = lecturas(tipo, semilla=i)
            i += 1
    return datos


class TestSenales(unittest.TestCase):
    def test_perfil_suma_uno_y_bloques(self):
        s = senales_hogar("Z", lecturas("noche"))
        self.assertAlmostEqual(sum(s.perfil), 1.0, places=9)
        self.assertAlmostEqual(sum(s.bloques.values()), 1.0, places=9)
        self.assertGreater(s.bloques["noche_18_24"], 0.6)
        self.assertEqual(s.dias_completos, 60)

    def test_carga_base_y_fraccion(self):
        s = senales_hogar("Z", lecturas("base"))
        self.assertAlmostEqual(s.carga_base_kwh_h, 0.8, delta=0.05)
        self.assertGreater(s.fraccion_base, 0.85)
        self.assertLessEqual(s.fraccion_base, 1.0)

    def test_corrida_de_ceros_se_excluye(self):
        s = senales_hogar("Z", lecturas("noche", ceros=(24 * 10, 24 * 10 + 30)))  # 30 h en cero
        self.assertEqual(s.horas_excluidas_corrida_cero, 30)
        self.assertEqual(s.dias_completos, 58)  # dos días quedan incompletos
        corto = senales_hogar("Z", lecturas("noche", ceros=(24 * 10, 24 * 10 + 5)))  # 5 h: se conserva
        self.assertEqual(corto.horas_excluidas_corrida_cero, 0)

    def test_laborable_y_fin_de_semana(self):
        s = senales_hogar("Z", lecturas("manana"))
        self.assertIsNotNone(s.perfil_laborable)
        self.assertIsNotNone(s.perfil_fin_semana)

    def test_pocos_dias_no_apto(self):
        self.assertFalse(senales_hogar("Z", lecturas("noche", dias=10)).apto_segmentacion)

    def test_duplicados_se_descartan_y_cuentan(self):
        base = lecturas("noche", dias=40)
        con_dup = base + [(base[5][0], 99.0, 0.0), (base[30][0], 99.0, 0.0)]  # misma hora, otro valor
        s = senales_hogar("Z", con_dup)
        self.assertEqual(s.lecturas_duplicadas, 2)
        self.assertEqual(s.horas_validas, 40 * 24)
        self.assertAlmostEqual(s.consumo_diario_kwh, senales_hogar("Z", base).consumo_diario_kwh)

    def test_sin_dias_completos_y_none(self):
        incompleto = [(m, None if m.hour == 3 else c, i) for m, c, i in lecturas("noche", dias=40)]
        s = senales_hogar("Z", incompleto)
        self.assertEqual(s.dias_completos, 0)
        self.assertIsNone(s.consumo_diario_kwh)
        self.assertFalse(s.apto_segmentacion)
        self.assertEqual(senales_hogar("Z", []).dias_completos, 0)

    def test_exclusion_desactivable_para_sensibilidad(self):
        datos = lecturas("noche", ceros=(24 * 10, 24 * 10 + 30))
        s = senales_hogar("Z", datos, ParametrosC1(horas_corrida_cero=0))
        self.assertEqual(s.horas_excluidas_corrida_cero, 0)
        self.assertEqual(s.dias_completos, 60)

    def test_autogeneracion(self):
        datos = [(m, c, 0.5 if 10 <= m.hour < 14 else 0.0) for m, c, _ in lecturas("manana", dias=40)]
        s = senales_hogar("Z", datos)
        self.assertAlmostEqual(s.fraccion_horas_inyeccion, 4 / 24)
        self.assertGreater(s.razon_inyeccion_consumo, 0)


class TestSegmentacion(unittest.TestCase):
    def test_recupera_tres_grupos_y_nombra(self):
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        r = analizar(datos, P_RAPIDO)
        e = r["segmentacion"].elegido
        self.assertIsNotNone(e)
        self.assertEqual(e.k, 3)
        verdad = [0] * 5 + [1] * 5 + [2] * 5  # orden de los hogares Z00…Z14
        self.assertAlmostEqual(ari(verdad, e.etiquetas), 1.0)
        textos = " | ".join(r["nombres"].values())
        self.assertIn("noche", textos)
        self.assertIn("Carga base alta", textos)

    def test_determinista(self):
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        a = analizar(datos, P_RAPIDO)["segmentacion"].elegido.etiquetas
        b = analizar(datos, P_RAPIDO)["segmentacion"].elegido.etiquetas
        self.assertEqual(a, b)

    def test_puntos_identicos_no_anuncian_k_falso(self):
        """Con solo 2 perfiles distintos, ningún candidato puede anunciar k > 2 con grupos vacíos."""
        from c1.segmentacion import segmentar
        puntos = [[0.0, 0.0]] * 6 + [[1.0, 1.0]] * 6
        seg = segmentar(puntos, P_RAPIDO)
        for c in seg.candidatos:
            self.assertEqual(len(set(c.etiquetas)), c.k)
        self.assertEqual(seg.elegido.k, 2)

    def test_pocos_hogares_no_segmenta(self):
        r = analizar(hogares({"noche": 3, "manana": 2}), P_RAPIDO)
        self.assertIsNone(r["segmentacion"].elegido)


class TestPrivacidad(unittest.TestCase):
    def test_segmento_pequeno_se_suprime_y_sin_identificadores(self):
        datos = hogares({"noche": 5, "manana": 5, "base": 4})
        r = analizar(datos, P_RAPIDO)
        texto, supresiones = render(r, {"Prueba": "sintética"})
        for h in datos:
            self.assertNotIn(h, texto)
        if r["segmentacion"].elegido and min(r["segmentacion"].elegido.tamanos) < 5:
            self.assertIn("suprimido (<5 hogares)", texto)
            self.assertTrue(any(s.startswith("segmento_") for s in supresiones))

    def test_supresion_complementaria_de_la_particion(self):
        """Tamaños 5, 5 y 4 con total visible: mostrar los dos de 5 revelaría el 4 por resta."""
        from c1.reporte_c1 import segmentos_suprimidos
        etiquetas = [0] * 5 + [1] * 5 + [2] * 4
        ocultos = segmentos_suprimidos(etiquetas, 14)
        self.assertIn(2, ocultos)
        self.assertGreaterEqual(sum(etiquetas.count(g) for g in ocultos), 5)  # la suma deducible no es < 5
        self.assertEqual(segmentos_suprimidos([0] * 7 + [1] * 8, 15), set())  # sin grupos pequeños
        for etq, total in (([0] * 18 + [1] * 4, 22), ([0] * 10 + [1] * 8 + [2] * 3 + [3], 22)):
            ocultos = segmentos_suprimidos(etq, total)
            suma = sum(etq.count(g) for g in ocultos)
            self.assertTrue(suma == 0 or suma >= 5, (etq, ocultos))

    def test_tabla_de_k_sin_indicador_de_grupos_pequenos(self):
        r = analizar(hogares({"noche": 5, "manana": 5, "base": 4}), P_RAPIDO)
        texto, _ = render(r, {})
        self.assertNotIn("≥ 5 hogares? |", texto)

    def test_sensibilidad_suprimida_si_pocos_hogares_afectados(self):
        from dataclasses import replace
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        datos["Z00"] = lecturas("noche", semilla=0, ceros=(240, 300))  # un solo hogar con corrida de cero
        r = analizar(datos, P_RAPIDO)
        sens = analizar(datos, replace(P_RAPIDO, horas_corrida_cero=0))
        texto, _ = render(r, {}, sens)
        self.assertIn("## 5. Sensibilidad", texto)
        self.assertIn("Comparación suprimido", texto)
        self.assertNotIn("| Consumo diario medio (kWh/día) |", texto)

    def test_sensibilidad_visible_con_cinco_afectados(self):
        from dataclasses import replace
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        for i in range(5):
            datos[f"Z{i:02d}"] = lecturas("noche", semilla=i, ceros=(240, 300))
        texto, _ = render(analizar(datos, P_RAPIDO), {},
                          analizar(datos, replace(P_RAPIDO, horas_corrida_cero=0)))
        self.assertIn("| Consumo diario medio (kWh/día) |", texto)
        for h in datos:
            self.assertNotIn(h, texto)

    def test_sensibilidad_suprimida_si_cambia_la_aptitud_de_pocos_hogares(self):
        """Seis afectados (pasa el control), pero uno solo cambia de apto a no apto: se suprime."""
        from dataclasses import replace
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        for i in range(5):
            datos[f"Z{i:02d}"] = lecturas("noche", semilla=i, ceros=(240, 300))
        datos["Z05"] = lecturas("manana", semilla=5, ceros=(0, 24 * 35))  # con exclusión: < 30 días completos
        r = analizar(datos, P_RAPIDO)
        sens = analizar(datos, replace(P_RAPIDO, horas_corrida_cero=0))
        aptos = lambda x: {s.hogar for s in x["senales"] if s.apto_segmentacion}
        self.assertEqual(len(aptos(r) ^ aptos(sens)), 1)
        texto, _ = render(r, {}, sens)
        self.assertIn("cambia la aptitud de menos de 5 hogares", texto)
        self.assertNotIn("| Consumo diario medio (kWh/día) |", texto)

    def test_sensibilidad_suprimida_si_el_complemento_de_los_que_cambian_es_pequeno(self):
        """Caso inverso: cambia la aptitud de casi todos y quedan 1 a 4 sin cambiar."""
        from c1.reporte_c1 import _sensibilidad
        from types import SimpleNamespace as NS
        def res(aptos_ids, todos):
            senales = [NS(hogar=h, apto_segmentacion=h in aptos_ids, horas_excluidas_corrida_cero=1,
                          consumo_diario_kwh=1.0, fraccion_base=0.3, cv_diario=0.2, cv_mensual=0.1,
                          bloques={b: 0.25 for b in ("madrugada_0_6", "manana_6_12", "tarde_12_18", "noche_18_24")})
                       for h in todos]
            return {"senales": senales, "segmentacion": NS(elegido=None)}
        todos = [f"Z{i:02d}" for i in range(15)]
        r = res(set(todos[:2]), todos)  # con exclusión: 2 aptos
        s = res(set(todos[2:]) | set(), todos)  # sin exclusión: 13 aptos; cambian 15 → complemento 0
        texto = " ".join(_sensibilidad(r, s))
        # Complemento 0: no hay grupo pequeño que proteger; el lado con 2 aptos no muestra medias («—»).
        self.assertIn("| Consumo diario medio (kWh/día) | — |", texto)
        r2, s2 = res(set(todos[:12]), todos), res(set(todos[:1]), todos)  # cambian 11 de 15 → complemento 4
        texto2 = " ".join(_sensibilidad(r2, s2))
        self.assertIn("suprimido", texto2)

    def test_segmento_por_reglas(self):
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        r = analizar(datos, P_RAPIDO)
        etq, nombres = r["reglas"]
        self.assertEqual(len(etq), 15)
        self.assertTrue(set(etq) <= set(nombres))
        texto, _ = render(r, {})
        self.assertIn("4b. Segmento energético por reglas", texto)
        for h in datos:
            self.assertNotIn(h, texto)

    def test_reglas_con_empates_y_faltantes(self):
        from types import SimpleNamespace as NS
        from c1.segmentacion import segmentos_reglas
        iguales = [NS(fraccion_base=0.3, bloques={"noche_18_24": 0.3}) for _ in range(10)]
        etq, nombres = segmentos_reglas(iguales)
        self.assertEqual(set(etq), {0})  # empates: todos en el cuadrante «alto · alto»
        self.assertEqual(nombres[0], "Base alta · Noche alta")
        self.assertEqual(segmentos_reglas([NS(fraccion_base=None, bloques={})]), ([], {}))

    def test_ejecucion_completa_con_zip_sintetico(self):
        from tests.fabrica import paquete_valido, preparar
        datos = hogares({"noche": 5, "manana": 5, "base": 5})
        p = paquete_valido()
        p["consumos.csv"] = [[h, m.strftime("%Y-%m-%d %H:%M:%S"), f"{c:.4f}", "0", "0.01", "0", "0", "0",
                              "1.5", "0", "0", "120.1", "0", "0"] for h, filas in datos.items() for m, c, _ in filas]
        with tempfile.TemporaryDirectory() as tmp:
            rutas, _, sha = preparar(Path(tmp), p)
            r = ejecutar_c1(rutas, True, sha, marca="prueba", p=P_RAPIDO, raiz_salidas=Path(tmp) / "c1")
            texto = r["reporte"].read_text(encoding="utf-8")
            self.assertEqual(r["k_elegido"], 3)
            for h in datos:
                self.assertNotIn(h, texto)
            self.assertTrue((r["dir_protegido"] / "senales_por_hogar.csv").is_file())
            self.assertIn("salidas_protegidas", str(r["dir_protegido"]))

    def test_sin_confirmacion_no_se_ejecuta(self):
        from etl.carga import ErrorETL
        from tests.fabrica import paquete_valido, preparar
        with tempfile.TemporaryDirectory() as tmp:
            rutas, _, sha = preparar(Path(tmp), paquete_valido())
            with self.assertRaises(ErrorETL):
                ejecutar_c1(rutas, False, sha, raiz_salidas=Path(tmp) / "c1")


if __name__ == "__main__":
    unittest.main()
