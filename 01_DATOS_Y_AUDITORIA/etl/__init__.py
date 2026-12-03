"""ETL preliminar del reto ICE EPM (preparación de la Fase 1).

Solo biblioteca estándar de Python. Carga y audita los datos del reto en local,
sin modificar los originales. No calcula el ICE ni entrena modelos.

Privacidad (D-006): la ejecución sobre datos reales exige confirmación
explícita (`--confirmo-ejecucion-local`). Claude no debe ejecutarla hasta que el
usuario apruebe el protocolo de salidas (DP-09).
"""

__version__ = "0.1.0"
