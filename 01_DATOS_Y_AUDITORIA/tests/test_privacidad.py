"""Pruebas de privacidad de los hallazgos AUD-001 y AUD-002 (solo datos SINTÉTICOS).

AUD-001: la interfaz pública no entrega identificadores ni conjuntos de hogares, y la capa interna
         tampoco los conserva en los objetos que devuelve.
AUD-002: todo resultado originado en menos de cinco hogares se suprime, también los ceros, y la
         supresión complementaria impide reconstruir un valor suprimido por diferencia.
"""
import dataclasses
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import MappingProxyType

from etl.auditoria import _calcular as calcular_auditoria, _cargar, ejecutar_auditoria
from etl.calidad import Hallazgo, Metricas, _hallazgo
from etl.carga import extraer_zip, leer_csv
from etl.reporte import SUPRIMIDO, ResultadoAgregado, aplicar_controles, publicar
from etl.validacion_d011 import TABLAS, _calcular as calcular_d011, ejecutar_validacion, validar
from tests.fabrica import fila_consumo, paquete_valido, preparar

IDENTIFICADORES = {"H01", "H02", "H03", "H04", "H05", "H06", "C01", "C02", "C03", "C04", "C05", "C06",
                   "F0001", "F0002", "F0003", "F0004"}


def recorrer(obj, ruta="resultado"):
    """Recorre recursivamente un resultado y devuelve [(ruta, problema)]: identificadores o conjuntos."""
    problemas = []
    if isinstance(obj, (set, frozenset)):
        problemas.append((ruta, "conjunto"))
        obj = list(obj)
    if isinstance(obj, str):
        if any(i in obj for i in IDENTIFICADORES):
            problemas.append((ruta, "identificador"))
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            problemas += recorrer(getattr(obj, f.name), f"{ruta}.{f.name}")
    elif isinstance(obj, (dict, MappingProxyType)):
        for k, v in obj.items():
            problemas += recorrer(k, f"{ruta}[clave]") + recorrer(v, f"{ruta}[{k}]")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            problemas += recorrer(v, f"{ruta}[{i}]")
    return problemas


def paquete_seis_hogares():
    p = paquete_valido()
    inicio = datetime(2025, 4, 1)
    for k, h in enumerate(("H03", "H04", "H05", "H06")):
        p["consumos.csv"] += [fila_consumo(h, inicio + timedelta(hours=j), 0.2) for j in range(48)]
        p["cuentas.csv"].append([f"C0{k + 3}", "Natural", h])
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def preparar(self, p):
        return preparar(Path(tempfile.mkdtemp(dir=self.tmp)), p)


class TestAUD001InterfazSinIdentificadores(Base):
    def test_ejecutar_auditoria_no_expone_identificadores_ni_conjuntos(self):
        for paquete in (paquete_valido(), paquete_seis_hogares()):
            rutas, params, sha = self.preparar(paquete)
            r = ejecutar_auditoria(rutas, True, params, sha, marca="api")
            publico = {k: v for k, v in r.items() if k not in ("dir_ejecucion", "dir_normalizados")}
            self.assertEqual(recorrer(publico), [])
            self.assertTrue(all(isinstance(h, ResultadoAgregado) for h in r["hallazgos"]))
            for h in r["hallazgos"]:
                for atributo in ("hogares", "complementos", "n_hogares", "n_base", "n_complemento"):
                    self.assertFalse(hasattr(h, atributo), atributo)

    def test_validacion_d011_no_expone_identificadores(self):
        p = paquete_valido()
        p["fecha_pago.csv"] = [f for f in p["fecha_pago.csv"] if f[0] != "F0002"]
        rutas, _, sha = self.preparar(p)
        r = ejecutar_validacion(rutas, True, sha)
        self.assertEqual(recorrer({"h": r["hallazgos"], "s": r["supresiones"]}), [])
        extraidos = {x.name: x for x in extraer_zip(rutas.zip_original, self.tmp / "otra_extraccion")}
        from etl.auditoria import _asignar_hogares
        tablas = {n: leer_csv(extraidos[n]) for n in TABLAS}
        _asignar_hogares(tablas)
        resultados, supresiones = validar(tablas)  # llamada directa a la función pública
        self.assertEqual(recorrer({"h": resultados, "s": supresiones}), [])
        self.assertEqual(recorrer(calcular_d011(tablas)), [])  # capa interna: tampoco guarda identificadores

    def test_capa_interna_de_calidad_no_conserva_identificadores(self):
        p = paquete_valido()
        p["consumos.csv"][1][2] = "-0.500"
        p["consumos.csv"].append(fila_consumo("H99", datetime(2025, 4, 1), 0.2))  # huérfano
        rutas, params, sha = self.preparar(p)
        _, _, tablas = _cargar(rutas, sha)
        hallazgos = calcular_auditoria(tablas, params)[0]
        self.assertTrue(all(isinstance(h, Hallazgo) for h in hallazgos))
        IDENTIFICADORES.add("H99")
        try:
            self.assertEqual(recorrer(hallazgos), [])
        finally:
            IDENTIFICADORES.discard("H99")

    def test_resultado_publico_es_de_solo_lectura(self):
        h = _hallazgo("T1", "t", "prueba", self._metricas(6, 6), False, "", "")
        r = publicar([h])[0][0]
        with self.assertRaises(TypeError):
            r.resultado["x"] = 1
        with self.assertRaises(dataclasses.FrozenInstanceError):
            r.estado = "OK"

    @staticmethod
    def _metricas(n, base):
        m = Metricas(base={f"S{i}" for i in range(base)})
        m.poner("x", n, {f"S{i}" for i in range(n)})
        return m


