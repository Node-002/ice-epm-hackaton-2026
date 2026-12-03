"""Uso (desde 01_DATOS_Y_AUDITORIA):

    python -m etl auditar --confirmo-ejecucion-local

Solo imprime estados agregados y rutas. Los datos normalizados (protegidos, con registros por hogar)
quedan solo en local y no son una salida divulgable (D-010).
"""
import argparse
import sys

from .auditoria import ejecutar_auditoria
from .carga import ErrorETL
from .config import Rutas


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m etl", description="ETL preliminar ICE EPM")
    sub = parser.add_subparsers(dest="comando", required=True)
    aud = sub.add_parser("auditar", help="Auditoría de calidad sobre los datos del reto (local)")
    aud.add_argument("--confirmo-ejecucion-local", action="store_true",
                     help="Confirma que la ejecución es local y autorizada por el usuario (D-006).")
    val = sub.add_parser("validar-d011", help="Validación de integridad de D-011 (facturas, relación, cuentas)")
    val.add_argument("--confirmo-ejecucion-local", action="store_true")
    args = parser.parse_args(argv)
    if args.comando == "validar-d011":
        from .validacion_d011 import ejecutar_validacion
        try:
            r = ejecutar_validacion(Rutas.por_defecto(), confirmado=args.confirmo_ejecucion_local)
        except ErrorETL as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 2
        for h in r["hallazgos"]:
            print(f"{h.id:4} {h.tabla:16} {h.estado}")
        print(f"Supresiones aplicadas: {len(r['supresiones'])}")
        print(f"Reporte agregado: {r['reporte']}")
        return 0
    try:
        r = ejecutar_auditoria(Rutas.por_defecto(), confirmado=args.confirmo_ejecucion_local)
    except ErrorETL as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(f"Ejecución: {r['meta']['ejecucion']}")
    for h in r["hallazgos"]:
        print(f"{h.id:4} {h.tabla:16} {h.estado}")
    print(f"Supresiones aplicadas: {len(r['supresiones'])}")
    print(f"Reporte agregado: {r['dir_ejecucion'] / 'REPORTE_CALIDAD_DATOS.md'}")
    print(f"Datos normalizados (solo local): {r['dir_normalizados']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
