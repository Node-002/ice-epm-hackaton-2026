# REPORTE C2 — Salud de pago (AGREGADO — VERSIÓN PÚBLICA v3.2)

> Indicador independiente del ICE (D-015). Metodología: propuesta DP-04 v5, no aprobada formalmente; aplicada como supuesto metodológico bajo D-018. Reporte agregado bajo D-010 y D-012: sin identificadores ni fechas; solo resultados de grupos de al menos 5 hogares.

| Campo | Valor |
|---|---|
| Ejecución | 20261202_161116 |
| Tolerancia T (días) | 0 |
| Corte de entrenamiento C | primer día de abril del último año del periodo |
| Suavizado a | 1.0 |

## 1. Clasificación final de las facturas (capa B)

| Categoría | Facturas |
|---|---|
| Negativa | suprimido (<5 hogares) |
| Positiva | 154 |
| No observable | suprimido (<5 hogares) |
| AMB-K | 0 |
| FUERA-D013 | 27 |
| CAL | 5 |

Proporción de facturas en mora (pagadas tarde o vencidas sin pago), sobre las clasificadas: suprimido (<5 hogares) (descriptivo).

Enlace de la mora (D-011): registros enlazados a una factura única 32; sin hogar único 0; sin factura única 0 (no se propagan).

## 2. Validación temporal (corte C definido en la metodología)

| Indicador | Valor |
|---|---|
| Facturas de entrenamiento | 187 |
| Hogares en entrenamiento | 22 |
| Facturas de evaluación | 110 |
| Hogares en evaluación | 22 |
| Hogares con facturas en mora en evaluación | 17 |
| Prevalencia de entrenamiento (π) | 55.1 % |

| Modelo | Brier (evaluación) |
|---|---|
| B0 — prevalencia | 0.2544 |
| B1 — historial del hogar suavizado | 0.1941 |
| M — regresión logística (H3, H1) | 0.1828 |

**Modelo elegido por la regla (el más simple salvo mejora en Brier):** M.
**Clasificación de C2 (D-008):** Parcial: el modelo supervisado supera a los baselines en un único corte temporal (comparación exploratoria; no demuestra estabilidad).

## 3. Probabilidad de mora de la próxima factura (por hogar, solo agregada)

- Media: 40.8 %

- La distribución por bandas de probabilidad no se publica: combinada con otros reportes permitiría deducir grupos de menos de 5 hogares (D-010, D-012; corrección B3 del cierre).

## Supresiones (3)

- categoria_Negativa
- categoria_No observable
- proporcion_mora

## Límites

- 22 hogares y pocos casos: validación exploratoria, sin generalizar.
- T0, corte C y suavizado son supuestos definidos en la metodología (D-018); sin control de versiones no puede acreditarse cuándo se registraron.
- Supuesto de la reconstrucción temporal (propuesta DP-04 v5, no aprobada): una factura vencida sin fecha de pago se trata como impagada al construir el historial y el entrenamiento, aunque su estado diga «Pagada»; en la etiqueta final esos casos se separan como problemas de calidad (CAL). Es una regla de la propuesta DP-04 v5, no aprobada: no es una decisión institucional ni una metodología aprobada.
- El mismo conjunto de evaluación sirve para elegir el modelo: el Brier del modelo elegido puede ser optimista.
- Las facturas «Cancelada» no se usan como etiqueta (D-013); sus escenarios S1 y S2 no se calcularon.
- Las probabilidades por hogar solo existen en la salida protegida (D-014).
