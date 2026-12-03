# C3 — Índice de Comportamiento Energético (ICE): método

| Campo | Valor |
|---|---|
| Objetivo | Resumir en un índice de 0 a 100 el comportamiento energético observable de cada hogar |
| Escala | **100 = comportamiento más favorable dentro de la muestra** (supuesto adoptado por el equipo, pendiente de aprobación formal) |
| Qué no mide | Confort, ocupación, número de personas, eficiencia de los equipos ni capacidad de pago (la salud de pago está en C2) |
| Código | `03_MODELOS/c3/ice.py` y `ejecutar.py` · pruebas en `03_MODELOS/tests_c3/` (7 pruebas con datos sintéticos) · solo biblioteca estándar |
| Uso | Desde `03_MODELOS`: `python -m c3 --confirmo-ejecucion-local` (solo en local) |
| Resultados | [REPORTE_C3_PUBLICABLE.md](../resultados/REPORTE_C3_PUBLICABLE.md) |

## 1. Entradas

Las señales de C1 de los hogares aptos (con al menos 30 días completos y todas las métricas definidas).

## 2. Subíndices

| Subíndice | Métrica cruda (de C1) | 100 significa |
|---|---|---|
| Intensidad | Consumo diario medio (kWh/día) | el menor consumo de la muestra |
| Carga base | Fracción del consumo diario que es carga base | la menor carga permanente relativa |
| Franja analítica | Participación del consumo en las marcas horarias 18, 19, 20 y 21 | la menor concentración en la franja analítica |
| Estabilidad | Coeficiente de variación del consumo diario | el consumo más estable |

**Franja analítica de 18–22 h.** Es una hipótesis del equipo, no una franja oficial de EPM: el jurado aclaró que EPM no tiene una franja única de máxima demanda para todos los hogares, porque depende del régimen tarifario, del nivel de medición y de la red. Usa las lecturas con marca horaria 18 a 21. Si la marca indica el inicio de la hora, cubre de 18:00 a 22:00; la documentación disponible no confirma esa convención.

## 3. Construcción

1. Para cada métrica cruda se calcula el **rango percentil medio** de cada hogar dentro de la muestra, en [0, 1]. Los empates reciben el rango promedio; con un solo hogar, el rango es 0,5.
2. **Subíndice = 100 × (1 − rango percentil).** El valor más bajo de la métrica obtiene 100.
3. **ICE = media de los cuatro subíndices**, con pesos iguales (25 % cada uno).

Consecuencias:
- El índice es **relativo**: indica la posición de un hogar frente a los demás hogares analizados, no frente a un estándar absoluto.
- Por construcción, el ICE medio de la muestra es 50.
- Para puntuar hogares nuevos habría que congelar los percentiles de referencia.

## 4. Análisis de sensibilidad

Se recalcula el ICE con variantes y se compara con el ICE base mediante la correlación de rangos de Spearman y el cambio máximo de puesto:

| Variante | Qué cambia |
|---|---|
| Sin intensidad, sin carga base, sin franja analítica, sin estabilidad | Se elimina un subíndice; los otros tres pesan igual |
| Intensidad doble | La intensidad pesa el doble que los demás |
| Franja 19–23 h | Marcas horarias 19 a 22 en lugar de 18 a 21 |

También se publica la correlación de rangos entre subíndices: una correlación alta indica que dos subíndices miden en parte lo mismo.

**Resultado:**
- Con la franja 19–23 h el orden apenas cambia (correlación de 0,99; cambio máximo de 3 puestos).
- Al quitar un subíndice o cambiar pesos, la correlación queda entre 0,63 y 0,77, con cambios de hasta 10 puestos: las posiciones dependen de los pesos.

## 5. Salidas y controles

| Salida | Clase |
|---|---|
| `03_MODELOS/c3/salidas_protegidas/<marca>/ice_por_hogar.csv` | **Protegida:** solo local, nunca se publica |
| `03_MODELOS/c3/resultados/REPORTE_C3_<marca>.md` | Interno; su versión pública está en `docs/resultados/` |

- **Bandas publicadas:** ICE bajo (< 40), medio (40–60) y alto (≥ 60).
- Las bandas llevan supresión complementaria sobre la partición, igual que los segmentos de C1: si la suma de las bandas ocultas, deducible por resta, quedara entre 1 y 4 hogares, se oculta otra.
- No se publica ningún ICE individual.

## 6. Límites

- **Índice relativo a 22 hogares:** no es comparable automáticamente con otras poblaciones.
- **Misma franja para todos:** mide cuánto consume cada hogar en esa franja, no cuándo tiene su propio máximo.
- **Pesos iguales** por simplicidad y transparencia, sin calibración externa.
- **Criterio de oportunidad, no juicio de valor:** el ICE señala oportunidad de gestión de la demanda. No juzga el bienestar ni el derroche: una carga base alta puede deberse a equipos necesarios.
- **Orientación sin aprobar:** la orientación «100 = más favorable» es un supuesto pendiente de aprobación formal.
