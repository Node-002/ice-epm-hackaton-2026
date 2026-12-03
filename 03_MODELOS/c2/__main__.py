"""Uso (desde 03_MODELOS):  python -m c2 --confirmo-ejecucion-local"""
import argparse
import sys

from . import _ETL  # noqa: F401
from etl.carga import ErrorETL
from etl.config import Rutas

from .ejecutar import ejecutar_c2


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m c2", description="C2 — salud de pago")
    ap.add_argument("--confirmo-ejecucion-local", action="store_true")
    a = ap.parse_args(argv)
    try:
        r = ejecutar_c2(Rutas.por_defecto(), confirmado=a.confirmo_ejecucion_local)
    except ErrorETL as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(f"Modelo elegido: {r['elegido']}")
    print(f"Supresiones: {len(r['supresiones'])}")
    print(f"Reporte agregado: {r['reporte']}")
    print(f"Detalle por hogar (protegido, solo local): {r['dir_protegido']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
