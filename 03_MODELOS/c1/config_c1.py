"""Parámetros de C1. Todos son SUPUESTOS METODOLÓGICOS documentados en METODO_C1.md,
pendientes de verificación del usuario en la revisión de C1 (D-016). No son reglas de EPM."""
from dataclasses import dataclass, field

# Bloques horarios descriptivos (hora de inicio de la lectura, 0-23). No definen la «punta»:
# la franja de punta sigue pendiente (P-04) y se fijará en C5.
BLOQUES = {
    "madrugada_0_6": range(0, 6),
    "manana_6_12": range(6, 12),
    "tarde_12_18": range(12, 18),
    "noche_18_24": range(18, 24),
}


@dataclass(frozen=True)
class ParametrosC1:
    # Corridas de cons = 0 de al menos estas horas seguidas se excluyen de los cálculos
    # (posible ausencia del hogar o falla de medición; F-10: tratamiento a cargo del equipo).
    # Aprobado por el usuario el 2026-12-02 (D-017), con análisis de sensibilidad sin exclusión.
    # 0 desactiva la exclusión.
    horas_corrida_cero: int = 24
    # Un día entra en los cálculos diarios solo si tiene las 24 horas válidas.
    horas_dia_completo: int = 24
    # Un hogar entra en la segmentación solo si tiene al menos estos días completos.
    min_dias_completos: int = 30
    # Un mes entra en la variabilidad mensual solo si tiene al menos estos días completos.
    min_dias_mes: int = 20
    # Valores de k que se comparan (no se fuerza ninguno).
    ks: tuple = (2, 3, 4, 5)
    # Reinicios de k-means por cada k y semilla fija (reproducible).
    reinicios: int = 50
    semilla: int = 20261202
    # Estabilidad: remuestreos de hogares, fracción por remuestreo y umbral de ARI medio.
    remuestreos: int = 100
    fraccion_remuestreo: float = 0.8
    umbral_estabilidad: float = 0.75
    # Variables de la segmentación (se estandarizan antes de agrupar).
    variables_segmentacion: tuple = field(default_factory=lambda: (
        # Tres participaciones independientes: las cuatro suman 1 y pesarían de más en la distancia.
        "madrugada_0_6", "manana_6_12", "noche_18_24",
        "fraccion_base", "log_consumo_diario", "cv_diario"))
