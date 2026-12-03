# C5 — Estrategia ante El Niño: método

| Campo | Valor |
|---|---|
| Objetivo | Estimar la energía y la potencia que podrían ahorrarse aplicando las acciones de C4 durante un episodio de El Niño, e identificar a los hogares más expuestos a un alza tarifaria |
| Naturaleza | **Escenarios con supuestos explícitos.** No hay un escenario oficial de El Niño, una franja oficial de punta ni una definición oficial de cliente en riesgo |
| Código | `03_MODELOS/c5/nino.py` y `ejecutar.py` · pruebas en `03_MODELOS/tests_c5/` (7 pruebas con datos sintéticos) · solo biblioteca estándar |
| Uso | Desde `03_MODELOS`: `python -m c5 --confirmo-ejecucion-local` (solo en local) |
| Resultados | [REPORTE_C5_PUBLICABLE.md](../resultados/REPORTE_C5_PUBLICABLE.md) |

## 1. Supuestos

| Supuesto | Valor | Sensibilidad |
|---|---|---|
| Duración del episodio | 6 meses | 3 y 12 meses |
| Ahorro por acción | El de C4 (supuestos ilustrativos, escala ×1) | La de C4 (×0,5 y ×1,5) |
| Potencia | Suma teórica de las reducciones medias de cada hogar en la franja analítica de 18–22 h, suponiendo que todas las acciones se aplican a la vez | — |
| Alza tarifaria ilustrativa | 15 % sobre la tarifa de «Energía activa» | 10 % y 20 % |
| Hogar expuesto al alza (definición del equipo) | Probabilidad de mora de la próxima factura ≥ 30 % (C2) **y** consumo diario ≥ mediana de la muestra | — |
| Expansión hipotética | 100.000 hogares con el comportamiento medio de la muestra | — |

## 2. Cálculo

- **Energía del escenario (kWh)** = Σ ahorro mensual de todas las recomendaciones × meses. En GWh, dividida entre 10⁶.
- **Potencia (kW)** = Σ reducciones en la franja analítica de todas las recomendaciones. No depende de la duración. En MW, dividida entre 1.000.
- **Expansión hipotética** = valores de la muestra × (100.000 / número de hogares analizados).
- **Hogares expuestos:** se identifican con la regla anterior y su coste mensual adicional con el alza es consumo diario × 30 × tarifa × 15 %. **Solo en local:** ni el tamaño del grupo ni su coste se publican, porque al cruzarse con C2 y con la mediana de consumo podrían revelar grupos de menos de 5 hogares.

## 3. Resultado

| Escenario | Energía | Potencia en la franja analítica (suma teórica) |
|---|---|---|
| Muestra de 22 hogares, 3 meses | 562 kWh | 0,61 kW |
| Muestra de 22 hogares, 6 meses | 1.125 kWh | 0,61 kW |
| Muestra de 22 hogares, 12 meses | 2.250 kWh | 0,61 kW |
| **100.000 hogares hipotéticos, 6 meses** | **5,11 GWh** | **2,8 MW** |

## 4. Clasificación frente al requisito del reto

| Métrica | Clasificación | Motivo |
|---|---|---|
| GWh ahorrados | **Parcial** | Supuestos de ahorro no validados; la expansión es hipotética |
| MW evitados en punta | **Parcial** | Es una reducción media teórica en la franja analítica, no la reducción de la punta del sistema; sin simultaneidad medida ni interacción entre acciones |
| Clientes en riesgo por alza tarifaria | **Parcial** | Definición del equipo basada en probabilidad de mora y consumo, no en capacidad de pago; calculada en local y no publicada |

## 5. Límites

- **La potencia es una suma teórica:** no es capacidad firme ni una reducción demostrada de la demanda coincidente.
- **La expansión a 100.000 hogares es ilustrativa:** no es una estimación de la base de clientes de EPM.
- **Los ahorros dependen de supuestos:** antes de usarse para decidir, deberían validarse con un piloto con grupo de control.
- **Sin escenarios oficiales:** faltan el escenario oficial de El Niño, la franja de punta por régimen tarifario y la definición oficial de cliente en riesgo.
