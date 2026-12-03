"""Paquetes de datos SINTÉTICOS para las pruebas.

No contienen datos de EPM ni se derivan de ellos: siguen solo el esquema del diccionario.
"""
import csv
import hashlib
import io
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from etl.config import ESQUEMA, Parametros, Rutas

CONCEPTOS = ("[{'concept': 'Energía activa', 'quantity': 100, 'unit_value': 800, 'total': 80000, "
             "'asic_code': 'X1'}, {'concept': 'Alumbrado público', 'quantity': 1, 'unit_value': 5000, "
             "'total': 5000, 'asic_code': 'X1'}]")


def fila_consumo(hogar, momento, cons):
    return [hogar, momento.strftime("%Y-%m-%d %H:%M:%S"), f"{cons:.3f}", "0", "0.01", "0", "0", "0",
            "1.5", "0", "0", "120.1", "0", "0"]


def paquete_valido():
    """Dos hogares, 48 h de lecturas cada uno, cuatro facturas y un registro de mora coherentes."""
    inicio = datetime(2025, 4, 1)
    consumos = [fila_consumo(h, inicio + timedelta(hours=k), 0.2 + 0.01 * (k % 24))
                for h in ("H01", "H02") for k in range(48)]
    plataforma = "[{'date': '2025-06-12', 'method': 'pse', 'payment_Value': 85000}]"
    facturas = [
        ["H01", "C01", "2025-05-01", "2025-05-15", "2025-05-10", "Pagada", "85000", CONCEPTOS, "[]"],
        ["H01", "C01", "2025-06-01", "2025-06-15", "2025-06-12", "Pagada", "85000", CONCEPTOS, plataforma],
        ["H02", "C02", "2025-05-01", "2025-05-15", "2025-05-14", "Pagada", "85000", CONCEPTOS, "[]"],
        ["H02", "C02", "2026-08-01", "2026-08-20", "", "Pendiente", "85000", CONCEPTOS, "[]"],
    ]
    return {
        "consumos.csv": consumos,
        "facturas.csv": facturas,
        "dias_mora.csv": [["F0004", "2026-08-20", "25"]],  # 14-sep-2026 − 20-ago-2026 = 25 días
        "fecha_pago.csv": [["F0001", "H01"], ["F0002", "H01"], ["F0003", "H02"], ["F0004", "H02"]],
        "cuentas.csv": [["C01", "Natural", "H01"], ["C02", "Natural", "H02"]],
    }


def construir_zip(ruta_zip, paquete, encabezados=None, extras=None):
    encabezados = encabezados or {}
    with zipfile.ZipFile(ruta_zip, "w") as z:
        for nombre, filas in paquete.items():
            buffer = io.StringIO()
            w = csv.writer(buffer)
            w.writerow(encabezados.get(nombre, ESQUEMA[nombre]))
            w.writerows(filas)
            z.writestr(nombre, buffer.getvalue().encode("utf-8"))
        for nombre, contenido in (extras or {}).items():
            z.writestr(nombre, contenido)
    return ruta_zip


def preparar(tmp, paquete, encabezados=None):
    """Crea el ZIP sintético y devuelve (rutas, parámetros, sha) para ejecutar la auditoría."""
    tmp = Path(tmp)
    ruta_zip = construir_zip(tmp / "datos-sinteticos.zip", paquete, encabezados)
    rutas = Rutas(zip_original=ruta_zip, dir_crudos=tmp / "crudos", dir_normalizados=tmp / "normalizados",
                  dir_resultados=tmp / "resultados", reporte_agregado=tmp / "REPORTE_CALIDAD_DATOS.md")
    params = Parametros(filas_declaradas={n: len(f) for n, f in paquete.items()}, hogares_declarados=2,
                        fecha_corte=date(2026, 9, 14), periodo=(date(2025, 4, 1), date(2026, 9, 30)))
    return rutas, params, hashlib.sha256(ruta_zip.read_bytes()).hexdigest()


def hallazgo(resultado, id_, tabla):
    return next(h for h in resultado["hallazgos"] if h.id == id_ and h.tabla == tabla)
