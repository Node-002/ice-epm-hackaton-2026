# REPORTE C1 — Perfiles y segmentación (AGREGADO — VERSIÓN PÚBLICA v3.2)

> Reporte agregado bajo D-010 y D-012: sin identificadores, fechas ni valores de hogares individuales. Solo medias de grupos de al menos 5 hogares; supresión complementaria en los tamaños de segmento.

| Campo | Valor |
|---|---|
| Ejecución | 20261202_155001 |
| Corrida mínima de ceros excluida (h) | 24 |
| Días completos mínimos por hogar | 30 |
| k comparados | 2, 3, 4, 5 |
| Umbral de estabilidad (ARI) | 0.75 |
| Remuestreos | 100 |

## 1. Cobertura

| Indicador | Valor |
|---|---|
| Hogares con lecturas | 22 |
| Hogares aptos para segmentar | 22 |
| Hogares con horas excluidas por corridas de cero | 15 |
| Hogares con lecturas duplicadas (se conserva la primera) | 0 |
| Hogares con inyección (autogeneración) | suprimido (<5 hogares) |

## 2. Señales medias de los hogares aptos

| Señal | Media |
|---|---|
| Consumo diario (kWh/día) | 5.0 |
| Fracción de carga base (carga base × 24 / consumo diario) | 37.7 % |
| Variabilidad diaria (coeficiente de variación) | 0.21 |
| Variabilidad mensual (coeficiente de variación) | 0.11 |
| Participación madrugada 0 6 | 17.8 % |
| Participación manana 6 12 | 22.6 % |
| Participación tarde 12 18 | 26.7 % |
| Participación noche 18 24 | 32.9 % |

### Perfil horario medio — todos los días (participación por hora)

| Hora | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| % | 4.0 | 3.3 | 2.9 | 2.6 | 2.4 | 2.5 | 3.1 | 3.3 | 3.4 | 3.8 | 4.4 | 4.5 | 4.5 | 4.8 | 4.7 | 4.4 | 4.2 | 4.2 | 4.5 | 5.5 | 6.0 | 6.0 | 5.8 | 5.1 |

### Perfil horario medio — días laborables (participación por hora)

| Hora | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| % | 3.9 | 3.2 | 2.8 | 2.6 | 2.4 | 2.5 | 3.5 | 3.6 | 3.5 | 3.8 | 4.4 | 4.4 | 4.4 | 4.7 | 4.5 | 4.3 | 4.1 | 4.1 | 4.5 | 5.6 | 6.1 | 6.1 | 5.9 | 5.2 |

### Perfil horario medio — fines de semana (participación por hora)

| Hora | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| % | 4.3 | 3.6 | 3.1 | 2.7 | 2.5 | 2.4 | 2.4 | 2.7 | 3.1 | 3.9 | 4.6 | 4.5 | 4.6 | 4.9 | 5.1 | 4.6 | 4.4 | 4.4 | 4.7 | 5.4 | 5.8 | 5.8 | 5.5 | 5.0 |

## 3. Comparación de números de segmentos (no se fuerza ninguno)

| k | Silueta | Estabilidad (ARI medio) |
|---|---|---|
| 2 | 0.31 | 0.67 |
| 3 | 0.32 | 0.55 |
| 4 | 0.22 | 0.49 |
| 5 | 0.24 | 0.68 |

**Decisión de la regla:** Ningún k alcanzó la estabilidad mínima: no se presentan segmentos.

## 4b. Segmento energético por reglas — no publicado

No se publican sus conteos, medias ni nombres: con los márgenes de la mediana (conocidos por construcción) permitirían deducir grupos de menos de 5 hogares (D-010, D-012; corrección B1 del cierre). Se calcula solo en local (D-014).

## 5. Sensibilidad: sin excluir corridas de cero (D-017)

| Indicador | Con exclusión (principal) | Sin exclusión |
|---|---|---|
| k elegido | ninguno | ninguno |
| Consumo diario medio (kWh/día) | 5.0 | 5.0 |
| Fracción de carga base media | 37.7 % | 38.1 % |
| Variabilidad diaria media | 0.21 | 0.24 |

Acuerdo entre las dos segmentaciones (ARI sobre los hogares segmentados en ambas): no calculable.

## Supresiones (1)

- hogares_con_inyeccion

## Límites

- Son **señales** de comportamiento observadas en lecturas horarias; no identifican electrodomésticos ni usos finales.
- Los parámetros (corridas de cero, días completos, bloques, k, estabilidad) son supuestos metodológicos de METODO_C1.md, pendientes de verificación del usuario.
- Los días laborables no excluyen festivos.
- Resultados válidos solo para los hogares analizados; no representan a todos los clientes de EPM.
