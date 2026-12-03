# C1 — Perfiles y segmentación del comportamiento energético: método

| Campo | Valor |
|---|---|
| Objetivo | Describir cómo consume cada hogar con señales observables y comprobar si existen grupos de comportamiento estables |
| Código | `03_MODELOS/c1/` · pruebas en `03_MODELOS/tests_c1/` (24 pruebas con datos sintéticos) · solo biblioteca estándar de Python |
| Uso | Desde `03_MODELOS`: `python -m c1 --confirmo-ejecucion-local` (solo en local, con los datos del reto) |
| Resultados | [REPORTE_C1_PUBLICABLE.md](../resultados/REPORTE_C1_PUBLICABLE.md) |

## 1. Señales por hogar (calculadas solo en local)

Entrada: `consumos.csv` del reto (`cons`, consumo en kWh por hora; `injec`, energía inyectada por autogeneración).

| Señal | Definición |
|---|---|
| Lecturas duplicadas | Si un hogar tiene dos lecturas con la misma fecha y hora, se conserva la primera y las demás se cuentan y se descartan en todas las señales |
| Horas excluidas por corrida de cero | Horas en tramos de al menos 24 horas consecutivas con `cons` = 0. Se excluyen de los cálculos (posible ausencia o falla de medición). Siempre se acompaña de un análisis de sensibilidad sin la exclusión |
| Día completo | Día con sus 24 horas válidas tras la exclusión. Solo los días completos entran en las señales diarias |
| Consumo diario (kWh/día) | Media del consumo total de los días completos (intensidad) |
| Carga base (kWh/h) | Mediana, sobre los días completos, del menor consumo horario de cada día (consumo persistente) |
| Fracción de carga base | Carga base × 24 / consumo diario: fracción estimada del consumo diario que corresponde a carga base. Es una señal estadística, no una medición de equipos encendidos |
| Perfil horario | Media del consumo de cada hora en los días completos, normalizada a suma 1. Se calcula también para días laborables (lunes a viernes, **sin excluir festivos**) y fines de semana |
| Participación por bloque | Suma del perfil en 0–6, 6–12, 12–18 y 18–24 h. Son bloques descriptivos y no definen la punta |
| Variabilidad diaria | Coeficiente de variación del consumo de los días completos |
| Variabilidad mensual | Coeficiente de variación del consumo diario medio de cada mes con al menos 20 días completos |
| Autogeneración | Fracción de horas con `injec` > 0 y razón energía inyectada / consumida |

Un hogar es **apto para segmentar** si tiene al menos 30 días completos y todas las variables de la segmentación definidas.

**Marca horaria:** las horas se identifican por la marca de la lectura (0 a 23). Si la marca indica el inicio de la hora, la marca 18 cubre de 18:00 a 19:00. La documentación disponible no confirma esa convención.

## 2. Segmentación

- **Variables** (estandarizadas): tres participaciones por bloque (madrugada, mañana y noche), la fracción de carga base, el logaritmo del consumo diario y la variabilidad diaria. La participación de la tarde se omite porque las cuatro suman 1 y pesarían de más en la distancia.
- **Método:** k-means con inicialización k-means++, 50 reinicios por k y semilla fija (reproducible). Un grupo vacío se reubica en el punto más alejado, y se descarta todo candidato con menos grupos efectivos que k.
- **Se comparan** k = 2, 3, 4 y 5, sin forzar ninguno.
- **Calidad:** silueta media.
- **Estabilidad:** índice de Rand ajustado (ARI) medio entre la solución completa y 100 soluciones sobre remuestreos del 80 % de los hogares.
- **Regla de elección:**
  1. Solo cuentan los k con estabilidad ≥ 0,75.
  2. Entre ellos, se prefieren los que tienen todos los segmentos con al menos 5 hogares, porque solo esos se pueden describir.
  3. Mayor silueta.
  4. En empate, el menor k.
  5. **Si ningún k es estable, no se presentan segmentos.**
- **Nombres:** las dos variables en que la media del segmento más se aparta de la media general, con su dirección (por ejemplo, «Carga base alta · Consumo bajo»).

**Resultado:** ningún k fue estable (ARI máximo 0,68 frente al umbral de 0,75), así que **no se presenta una segmentación no supervisada**.

### 2.1 Segmento energético por reglas (solo en local)

Como alternativa, cada hogar se clasifica por reglas en dos ejes, divididos por la mediana de la muestra:
- **carga base:** «Base alta» si la fracción de carga base ≥ mediana;
- **concentración nocturna:** «Noche alta» si la participación de 18–24 h ≥ mediana.

Da hasta 4 segmentos, relativos a los hogares analizados. **No se publican** sus conteos, medias ni nombres: como los márgenes de la mediana se conocen por construcción, permitirían deducir grupos de menos de 5 hogares.

## 3. Salidas

| Salida | Ubicación | Clase |
|---|---|---|
| Señales y segmento por hogar | `03_MODELOS/c1/salidas_protegidas/<marca>/senales_por_hogar.csv` | **Protegida:** solo local, excluida del repositorio, nunca se publica |
| Reporte agregado | `03_MODELOS/c1/resultados/REPORTE_C1_<marca>.md` | Interno; su versión pública está en `docs/resultados/` |

**Controles del reporte:**
- Solo medias de grupos de al menos 5 hogares.
- Conteos suprimidos si el grupo o su complemento tienen entre 1 y 4 hogares.
- **Supresión complementaria sobre la partición de segmentos:** si la suma de los segmentos suprimidos (deducible por resta del total) queda entre 1 y 4, se suprime además el segmento visible más pequeño.
- Un segmento suprimido no muestra tamaño, nombre ni medias.
- La sensibilidad sin exclusión de ceros se suprime si los hogares afectados, o su complemento, son entre 1 y 4.
- El reporte se bloquea antes de escribirse si contiene identificadores o fechas de los datos.

## 4. Supuestos metodológicos

1. Exclusión de corridas de cero de 24 h o más (aprobada, con sensibilidad).
2. Solo días completos (24 h).
3. Mínimo de 30 días completos por hogar.
4. Bloques horarios descriptivos de 6 h.
5. Variables de la segmentación.
6. Valores de k comparados, umbral de estabilidad 0,75 y regla de elección.
7. Nombres automáticos de los segmentos.

## 5. Límites

- Son **señales** compatibles con comportamientos: no identifican electrodomésticos ni usos finales.
- Con 22 hogares, los segmentos pueden no ser estables o tener menos de 5 hogares; en ese caso se suprimen o no se presentan.
- Los días laborables no excluyen festivos: no se usa un calendario de festivos.
- No se infieren ocupación, número de personas ni confort.
