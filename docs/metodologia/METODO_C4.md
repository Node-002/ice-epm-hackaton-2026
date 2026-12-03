# C4 — Recomendaciones de acción: método

| Campo | Valor |
|---|---|
| Objetivo | Traducir las señales de cada hogar en acciones concretas, con su ahorro potencial: **señal → acción → kWh** |
| Naturaleza de las acciones | **Propuestas del equipo.** No son productos ni programas oficiales de EPM: no se dispone de un catálogo oficial |
| Código | `03_MODELOS/c4/recomendador.py` y `ejecutar.py` · pruebas en `03_MODELOS/tests_c4/` (8 pruebas con datos sintéticos) · solo biblioteca estándar |
| Uso | Desde `03_MODELOS`: `python -m c4 --confirmo-ejecucion-local` (solo en local) |
| Resultados | [REPORTE_C4_PUBLICABLE.md](../resultados/REPORTE_C4_PUBLICABLE.md) |

## 1. Reglas

Una acción se activa cuando la señal del hogar es **mayor o igual que la mediana de la muestra**. Los umbrales son relativos: señalan dónde hay más oportunidad, no un estándar absoluto.

| Señal (C1) | Acción propuesta | Supuesto de ahorro |
|---|---|---|
| Fracción de carga base ≥ mediana | Revisar equipos de operación continua: refrigeración antigua, equipos en reposo, bombas o calentadores | Se reduce el 15 % de la carga base |
| Consumo diario ≥ mediana | Eficiencia en usos habituales: iluminación LED, uso eficiente de electrodomésticos | Se reduce el 5 % del consumo variable (total menos carga base), sin solaparse con la acción anterior |
| Participación en la franja analítica 18–22 h ≥ mediana | Desplazar cargas flexibles (lavado, planchado, carga de equipos) fuera de 18–22 h | Se desplaza el 10 % de la energía de la franja a otras horas: **no ahorra energía** |

Los porcentajes son **supuestos ilustrativos**: no proceden de mediciones y deberían validarse con fuentes públicas o con un piloto con grupo de control.

## 2. Cálculo por hogar

Notación:
- **CB:** carga base (kWh/h);
- **CD:** consumo diario (kWh/día);
- **p:** participación en la franja analítica;
- **e:** escala de los supuestos (1 por defecto);
- 30 días por mes y 4 horas en la franja.

| Acción | Ahorro de energía (kWh/mes) | Reducción en la franja analítica (kW) |
|---|---|---|
| Carga base | CB × 24 × 30 × 0,15 × e | CB × 0,15 × e |
| Consumo habitual | max(0, CD − CB × 24) × 30 × 0,05 × e | max(0, CD × p / 4 − CB) × 0,05 × e |
| Desplazamiento | 0 | CD × p / 4 × 0,10 × e |

- Cada hogar recibe **hasta 3 recomendaciones**, ordenadas por beneficio y, en empate, por reducción en la franja (orden determinista).
- La reducción en kW es **media y teórica**: supone que la acción se aplica de forma uniforme en la franja. La simultaneidad entre hogares no se midió.

## 3. Valores en pesos (no publicados)

El código puede estimar el ahorro en pesos con la mediana del valor unitario de «Energía activa» de las facturas del hogar, sin las «Cancelada». Esa estimación solo existe en local: las reglas sobre la variable económica y la tarifa están pendientes de decisión, así que **no se publica ningún valor en pesos**.

## 4. Sensibilidad

Se recalcula el total con los supuestos escalados ×0,5 y ×1,5.

**Resultado de la muestra:**

| Acción | Ahorro | Reducción en la franja (suma teórica) |
|---|---|---|
| Carga base | 124 kWh/mes | 0,17 kW |
| Consumo habitual | 63 kWh/mes | 0,13 kW |
| Desplazamiento | 0 kWh/mes | 0,31 kW |
| **Total** | **187 kWh/mes** (94 con ×0,5; 281 con ×1,5) | **0,61 kW** |

## 5. Salidas y controles

| Salida | Clase |
|---|---|
| `03_MODELOS/c4/salidas_protegidas/<marca>/recomendaciones_por_hogar.csv` | **Protegida:** solo local, nunca se publica |
| `03_MODELOS/c4/resultados/REPORTE_C4_<marca>.md` | Interno; su versión pública está en `docs/resultados/` |

Se publican solo totales agregados de la muestra, con los mismos controles de supresión que el resto del proyecto (grupos de al menos 5 hogares).

## 6. Límites

- **Son estimaciones potenciales**, no ahorros observados.
- **El desplazamiento de carga no ahorra energía ni dinero** sin una tarifa horaria; su valor es la reducción en la franja analítica.
- **El confort no se mide.** Las acciones apuntan a consumos persistentes o desplazables.
- **La autogeneración no se cuantifica:** hay pocos hogares con inyección.
