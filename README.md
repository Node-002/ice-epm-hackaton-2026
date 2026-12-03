# ICE EPM — Inteligencia de Comportamiento Energético del Hogar

Proyecto para la **Hackatón Innóvate – Reto Grupo EPM Colombia 2026**.

**Datos → señales → indicadores → decisiones → acciones → impacto.**
Ahorrar energía sin perder confort: comprender cómo consume cada hogar para actuar antes de que el consumo y las condiciones del sistema (El Niño) se conviertan en un problema.

> **Este repositorio no contiene datos de EPM.** El código solo procesa el paquete de datos del reto en el equipo de cada participante autorizado. Los datos, sus derivados y cualquier resultado por hogar no se distribuyen. Los resultados publicados son agregados de grupos de al menos 5 hogares.

📹 **Video del pitch (3 min):** _enlace de YouTube pendiente (lo añade el equipo)._

---

## El problema

EPM tiene lecturas horarias de energía y el historial de facturación de los hogares, pero esa información no se traduce por sí sola en decisiones: qué hogares tienen más oportunidad de ahorro, qué acción conviene a cada uno y qué impacto tendría ante un episodio de El Niño.

## La solución: cinco componentes

| Componente | Qué hace | Código | Método |
|---|---|---|---|
| **C1 · Perfiles** | Señales de comportamiento por hogar (perfil horario, carga base, intensidad, variabilidad) e intento de segmentación con control de estabilidad | `03_MODELOS/c1/` | [METODO_C1](docs/metodologia/METODO_C1.md) |
| **C2 · Salud de pago** | Probabilidad de mora de la próxima factura con validación temporal. **Indicador aparte del ICE** | `03_MODELOS/c2/` | [METODO_C2](docs/metodologia/METODO_C2.md) |
| **C3 · ICE 0–100** | Índice relativo con cuatro subíndices (intensidad, carga base, franja analítica y estabilidad), pesos iguales y sensibilidad | `03_MODELOS/c3/` | [METODO_C3](docs/metodologia/METODO_C3.md) |
| **C4 · Recomendaciones** | Reglas señal → acción → kWh, con supuestos explícitos y sensibilidad | `03_MODELOS/c4/` | [METODO_C4](docs/metodologia/METODO_C4.md) |
| **C5 · El Niño** | Escenarios de energía y potencia con supuestos explícitos y una expansión hipotética | `03_MODELOS/c5/` | [METODO_C5](docs/metodologia/METODO_C5.md) |
| **Dashboard** | Demostrador interactivo, un solo archivo HTML, sin conexión ni dependencias | `dashboard/` | — |

Arquitectura y diagrama: [docs/arquitectura/ARQUITECTURA.md](docs/arquitectura/ARQUITECTURA.md).
Resumen ejecutivo: [docs/RESUMEN_EJECUTIVO.md](docs/RESUMEN_EJECUTIVO.md).
Decisiones del proyecto: [docs/metodologia/DECISIONES.md](docs/metodologia/DECISIONES.md).

## Resultados principales (muestra de 22 hogares)

| Hallazgo | Valor | Cómo leerlo |
|---|---|---|
| Consumo diario medio | 5,0 kWh/día | Media de los hogares analizados |
| Carga base | 37,7 % del consumo diario | Señal estadística, no medición de equipos |
| Consumo en el bloque nocturno (marcas 18–23) | 32,9 % | Máximo medio en las marcas 20 y 21 (6,0 %) |
| Segmentos estables | Ninguno | Estabilidad máxima 0,68 frente al umbral de 0,75: no se presentan segmentos |
| C2: Brier del modelo frente a los de referencia | 0,1828 frente a 0,1941 y 0,2544 | Exploratorio, un único corte temporal; puede ser optimista |
| C4: ahorro potencial de la muestra | 187 kWh/mes (94–281 con ×0,5 y ×1,5) | Supuestos de ahorro ilustrativos, no ahorros medidos |
| C5: expansión hipotética a 100.000 hogares, 6 meses | 5,11 GWh y 2,8 MW | Suma teórica; no es capacidad firme ni una estimación de EPM |

Detalle completo en [docs/resultados/](docs/resultados/).

## Estructura del repositorio

```
├── README.md · LICENSE · .gitignore
├── docs/
│   ├── RESUMEN_EJECUTIVO.md
│   ├── metodologia/   METODO_C1..C5.md · DECISIONES.md
│   ├── resultados/    REPORTE_C1..C5_PUBLICABLE.md
│   └── arquitectura/  ARQUITECTURA.md
├── 01_DATOS_Y_AUDITORIA/
│   ├── etl/           carga segura, esquema, auditoría de calidad (biblioteca estándar)
│   ├── tests/         pruebas con datos sintéticos
│   └── 01_DATOS_ORIGINALES/   vacía: aquí va el ZIP del reto en local (nunca se sube)
├── 03_MODELOS/
│   ├── c1/ c2/ c3/ c4/ c5/    componentes
│   └── tests_c1/ … tests_c5/  pruebas con datos sintéticos
└── dashboard/
    └── index.html
```

