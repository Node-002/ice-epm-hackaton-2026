"""Pruebas de extremo a extremo de la auditoría con paquetes SINTÉTICOS (caso normal y problemáticos)."""
import hashlib
import re
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from etl.auditoria import _calcular, _cargar, ejecutar_auditoria
from etl.carga import ErrorETL
from etl.config import ESQUEMA, Rutas
from tests.fabrica import CONCEPTOS, fila_consumo, hallazgo, paquete_valido, preparar


class BaseAuditoria(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.n = 0

    def tearDown(self):
        self._tmp.cleanup()

    def correr(self, paquete, encabezados=None, marca="prueba"):
        self.n += 1
        carpeta = self.tmp / f"caso{self.n}"
        carpeta.mkdir()
        rutas, params, sha = preparar(carpeta, paquete, encabezados)
        self.rutas = rutas
        return ejecutar_auditoria(rutas, confirmado=True, parametros=params, sha_esperado=sha, marca=marca)

    def calcular(self, paquete, encabezados=None):
        """Capa INTERNA (sin supresión, sin identificadores): verifica la lógica de cálculo."""
        self.n += 1
        carpeta = self.tmp / f"caso{self.n}"
        carpeta.mkdir()
        rutas, params, sha = preparar(carpeta, paquete, encabezados)
        _, _, tablas = _cargar(rutas, sha)
        return {"hallazgos": _calcular(tablas, params)[0]}


class TestCasoNormal(BaseAuditoria):
    def test_paquete_coherente_no_produce_advertencias(self):
        r = self.calcular(paquete_valido())
        problemas = [(h.id, h.tabla, h.estado) for h in r["hallazgos"] if h.estado != "OK"]
        self.assertEqual(problemas, [])
        self.assertEqual(hallazgo(r, "Q11", "facturas.csv").resultado["suma_de_conceptos_coincide"], 4)
        self.assertEqual(hallazgo(r, "R03", "varias").resultado["mora_con_una_factura"], 1)
        self.assertEqual(hallazgo(r, "Q06", "consumos.csv").resultado["horas_faltantes_total"], 0)

    def test_no_modifica_el_zip_y_escribe_salidas(self):
        r = self.correr(paquete_valido())
        sha_antes = hashlib.sha256(self.rutas.zip_original.read_bytes()).hexdigest()
        self.assertEqual(r["meta"]["sha256_zip_verificado"], sha_antes)
        self.assertTrue((r["dir_ejecucion"] / "REPORTE_CALIDAD_DATOS.md").is_file())
        self.assertTrue((r["dir_ejecucion"] / "resumen_agregado.json").is_file())
        self.assertTrue(self.rutas.reporte_agregado.is_file())
        self.assertEqual(sorted(p.name for p in r["dir_normalizados"].iterdir()), sorted(ESQUEMA))

    def test_reporte_sin_identificadores_fechas_ni_detalle_individual(self):
        r = self.correr(paquete_valido())
        texto = self.rutas.reporte_agregado.read_text(encoding="utf-8")
        for ident in ("H01", "H02", "C01", "C02", "F0001", "F0004"):
            self.assertNotIn(ident, texto)
        fechas = set(re.findall(r"\d{4}-\d{2}-\d{2}", texto))
        self.assertLessEqual(fechas, {"2025-04-01", "2026-09-30", "2026-09-14"})
        self.assertFalse((r["dir_ejecucion"] / "detalle").exists())
        self.assertNotIn("min=", texto)
        self.assertNotIn("max=", texto)

    def test_con_dos_hogares_se_suprimen_las_metricas_de_hogares(self):
        r = self.correr(paquete_valido())
        texto = self.rutas.reporte_agregado.read_text(encoding="utf-8")
        self.assertIn("hogares_con_lecturas: suprimido (<5 hogares)", texto)
        self.assertIn(("Q06", "consumos.csv", "hogares_con_lecturas"), r["supresiones"])

    def test_con_cinco_hogares_se_muestra_y_anomalia_de_uno_se_suprime(self):
        p = paquete_valido()
        inicio = datetime(2025, 4, 1)
        for h in ("H03", "H04", "H05"):
            p["consumos.csv"] += [fila_consumo(h, inicio + timedelta(hours=k), 0.2 + 0.01 * (k % 24))
                                  for k in range(48)]
            p["cuentas.csv"].append([h.replace("H", "C"), "Natural", h])
        p["consumos.csv"][1][2] = "-0.500"
        r = self.correr(p)
        texto = self.rutas.reporte_agregado.read_text(encoding="utf-8")
        self.assertIn("hogares_con_lecturas: 5", texto)
        self.assertIn("cons: negativos: suprimido (<5 hogares)", texto)
        self.assertIn("cons: lecturas: 240", texto)

    def test_supresion_complementaria_de_ceros(self):
        """Si solo un hogar tiene valores ≠ 0, el conteo de ceros revelaría su dato por diferencia."""
        p = paquete_valido()
        inicio = datetime(2025, 4, 1)
        for h in ("H03", "H04", "H05"):
            p["consumos.csv"] += [fila_consumo(h, inicio + timedelta(hours=k), 0.2 + 0.01 * (k % 24))
                                  for k in range(48)]
            p["cuentas.csv"].append([h.replace("H", "C"), "Natural", h])
        p["consumos.csv"][0][3] = "0.700"  # inyección en un solo hogar
        r = self.correr(p)
        texto = self.rutas.reporte_agregado.read_text(encoding="utf-8")
        self.assertIn("injec: ceros: suprimido (<5 hogares)", texto)
        self.assertIn(("Q08", "consumos.csv", "injec: ceros"), r["supresiones"])

    def test_una_segunda_ejecucion_no_sobrescribe_la_primera(self):
        p = paquete_valido()
        self.n += 1
        carpeta = self.tmp / "doble"
        carpeta.mkdir()
        rutas, params, sha = preparar(carpeta, p)
        a = ejecutar_auditoria(rutas, True, params, sha, marca="igual")
        b = ejecutar_auditoria(rutas, True, params, sha, marca="igual")
        self.assertNotEqual(a["dir_ejecucion"], b["dir_ejecucion"])
        self.assertNotEqual(a["dir_normalizados"], b["dir_normalizados"])

    def test_sin_confirmacion_no_se_ejecuta(self):
        rutas, params, sha = preparar(self.tmp, paquete_valido())
        with self.assertRaises(ErrorETL) as ctx:
            ejecutar_auditoria(rutas, confirmado=False, parametros=params, sha_esperado=sha)
        self.assertIn("DP-09", str(ctx.exception))
        self.assertFalse(rutas.dir_crudos.exists())

    def test_rutas_por_defecto_apuntan_al_proyecto(self):
        r = Rutas.por_defecto()
        self.assertEqual(r.zip_original.name, "datos-reto.zip")
        self.assertEqual(r.dir_crudos.parent.name, "02_DATOS_EXTRAIDOS")


class TestCasosProblematicos(BaseAuditoria):
    def test_duplicado_exacto(self):
        p = paquete_valido()
        p["consumos.csv"].append(list(p["consumos.csv"][0]))
        r = self.calcular(p)
        self.assertEqual(hallazgo(r, "Q04", "consumos.csv").resultado["filas_duplicadas_extra"], 1)

    def test_duplicado_parcial_de_clave(self):
        p = paquete_valido()
        fila = list(p["consumos.csv"][0])
        fila[2] = "9.999"
        p["consumos.csv"].append(fila)
        r = self.calcular(p)
        res = hallazgo(r, "Q05", "consumos.csv").resultado
        self.assertEqual((res["id_service + date: claves_repetidas"],
                          res["id_service + date: con_valores_distintos"]), (1, 1))

    def test_horas_faltantes_y_dia_incompleto(self):
        p = paquete_valido()
        quitar = {f"2025-04-01 0{h}:00:00" for h in (5, 6, 7)}
        p["consumos.csv"] = [f for f in p["consumos.csv"] if not (f[0] == "H02" and f[1] in quitar)]
        h = hallazgo(self.calcular(p), "Q06", "consumos.csv")
        self.assertEqual((h.resultado["horas_faltantes_total"], h.resultado["hogares_con_huecos"],
                          h.resultado["dias_incompletos_total"], h.requiere_decision), (3, 1, 1, True))

    def test_minuto_distinto_de_cero(self):
        p = paquete_valido()
        p["consumos.csv"][0][1] = "2025-04-01 00:30:00"
        h = hallazgo(self.calcular(p), "Q06", "consumos.csv")
        self.assertEqual(h.resultado["lecturas_con_minuto_o_segundo_no_cero"], 1)

    def test_negativo_y_voltaje_fuera_de_rango(self):
        p = paquete_valido()
        p["consumos.csv"][1][2] = "-0.500"
        p["consumos.csv"][2][11] = "500"
        h = hallazgo(self.calcular(p), "Q08", "consumos.csv")
        self.assertEqual(h.estado, "ADVERTENCIA")
        self.assertEqual((h.resultado["cons: negativos"], h.resultado["va: voltaje_fuera_de_rango"]), (1, 1))

    def test_corrida_de_valores_constantes(self):
        p = paquete_valido()
        for k in range(30):
            p["consumos.csv"][k][2] = "0.300"
        h = hallazgo(self.calcular(p), "Q09", "consumos.csv")
        self.assertEqual((h.resultado["corridas"], h.resultado["horas_en_corridas"]), (1, 30))

    def test_columna_faltante_no_detiene_las_demas_tablas(self):
        p = paquete_valido()
        p["consumos.csv"] = [f[:2] + f[3:] for f in p["consumos.csv"]]
        encabezado = [c for c in ESQUEMA["consumos.csv"] if c != "cons"]
        r = self.calcular(p, encabezados={"consumos.csv": encabezado})
        self.assertEqual(hallazgo(r, "Q02", "consumos.csv").estado, "ERROR")
        self.assertEqual(hallazgo(r, "Q06", "consumos.csv").estado, "NO_EJECUTABLE")
        self.assertEqual(hallazgo(r, "Q10", "facturas.csv").estado, "OK")

    def test_archivo_ausente(self):
        p = paquete_valido()
        del p["dias_mora.csv"]
        r = self.calcular(p)
        self.assertEqual(hallazgo(r, "Q00", "dias_mora.csv").estado, "NO_EJECUTABLE")
        self.assertEqual(hallazgo(r, "R03", "varias").estado, "NO_EJECUTABLE")

    def test_hogar_huerfano(self):
        p = paquete_valido()
        p["consumos.csv"].append(fila_consumo("H99", datetime(2025, 4, 1), 0.2))
        h = hallazgo(self.calcular(p), "R01", "varias")
        self.assertEqual(h.resultado["consumos.csv: hogares_huerfanos"], 1)

    def test_mora_con_varias_facturas_posibles(self):
        p = paquete_valido()
        p["facturas.csv"].append(["H02", "C02", "2026-08-02", "2026-08-20", "", "Pendiente", "85000",
                                  CONCEPTOS, "[]"])
        r = self.calcular(p)
        h = hallazgo(r, "R03", "varias")
        self.assertEqual(h.resultado["mora_con_varias_facturas_posibles"], 1)
        self.assertTrue(h.requiere_decision)
        self.assertEqual(hallazgo(r, "R04", "varias").resultado["hogares_con_diferencia"], 1)

    def test_conceptos_ilegibles_y_suma_que_no_cuadra(self):
        p = paquete_valido()
        p["facturas.csv"][0][7] = "[{'concept': "
        p["facturas.csv"][1][6] = "90000"
        r = self.calcular(p)
        q11 = hallazgo(r, "Q11", "facturas.csv").resultado
        self.assertEqual((q11["conceptos_no_interpretables"], q11["suma_de_conceptos_no_coincide"]), (1, 1))
        self.assertEqual(hallazgo(r, "Q03", "facturas.csv").resultado["concepts: no_interpretables"], 1)

    def test_pagada_sin_fecha_y_mora_que_no_cuadra(self):
        p = paquete_valido()
        p["facturas.csv"][0][4] = ""
        p["dias_mora.csv"][0][2] = "30"
        r = self.calcular(p)
        self.assertEqual(hallazgo(r, "Q10", "facturas.csv").resultado["pagada_sin_fecha_de_pago"], 1)
        self.assertEqual(hallazgo(r, "Q12", "dias_mora.csv").resultado["dias_no_cuadran_con_el_corte"], 1)

    def test_lectura_fuera_del_periodo(self):
        p = paquete_valido()
        p["consumos.csv"].append(fila_consumo("H01", datetime(2024, 12, 31), 0.2))
        h = hallazgo(self.calcular(p), "Q07", "varias")
        self.assertEqual(h.resultado["consumos_fuera_del_periodo_DIC"], 1)


if __name__ == "__main__":
    unittest.main()
