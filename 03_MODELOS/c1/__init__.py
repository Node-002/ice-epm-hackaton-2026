"""C1 — Perfiles y segmentación del comportamiento energético (visión maestra, C1).

Solo usa la biblioteca estándar de Python. Reutiliza la carga segura del ETL
(`01_DATOS_Y_AUDITORIA/etl`). Los resultados por hogar son datos protegidos y solo se
escriben en local; lo divulgable es el reporte agregado con los controles de D-010 y D-012.
"""
import sys
from pathlib import Path

_ETL = Path(__file__).resolve().parents[2] / "01_DATOS_Y_AUDITORIA"
if str(_ETL) not in sys.path:
    sys.path.insert(0, str(_ETL))
