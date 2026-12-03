# Decisiones del proyecto ICE EPM (resumen público)

Resumen de las decisiones registradas por el equipo entre el 1 y el 3 de diciembre de 2026. Se omiten los detalles internos de gestión. La numeración (D-001…D-018) es la del registro interno.

## 1. Organización y método

| Decisión | Contenido |
|---|---|
| D-001 y D-003 | Estructura de carpetas y documentos de control (estado, hoja de ruta, decisiones y requisitos) |
| D-002 | Trabajo por fases secuenciales y verificables, con aprobación expresa del líder del proyecto antes de avanzar |
| D-008 | El video presenta solo metodología aplicada, resultados verificables y limitaciones. Cada requisito oficial se clasifica como cumplido, parcial o no alcanzado, con evidencia |
| D-009 | Aprobación de la definición del problema (Fase 0) |
| D-016 | Construcción de un componente a la vez (C1, luego C2…), con revisión antes de avanzar |
| D-018 | Construcción de C2 a C5 con auditorías del código en solo lectura. Los supuestos metodológicos se documentan como tales, con análisis de sensibilidad cuando procede |

## 2. Protección de datos

| Decisión | Contenido |
|---|---|
| D-004 a D-006 | Los datos del reto se procesan **solo en local**. No se cargan en servicios externos ni en herramientas de IA, y las bases no se publican. La IA se usa como apoyo (metodología, código, revisión, documentación) y se declara |
| D-010 | Protocolo de ejecución y divulgación. Se procesa en local y solo se publican agregados: sin resultados de grupos de menos de 5 hogares, sin máximos, mínimos ni anomalías de un hogar individual, sin fechas exactas de consumo o pago y sin identificadores |
| D-012 | Un cero solo se publica si su base conocida tiene al menos 5 hogares. Se aplica supresión complementaria para impedir deducciones por resta o por comparación |
| D-014 | No se publican fichas ni resultados por hogar. Los códigos anonimizados del reto no se consideran por sí mismos garantía de anonimato |

## 3. Datos y facturación

| Decisión | Contenido |
|---|---|
| D-011 | `facturas.csv` es la tabla principal de facturación y `fecha_pago.csv` la auxiliar para relacionar facturas y hogares. Solo se usan relaciones verificadas, sin asignaciones por aproximación. **Pendiente:** las reglas sobre la variable económica y la tarifa (por eso no se publican valores en pesos) |
| D-013 | Las facturas «Cancelada» se conservan, pero no se interpretan como pagadas ni como anuladas: quedan fuera de la etiqueta de mora y de los indicadores económicos principales |

## 4. Componentes

| Decisión | Contenido |
|---|---|
| D-007 | El Niño orienta el trabajo como prioridad provisional por su presencia en el documento del reto. No se afirma que EPM lo haya confirmado como prioridad oficial |
| D-015 | La salud de pago (C2) es un **indicador independiente**, fuera del ICE, para no mezclar eficiencia energética con capacidad de pago |
| D-017 | En C1 se excluyen las corridas de 24 horas o más con consumo cero (posible ausencia o falla de medición), siempre con un análisis de sensibilidad sin la exclusión |

## 5. Supuestos adoptados y cuestiones abiertas

Estos puntos se aplicaron como supuestos documentados, a falta de una definición oficial o de una aprobación formal:

| Tema | Supuesto aplicado | Estado |
|---|---|---|
| Orientación del ICE (DP-01) | 100 = comportamiento más favorable dentro de la muestra | Supuesto pendiente de aprobación formal |
| Metodología de C2 (DP-04 v5) | Etiqueta de mora por factura, corte temporal fijo, historial suavizado y regresión logística | Propuesta no aprobada formalmente |
| Franja horaria (P-04) | Franja analítica de 18–22 h (marcas 18 a 21), con sensibilidad 19–23 h | Sin franja oficial: EPM no tiene una única para todos los hogares |
| Escenario de El Niño (P-05) | 6 meses (sensibilidad 3 y 12) | Sin escenario oficial |
| Cliente en riesgo (P-06) | Probabilidad de mora ≥ 30 % y consumo ≥ mediana | Definición del equipo; no se publica el grupo |
| Catálogo de acciones (P-07, DP-10) | Acciones propuestas por el equipo | No son productos oficiales de EPM |
| Variable económica y tarifa (D-011) | Mediana del valor unitario de «Energía activa», solo en local | Pendiente: sin valores en pesos publicados |
