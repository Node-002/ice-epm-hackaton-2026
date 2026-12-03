"""C2 — Salud de pago (visión maestra, C2; metodología DP-04 v5 aprobada bajo D-018).

Indicador independiente del ICE (D-015). Solo biblioteca estándar. Los resultados por hogar son
protegidos (solo local); lo divulgable es el reporte agregado con los controles de D-010 y D-012.
"""
import sys
from pathlib import Path

_ETL = Path(__file__).resolve().parents[2] / "01_DATOS_Y_AUDITORIA"
if str(_ETL) not in sys.path:
    sys.path.insert(0, str(_ETL))