def visible(n_origen, valor, base, complemento=None):
    """Aplica los controles a una métrica sintética construida con Metricas."""
    m = Metricas(base=None if base is None else {f"S{i}" for i in range(base)})
    m.poner("x", valor, {f"S{i}" for i in range(n_origen)})
    if complemento is not None:
        m.complemento("x", {f"T{i}" for i in range(complemento)})
    return aplicar_controles([_hallazgo("T", "t", "prueba", m, False, "", "")])[0][0]["x"]


class TestAUD002Supresion(Base):
    def test_grupo_pequeno_positivo_negativo_y_cero_se_suprimen(self):
        self.assertEqual(visible(3, 3, base=20), SUPRIMIDO)   # positivo, 3 hogares
        self.assertEqual(visible(2, -2, base=20), SUPRIMIDO)  # negativo, 2 hogares
        self.assertEqual(visible(0, 0, base=3), SUPRIMIDO)    # cero de un grupo de 3 hogares
        self.assertEqual(visible(0, 0.0, base=4), SUPRIMIDO)  # cero flotante, 4 hogares
        self.assertEqual(visible(0, 0, base=None), SUPRIMIDO)  # cero sin base conocida: se suprime

    def test_cero_sin_atribucion_no_se_muestra(self):
        m = Metricas()
        m.poner("x", 0, set())
        self.assertEqual(aplicar_controles([_hallazgo("T", "t", "p", m, False, "", "")])[0][0]["x"], SUPRIMIDO)

    def test_grupos_de_cinco_o_mas_se_muestran(self):
        self.assertEqual(visible(6, 6, base=6), 6)
        self.assertEqual(visible(5, -7, base=5), -7)
        self.assertEqual(visible(0, 0, base=5), 0)  # cero sobre 5 hogares evaluados

    def test_complemento_pequeno_suprime_el_valor_grande(self):
        self.assertEqual(visible(5, 5, base=7), SUPRIMIDO)  # 7 − 5 = 2 hogares deducibles
        self.assertEqual(visible(6, 6, base=6, complemento=3), SUPRIMIDO)  # complemento explícito

    def test_no_se_reconstruye_un_valor_suprimido_por_diferencia(self):
        """Total visible y particiones: nunca queda una sola celda suprimida (total − visibles = celda)."""
        for tam_a in range(0, 13):
            base = {f"S{i}" for i in range(12)}
            a = {f"S{i}" for i in range(tam_a)}
            m = Metricas(base=base)
            m.poner("total", len(base), base)
            m.poner("A", len(a), a)
            m.poner("B", len(base - a), base - a)
            vis = aplicar_controles([_hallazgo("T", "t", "p", m, False, "", "")])[0][0]
            celdas = [vis["A"], vis["B"]]
            if vis["total"] != SUPRIMIDO:
                self.assertNotEqual(celdas.count(SUPRIMIDO), 1, (tam_a, vis))

    def test_reporte_real_suprime_ceros_de_menos_de_cinco_hogares(self):
        rutas, params, sha = self.preparar(paquete_valido())  # 2 hogares
        r = ejecutar_auditoria(rutas, True, params, sha, marca="ceros")
        texto = rutas.reporte_agregado.read_text(encoding="utf-8")
        self.assertIn("pagada_sin_fecha_de_pago: suprimido (<5 hogares)", texto)
        self.assertNotIn("pagada_sin_fecha_de_pago: 0", texto)
        q10 = next(h for h in r["hallazgos"] if h.id == "Q10")
        self.assertEqual(q10.resultado["pagada_sin_fecha_de_pago"], SUPRIMIDO)

    def test_reporte_con_seis_hogares_muestra_ceros_y_suprime_anomalia(self):
        p = paquete_seis_hogares()
        p["consumos.csv"][1][2] = "-0.500"
        rutas, params, sha = self.preparar(p)
        r = ejecutar_auditoria(rutas, True, params, sha, marca="seis")
        q08 = next(h for h in r["hallazgos"] if h.id == "Q08")
        self.assertEqual(q08.resultado["cons: negativos"], SUPRIMIDO)
        self.assertEqual(q08.resultado["va: negativos"], 0)  # cero sobre 6 hogares evaluados


if __name__ == "__main__":
    unittest.main()
