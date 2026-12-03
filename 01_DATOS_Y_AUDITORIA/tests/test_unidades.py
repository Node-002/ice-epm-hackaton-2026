"""Pruebas unitarias de interpretación de valores y carga segura (datos sintéticos)."""
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path

from etl.carga import ErrorEsquema, ErrorIntegridad, extraer_zip, leer_csv, verificar_zip
from etl.esquema import a_fecha_hora, a_lista, a_numero, exigir_columnas
from tests.fabrica import construir_zip, paquete_valido


class TestInterpretacion(unittest.TestCase):
    def test_numeros(self):
        self.assertEqual(a_numero("1.5"), (1.5, "ok"))
        self.assertEqual(a_numero("1,5"), (1.5, "ok"))
        self.assertEqual(a_numero(""), (None, "vacio"))
        self.assertEqual(a_numero("abc"), (None, "invalido"))

    def test_fechas(self):
        self.assertEqual(a_fecha_hora("2025-04-01 13:00:00"), (datetime(2025, 4, 1, 13), "ok"))
        self.assertEqual(a_fecha_hora("01/04/2025")[1], "invalido")

    def test_listas_python_json_e_invalidas(self):
        self.assertEqual(a_lista("[{'a': 1}]"), ([{"a": 1}], "ok"))
        self.assertEqual(a_lista('[{"a": null}]'), ([{"a": None}], "ok"))
        self.assertEqual(a_lista(""), ([], "vacio"))
        self.assertEqual(a_lista("[{'a': "), (None, "invalido"))
        self.assertEqual(a_lista("{'a': 1}"), (None, "invalido"))


class TestCargaSegura(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_huella_distinta_detiene_la_carga(self):
        ruta = construir_zip(self.tmp / "d.zip", paquete_valido())
        with self.assertRaises(ErrorIntegridad):
            verificar_zip(ruta, "0" * 64)

    def test_zip_inexistente(self):
        with self.assertRaises(ErrorIntegridad):
            verificar_zip(self.tmp / "no.zip", "0" * 64)

    def test_no_sobrescribe_un_archivo_distinto(self):
        ruta = construir_zip(self.tmp / "d.zip", paquete_valido())
        destino = self.tmp / "crudos"
        destino.mkdir()
        (destino / "cuentas.csv").write_text("otro contenido", encoding="utf-8")
        with self.assertRaises(ErrorIntegridad):
            extraer_zip(ruta, destino)
        self.assertEqual((destino / "cuentas.csv").read_text(encoding="utf-8"), "otro contenido")

    def test_extraer_dos_veces_el_mismo_contenido_es_seguro(self):
        ruta = construir_zip(self.tmp / "d.zip", paquete_valido())
        self.assertEqual(len(extraer_zip(ruta, self.tmp / "c")), 5)
        self.assertEqual(len(extraer_zip(ruta, self.tmp / "c")), 5)

    def test_rechaza_rutas_peligrosas_en_el_zip(self):
        ruta = self.tmp / "malo.zip"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("../fuera.csv", "a,b\n1,2\n")
        with self.assertRaises(ErrorIntegridad):
            extraer_zip(ruta, self.tmp / "c")

    def test_lee_bom_y_punto_y_coma(self):
        ruta = self.tmp / "x.csv"
        ruta.write_bytes("﻿id_bill;id_service\nF0001;H01\n\nF0002;H02;extra\n".encode("utf-8"))
        t = leer_csv(ruta)
        self.assertEqual(t.columnas, ["id_bill", "id_service"])
        self.assertEqual((t.delimitador, t.filas_mal_formadas, t.lineas_vacias, len(t.filas)), (";", 1, 1, 2))

    def test_columnas_faltantes_dan_error_comprensible(self):
        ruta = self.tmp / "x.csv"
        ruta.write_text("id_bill\nF0001\n", encoding="utf-8")
        with self.assertRaises(ErrorEsquema) as ctx:
            exigir_columnas(leer_csv(ruta), ["id_bill", "id_service"])
        self.assertIn("id_service", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
