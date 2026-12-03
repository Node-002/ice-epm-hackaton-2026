# REPORTE C3 — Índice ICE (AGREGADO — VERSIÓN PÚBLICA v3.2)

> ICE = comportamiento energético observable, 0–100, **100 = más favorable dentro de la muestra**. No mide confort, ocupación ni eficiencia de equipos. La salud de pago va aparte (D-015). Reporte agregado bajo D-010 y D-012.

| Campo | Valor |
|---|---|
| Ejecución | 20261202_161124 |
| Franja analítica (marca horaria de las lecturas) | 18, 19, 20, 21 (de 18 a 22 h si la marca indica el inicio de la hora; convención no confirmada en la documentación disponible) |
| Pesos | iguales (25 %) |

## 1. Definición de los subíndices (pesos iguales, 25 % cada uno)

| Subíndice | Métrica cruda | 100 significa |
|---|---|---|
| Intensidad | Consumo diario medio (kWh/día) | el menor consumo de la muestra |
| Carga base | Fracción del consumo diario que es carga base | la menor carga permanente relativa |
| Punta | Participación del consumo en 18–22 h (hipótesis analítica del equipo, no franja oficial de EPM) | la menor concentración en la franja analítica |
| Estabilidad | Variabilidad diaria (CV) | el consumo más estable |

Cada subíndice = 100 × (1 − rango percentil medio) entre los hogares analizados; ICE = media.

## 2. Distribución del ICE

- Hogares con ICE: 22
- ICE medio: 50.0
- Hogares con ICE bajo (< 40): suprimido (<5 hogares)
- Hogares con ICE medio (40–60): 16
- Hogares con ICE alto (≥ 60): suprimido (<5 hogares)

## 3. Correlación de rangos entre subíndices (Spearman)

| | intensidad | carga_base | punta | estabilidad |
|---|---|---|---|---|
| intensidad | 1.00 | 0.13 | -0.23 | -0.45 |
| carga_base | 0.13 | 1.00 | -0.36 | -0.08 |
| punta | -0.23 | -0.36 | 1.00 | 0.23 |
| estabilidad | -0.45 | -0.08 | 0.23 | 1.00 |

Una correlación alta entre dos subíndices indica que miden en parte lo mismo.

## 4. Sensibilidad del ICE (frente al ICE base)

| Variante | Correlación de rangos | Cambio máximo de puesto |
|---|---|---|
| sin intensidad | 0.76 | 10 |
| sin carga_base | 0.63 | 10 |
| sin punta | 0.72 | 9 |
| sin estabilidad | 0.69 | 10 |
| intensidad doble | 0.77 | 9 |
| punta 19–23 h | 0.99 | 3 |

## Supresiones (2)

- banda_ice_0
- banda_ice_2

## Límites

- Es un índice **relativo a la muestra**. Para puntuar hogares nuevos habría que congelar los percentiles de referencia.
- La franja de 18–22 h es una hipótesis analítica del equipo, no franja oficial de EPM: el jurado aclaró que EPM no tiene una franja única de máxima demanda para todos los hogares: depende del régimen tarifario, del nivel de medición y de la red. Tampoco es la punta del sistema; su convención horaria se detalla en la tabla de parámetros.
- Se prueba como alternativa la ventana 19–23 h.
- El subíndice de punta usa la misma ventana para todos los hogares: mide cuánto consume cada hogar en esa franja, no cuándo tiene su propio máximo.
- Pesos iguales por simplicidad y transparencia; la sensibilidad muestra cuánto dependen de ellos las posiciones.
- Los ICE por hogar solo existen en la salida protegida (D-014).
