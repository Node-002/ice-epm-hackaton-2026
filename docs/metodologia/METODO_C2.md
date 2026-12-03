# C2 — Salud de pago: método

| Campo | Valor |
|---|---|
| Objetivo | Estimar la probabilidad de que la próxima factura de un hogar entre en mora, con validación temporal |
| Base metodológica | Propuesta DP-04 v5 del equipo. **No está aprobada formalmente:** se aplicó como supuesto metodológico documentado |
| Relación con el ICE | **Indicador independiente:** no forma parte del ICE, para no mezclar eficiencia energética con capacidad de pago |
| Código | `03_MODELOS/c2/` · pruebas en `03_MODELOS/tests_c2/` (16 pruebas con datos sintéticos) · solo biblioteca estándar |
| Uso | Desde `03_MODELOS`: `python -m c2 --confirmo-ejecucion-local` (solo en local) |
| Resultados | [REPORTE_C2_PUBLICABLE.md](../resultados/REPORTE_C2_PUBLICABLE.md) |

Notación: **E** = fecha de emisión, **V** = vencimiento, **P** = pago, **U** = último día de pago a tiempo, **K** = fecha de corte de los datos, **c** = momento de la predicción.

## 1. Parámetros (supuestos fijados en la metodología)

| Parámetro | Valor | Motivo |
|---|---|---|
| Tolerancia T | **T0** (U = V) | No hay días de gracia documentados; es la opción sin supuestos adicionales |
| Corte de entrenamiento C | 1 de abril del último año del periodo de datos (fijado en `c2/salud_pago.py`) | Deja unos 12 meses para entrenar y unos 5 para evaluar |
| Suavizado *a* de B1 | 1 | Peso equivalente a una factura previa con la prevalencia; valor convencional, sin ajuste posterior |
| Disponibilidad de pagos | Un pago con P < c se considera conocido en c | Supuesto de la propuesta |

## 2. Etiquetas

**Capa B, etiqueta final al corte.** En este orden:
1. **FUERA-D013:** facturas «Cancelada», que no se usan como etiqueta.
2. **AMB-K:** pago en el mismo día del corte.
3. **CAL:** problemas de calidad (estado, fechas incoherentes, «Pagada» sin pago, «Pendiente» con pago, mora con pago).
4. **Negativa:** P ≤ U.
5. **Positiva:** P > U, o sin pago y U < K.
6. **No observable:** sin pago y U ≥ K.

**Capa A, lo que se sabía en c.** Solo usa las fechas E, V y P anteriores a c; no usa el estado ni la mora.

**Enlace de la mora.** Un registro de `dias_mora.csv` marca una factura solo si su identificador corresponde a un único hogar en `fecha_pago.csv` y ese hogar tiene una única factura con ese vencimiento. Los casos ambiguos se cuentan y no se propagan.

## 3. Modelos y evaluación

- **Entrenamiento:** facturas utilizables y resueltas en C. Las «Cancelada» no son etiqueta.
- **Evaluación:** facturas emitidas desde C, con clase final supervisada.
- **Predictores:**
  - H1: facturas previas resueltas en t;
  - H2: facturas previas en mora en t;
  - H3 = H2 / H1 (solo si H1 ≥ 1).
- **Modelos:**
  - **B0:** prevalencia π de entrenamiento.
  - **B1:** historial suavizado (H2 + *a*·π) / (H1 + *a*).
  - **M:** regresión logística sobre (H3, H1), si se cumple la suficiencia mínima. Con H1 = 0 devuelve π. Se exige convergencia: paso positivo, cambio de pérdida < 1e-9 y pérdida final menor que la inicial.
  - Los tres se evalúan sobre el mismo conjunto.
- **Métrica:** Brier (error cuadrático medio entre la probabilidad predicha y el resultado: 1 = mora, 0 = no). Combina calibración y capacidad de distinguir casos.
- **Regla de elección:** se elige el modelo más complejo solo si su Brier es menor.
- **Clasificación del requisito:**
  - **Parcial** si gana M o B1, porque hay un único corte temporal;
  - **No alcanzado** si solo queda B0.
- **Probabilidad por hogar:** la de su próxima factura, calculada con todo el historial anterior a K. Se guarda solo en local; se publica únicamente la media.

**Resultado:** M obtiene un Brier de 0,1828, frente a 0,1941 de B1 y 0,2544 de B0. C2 queda **Parcial**.

## 4. Controles del reporte

- Los conteos se muestran solo si los hogares implicados y su complemento son 5 o más.
- La proporción de facturas en mora se suprime si lo está el conteo de positivas o el de negativas, porque permitiría despejarlo.
- En la tabla de categorías se aplica supresión complementaria frente al total de facturas: nunca queda una sola celda oculta.
- La prevalencia π se suprime si las etiquetas positivas o negativas de entrenamiento provienen de 1 a 4 hogares, o su complemento lo es.
- La distribución por bandas de probabilidad no se publica: combinada con otros reportes permitiría deducir grupos pequeños.
- El Brier solo se publica si la evaluación tiene 5 hogares o más.

## 5. Límites

- **22 hogares y pocos casos:** la validación es exploratoria y no demuestra superioridad estadística.
- **Un único corte temporal.**
- **Brier posiblemente optimista:** el mismo conjunto de evaluación sirve para elegir el modelo.
- **Facturas vencidas sin fecha de pago:** al reconstruir el historial se tratan como impagadas, aunque su estado diga «Pagada». En la etiqueta final se separan como problemas de calidad (CAL).
- **Facturas «Cancelada»:** no se calcularon escenarios alternativos.
- **No mide capacidad de pago:** estima la probabilidad de mora a partir del historial.
