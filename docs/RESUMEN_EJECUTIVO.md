# ICE EPM — Resumen ejecutivo

**Hackatón Innóvate – Reto Grupo EPM Colombia 2026**

## 1. Problema

EPM dispone de lecturas horarias de energía y del historial de facturación de los hogares. Esa información, por sí sola, no responde a las preguntas que importan para actuar:
- ¿Cómo consume cada hogar y dónde está su oportunidad de ahorro?
- ¿Qué acción concreta conviene proponerle?
- ¿Qué impacto tendría actuar ante un episodio de El Niño?

El reto pide además estimar la probabilidad de mora y construir un índice del comportamiento energético.

## 2. Propuesta

ICE EPM convierte los datos en decisiones siguiendo una cadena explícita:

**datos → señales → indicadores → decisiones → acciones → impacto**

| Paso | Componente | Resultado |
|---|---|---|
| Señales | C1 · Perfiles | Perfil horario, carga base, intensidad y variabilidad de cada hogar |
| Indicador energético | C3 · ICE 0–100 | Posición relativa del hogar en cuatro dimensiones observables |
| Indicador de pago | C2 · Salud de pago | Probabilidad de mora de la próxima factura, **separada del ICE** para no mezclar eficiencia energética con capacidad de pago |
| Acciones | C4 · Recomendaciones | Hasta tres acciones por hogar, con el ahorro potencial en kWh |
| Impacto | C5 · El Niño | Energía y potencia potenciales en un escenario de 3, 6 o 12 meses |

Principio: **ahorro sin perder confort**. Las recomendaciones apuntan a consumos persistentes o desplazables, no a reducir el uso que da bienestar. El confort no se mide.

## 3. Hallazgos en la muestra de 22 hogares

1. **Un consumo de fondo importante.** La carga base representa, en promedio, el 37,7 % del consumo diario (señal estadística, no medición de equipos).
2. **La noche concentra el consumo.** El bloque nocturno (marcas horarias 18 a 23) reúne el 32,9 % del consumo diario, con el máximo medio en las marcas 20 y 21 (6,0 % cada una).
3. **No hay segmentos estables.** Ningún número de grupos alcanzó la estabilidad mínima exigida (0,68 frente a 0,75), así que no se presentan segmentos. Es un resultado, no un fallo: evita describir grupos que no existen de forma consistente.
4. **El historial de pago aporta señal.** El modelo de C2 obtiene un Brier de 0,1828, frente a 0,1941 del historial suavizado y 0,2544 de la prevalencia. Es una comparación exploratoria con un único corte temporal, y el Brier puede ser optimista.
5. **Ahorro potencial.** Con las tres acciones propuestas, la muestra ahorraría 187 kWh/mes (94–281 kWh/mes según la sensibilidad de los supuestos) y reduciría 0,61 kW en la franja analítica de 18–22 h (suma teórica).
6. **Escala ilustrativa.** Si 100.000 hogares se comportaran como la media de la muestra durante 6 meses, el ahorro sería de 5,11 GWh y 2,8 MW en la franja analítica. Es una suma teórica: no es capacidad firme ni una estimación de EPM.

## 4. Cómo se protegieron los datos

- Todo el procesamiento de datos reales ocurrió en local.
- Solo se publican resultados de grupos de al menos 5 hogares, con supresión complementaria.
- No se publican identificadores, fechas, valores individuales ni valores en pesos pendientes de decisión.
- El repositorio no contiene datos: el código se verifica con 110 pruebas sobre datos sintéticos.

## 5. Límites

- 22 hogares no representan a todos los clientes de EPM.
- La franja de 18–22 h es una hipótesis analítica del equipo, no una franja oficial.
- El ICE es relativo a la muestra.
- C2 es exploratorio y sigue una propuesta metodológica no aprobada formalmente.
- Los ahorros de C4 y C5 dependen de supuestos ilustrativos y deben validarse con un piloto con grupo de control.

## 6. Próximos pasos

1. Pilotar las acciones de C4 con grupo de control para medir el ahorro real.
2. Validar C2 con varios cortes temporales y más hogares.
3. Congelar los percentiles de referencia del ICE para puntuar hogares nuevos.
4. Sustituir los supuestos de C5 por escenarios oficiales de El Niño y la franja de punta que corresponda a cada régimen tarifario.
5. Incorporar las tarifas aprobadas para estimar el ahorro en pesos.
