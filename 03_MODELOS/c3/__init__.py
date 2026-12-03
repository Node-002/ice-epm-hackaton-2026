"""C3 — Índice ICE de 0 a 100 (visión maestra, C3). Solo comportamiento energético (D-015)."""
import sys
from pathlib import Path

_ETL = Path(__file__).resolve().parents[2] / "01_DATOS_Y_AUDITORIA"
if str(_ETL) not in sys.path:
    sys.path.insert(0, str(_ETL))
