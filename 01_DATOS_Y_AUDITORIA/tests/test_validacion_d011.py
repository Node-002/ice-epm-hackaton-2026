"""Pruebas de la validación D-011 con datos SINTÉTICOS."""
import tempfile
import unittest
from pathlib import Path

from etl.auditoria import _asignar_hogares
from etl.carga import ErrorETL, extraer_zip, leer_csv
from etl.validacion_d011 import TABLAS, _calcular, ejecutar_validacion
from tests.fabrica import paquete_valido, preparar


class TestValidacionD011(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _correr(self, p):
        rutas, _, sha = preparar(self.tmp, p)
        return ejecutar_validacion(rutas, True, sha), rutas

    def _calcular(self, p):
        """Capa INTERNA (sin supresión ni identificadores) para comprobar la lógica."""
        carpeta = Path(tempfile.mkdtemp(dir=self.tmp))
        rutas, _, _ = preparar(carpeta, p)
        extraidos = {r.name: r for r in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
        tablas = {n: leer_csv(extraidos[n]) for n in TABLAS}
        _asignar_hogares(tablas)
        return {h.id: h for h in _calcular(tablas)}

    def test_relacion_faltante_se_explica_y_no_se_asigna(self):
        p = paquete_valido()
        p["fecha_pago.csv"] = [f for f in p["fecha_pago.csv"] if f[0] != "F0002"]  # falta un código
        h = self._calcular(p)
        self.assertEqual(h["V1"].resultado["facturas_sin_hogar"], 0)
        self.assertEqual(h["V3"].resultado["diferencia_total"], 1)
        self.assertEqual(h["V4"].resultado["numeros_faltantes_en_la_secuencia"], 1)
        r, _ = self._correr(p)
        texto = r["reporte"].read_text(encoding="utf-8")
        for ident in ("H01", "H02", "F0002", "C01"):
            self.assertNotIn(ident, texto)
        self.assertIn("suprimido (<5 hogares)", texto)

    def test_no_hay_metricas_por_magnitud_de_diferencia(self):
        """El nombre de una métrica no debe revelar la diferencia de un hogar (p. ej. «hogares_con_3_…»)."""
        p = paquete_valido()
        p["fecha_pago.csv"] = [f for f in p["fecha_pago.csv"] if f[0] != "F0002"]
        h = self._calcular(p)
        self.assertFalse([k for k in h["V3"].resultado if "facturas_sin_relacion" in k])

    def test_supresion_complementaria_entre_categorias_de_hogares(self):
        """Con 6 hogares y 5 con diferencia, mostrar «5» revelaría el hogar restante."""
        from tests.fabrica import CONCEPTOS
        p = paquete_valido()
        for k, h in enumerate(("H03", "H04", "H05", "H06")):
            p["cuentas.csv"].append([f"C0{k + 3}", "Natural", h])
            p["facturas.csv"].append([h, f"C0{k + 3}", "2025-05-01", "2025-05-15", "2025-05-10", "Pagada",
                                      "85000", CONCEPTOS, "[]"])
        p["fecha_pago.csv"] = [f for f in p["fecha_pago.csv"] if f[0] != "F0002"]  # H01 pierde 1; H02 sin diferencia
        r, _ = self._correr(p)
        texto = r["reporte"].read_text(encoding="utf-8")
        self.assertIn("hogares_con_mas_facturas_que_relaciones: suprimido (<5 hogares)", texto)

    def test_id_bill_con_dos_hogares_es_ambiguo(self):
        p = paquete_valido()
        p["fecha_pago.csv"].append(["F0001", "H02"])
        v2 = self._calcular(p)["V2"]
        self.assertEqual(v2.resultado["id_bill_con_varios_hogares"], 1)
        self.assertEqual(v2.estado, "ADVERTENCIA")

    def test_sin_confirmacion_no_se_ejecuta(self):
        rutas, _, sha = preparar(self.tmp, paquete_valido())
        with self.assertRaises(ErrorETL):
            ejecutar_validacion(rutas, False, sha)


if __name__ == "__main__":
    unittest.main()