> Las rutas `01_DATOS_Y_AUDITORIA/` y `03_MODELOS/` se conservan tal cual porque el código las usa para localizar el ETL y los datos locales. Renombrarlas rompería la ejecución.

## Requisitos

- **Python 3.12.** Solo usa la biblioteca estándar: no hay nada que instalar.
- El dashboard se abre con cualquier navegador moderno, sin servidor ni conexión.

## Pruebas (sin datos reales)

Todas las pruebas usan datos sintéticos generados en el momento. En PowerShell:

```powershell
cd 01_DATOS_Y_AUDITORIA
python -B -m unittest discover -s tests -t .
cd ..\03_MODELOS
foreach ($t in "tests_c1","tests_c2","tests_c3","tests_c4","tests_c5") { python -B -m unittest discover -s $t -t . }
```

Resultado de referencia: 110 pruebas correctas (ETL 48, C1 24, C2 16, C3 7, C4 8 y C5 7).

## Ejecución con los datos del reto (solo participantes autorizados, en local)

1. Coloque `datos-reto.zip` en `01_DATOS_Y_AUDITORIA/01_DATOS_ORIGINALES/`.
2. Defina en su equipo la huella SHA-256 del ZIP que recibió. No se publica en el repositorio, y sin ella el código se niega a procesar los datos:
   ```powershell
   $env:ICE_EPM_SHA256_ZIP = (Get-FileHash 01_DATOS_Y_AUDITORIA\01_DATOS_ORIGINALES\datos-reto.zip).Hash
   ```
3. Ejecute cada componente con confirmación explícita:
   ```powershell
   cd 03_MODELOS
   python -B -m c1 --confirmo-ejecucion-local
   python -B -m c2 --confirmo-ejecucion-local
   python -B -m c3 --confirmo-ejecucion-local
   python -B -m c4 --confirmo-ejecucion-local
   python -B -m c5 --confirmo-ejecucion-local
   ```

**Qué se genera, siempre en local y excluido de git:**
- `03_MODELOS/cN/salidas_protegidas/`: detalle por hogar. **Nunca se publica.**
- `03_MODELOS/cN/resultados/`: reporte agregado interno. Los informes de `docs/resultados/` son su versión pública, tras una revisión de composición que retira lo que podría revelar grupos de menos de 5 hogares.

## Privacidad

- Regla del proyecto: los datos de EPM se procesan solo en local y no se cargan en servicios externos ni en herramientas de IA.
- Solo se publican resultados de grupos de al menos 5 hogares, con supresión complementaria para impedir deducciones por resta.
- No se publican identificadores, fechas de consumo o pago, ni valores de hogares individuales.
- Los códigos anonimizados del reto no se consideran por sí mismos garantía de anonimato.

## Limitaciones

- **22 hogares:** los resultados describen la muestra, no a todos los clientes de EPM.
- **La franja 18–22 h es una hipótesis analítica del equipo** (marcas horarias 18 a 21), no una franja oficial de EPM.
- **El ICE es relativo a la muestra:** 100 es la posición más favorable entre los 22 hogares, no un estándar absoluto.
- **C2 es exploratorio:** se valida con un único corte temporal, sigue una propuesta metodológica (DP-04 v5) no aprobada formalmente y su Brier puede ser optimista.
- **C4 y C5 son potenciales bajo supuestos:** no son ahorros medidos, la potencia es una suma teórica sin simultaneidad medida y el confort no se mide.
- **No se publican valores en pesos (COP):** dependen de decisiones de tarifa pendientes.

## Estado frente a los requisitos del reto

| Requisito | Estado documentado |
|---|---|
| C1 Perfiles y segmentación | Señales calculadas y publicadas en agregado. La segmentación no fue estable: no se presentan segmentos |
| C2 Probabilidad de mora | **Parcial:** el modelo supera a las referencias en un único corte temporal (comparación exploratoria) |
| C3 Índice ICE | Índice relativo a la muestra, con análisis de sensibilidad |
| C4 Recomendaciones con ahorro | Ahorros en kWh bajo supuestos ilustrativos; valores en pesos no publicados |
| C5 GWh, MW y clientes en riesgo | **Parcial** en las tres métricas: escenario teórico; el grupo expuesto se calcula en local y no se publica |

## Uso de inteligencia artificial (declarado)

- **Claude (Claude Code):** código, pruebas y documentación.
- **Codex (OpenAI):** auditorías del código en solo lectura, sobre copias sin datos.
- **ChatGPT:** apoyo a la visión del proyecto.
- **Gemini:** prototipo visual del demostrador interactivo, revisado y corregido después.
- **Voz sintética de Windows:** narración de una versión del video.

El equipo dirigió, revisó y aprobó el trabajo. Los modelos se ejecutaron en local; las herramientas de IA trabajaron con código, documentación y resultados agregados.

## Licencia

[MIT](LICENSE) para el código y la documentación del equipo. No cubre los datos ni los documentos de EPM o del organizador, que no forman parte de este repositorio.
