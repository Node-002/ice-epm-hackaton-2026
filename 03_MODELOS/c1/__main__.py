"""Uso (desde 03_MODELOS):

    python -m c1 --confirmo-ejecucion-local

Ejecuta C1 en local sobre los datos del reto (D-010, D-016). Solo imprime rutas y el k elegido;
el detalle por hogar queda en `c1/salidas_protegidas/` (protegido, no divulgable).
"""
import argparse
import sys

from . import _ETL  # noqa: F401  (añade el ETL al path)
from etl.carga import ErrorETL
from etl.config import Rutas

from .ejecutar import ejecutar_c1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m c1", description="C1 — perfiles y segmentación")
    parser.add_argument("--confirmo-ejecucion-local", action="store_true",
                        help="Confirma que la ejecución es local y autorizada por el usuario (D-010, D-016).")
    args = parser.parse_args(argv)
    try:
        r = ejecutar_c1(Rutas.por_defecto(), confirmado=args.confirmo_ejecucion_local)
    except ErrorETL as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(f"k elegido: {r['k_elegido'] or 'ninguno (sin segmentación estable)'}")
    print(f"Supresiones: {len(r['supresiones'])}")
    print(f"Reporte agregado: {r['reporte']}")
    print(f"Detalle por hogar (protegido, solo local): {r['dir_protegido']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
