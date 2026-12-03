# Arquitectura de ICE EPM

## 1. Principios

- **Local primero.** Los datos del reto se procesan solo en el equipo del participante; el repositorio no contiene datos.
- **Dos capas de salida.** Una protegida (por hogar, solo local) y otra agregada (con controles de privacidad). Solo la versión pública de la capa agregada sale del equipo.
- **Sin dependencias.** Python 3.12 con la biblioteca estándar. El dashboard es un único archivo HTML sin bibliotecas, CDN ni conexiones salientes.
- **Ejecución explícita.** Ningún componente procesa datos reales sin el indicador `--confirmo-ejecucion-local` y sin verificar la huella del ZIP.

## 2. Diagrama del flujo

```mermaid
flowchart TD
    Z[("datos-reto.zip<br/>solo local · nunca en el repositorio")]
    V{"Verificación<br/>SHA-256 + confirmación<br/>--confirmo-ejecucion-local"}
    E["ETL · 01_DATOS_Y_AUDITORIA/etl<br/>carga segura · esquema · calidad"]
    C1["C1 · Perfiles<br/>señales por hogar · segmentación"]
    C2["C2 · Salud de pago<br/>probabilidad de mora"]
    C3["C3 · ICE 0–100<br/>4 subíndices"]
    C4["C4 · Recomendaciones<br/>señal → acción → kWh"]
    C5["C5 · El Niño<br/>GWh · MW · expuestos"]
    P[("salidas_protegidas/<br/>detalle por hogar<br/>SOLO LOCAL")]
    R["resultados/<br/>reportes agregados internos<br/>(≥ 5 hogares, supresión)"]
    PUB["docs/resultados/<br/>reportes públicos<br/>(revisión de composición)"]
    D["dashboard/index.html<br/>sin dependencias · sin red"]

    Z --> V --> E
    E --> C1
    E --> C2
    C1 --> C3
    C1 --> C4
    C4 --> C5
    C2 --> C5
    C1 & C2 & C3 & C4 --> P
    C1 & C2 & C3 & C4 & C5 --> R
    R -->|revisión manual| PUB --> D

    classDef protegido fill:#fde2e2,stroke:#b42318,color:#000
    classDef publico fill:#e3f4e8,stroke:#1f7a3f,color:#000
    class Z,P protegido
    class PUB,D publico
```

**Lectura del diagrama:**
- **Rojo:** material que nunca sale del equipo.
- **Verde:** material publicable.
- **C2 no alimenta el ICE:** solo se usa en C5 para definir el grupo expuesto al alza.

## 3. Módulos

| Módulo | Archivos principales | Entradas | Salidas |
|---|---|---|---|
| ETL | `carga.py` (verifica la huella, extrae el ZIP y lee los CSV), `esquema.py` (normalización de tipos), `calidad.py` y `auditoria.py` (auditoría de calidad), `reporte.py` (supresión y bloqueo de identificadores y fechas), `config.py` (esquema y rutas) | ZIP del reto | Tablas en memoria, reporte agregado de calidad |
| C1 | `perfiles.py`, `segmentacion.py`, `reporte_c1.py`, `config_c1.py`, `ejecutar.py` | `consumos.csv` | Señales por hogar (protegidas), reporte C1 |
| C2 | `salud_pago.py`, `ejecutar.py` | `facturas.csv`, `dias_mora.csv`, `fecha_pago.csv` | Probabilidad por hogar (protegida), reporte C2 |
| C3 | `ice.py`, `ejecutar.py` | Señales de C1 | ICE por hogar (protegido), reporte C3 |
| C4 | `recomendador.py`, `ejecutar.py` | Señales de C1, facturas (tarifa, solo local) | Recomendaciones por hogar (protegidas), reporte C4 |
| C5 | `nino.py`, `ejecutar.py` | Recomendaciones de C4, probabilidades de C2 | Reporte C5 |
| Dashboard | `dashboard/index.html` | Cifras de los reportes públicos, escritas en el propio archivo | Visualización interactiva |

Cada componente se ejecuta como módulo (`python -m cN`) desde `03_MODELOS` y localiza el ETL en `../01_DATOS_Y_AUDITORIA`. Por eso **la estructura de carpetas debe mantenerse**.

## 4. Datos de entrada (esquema del reto)

| Tabla | Columnas que usa el proyecto |
|---|---|
| `consumos.csv` | `id_service`, `date`, `cons`, `injec` (más tensiones y corrientes para la auditoría de calidad) |
| `facturas.csv` | `id_service`, `id_account`, `date`, `date_expiration`, `date_payment`, `state`, `payment_value`, `concepts` |
| `dias_mora.csv` | `id_bill`, `due_date`, `days` |
| `fecha_pago.csv` | `id_bill`, `id_service` |
| `cuentas.csv` | `id_account`, `account_category`, `id_service` |

Los identificadores se usan solo en memoria para unir tablas. Nunca aparecen en los reportes: `reporte.py` bloquea la escritura si detecta alguno, o si detecta fechas de los datos.

## 5. Controles de privacidad en el código

1. **Ejecución bloqueada** sin `--confirmo-ejecucion-local`.
2. **Verificación de integridad:** la huella SHA-256 del ZIP se compara con la variable local `ICE_EPM_SHA256_ZIP`. Sin ella no se procesa nada.
3. **Umbral mínimo:** solo se muestran resultados de grupos de al menos 5 hogares.
4. **Supresión complementaria** en las particiones (segmentos, bandas, categorías), para impedir deducciones por resta.
5. **Bloqueo de escritura** si un reporte contendría identificadores o fechas de los datos.
6. **Separación física:** el detalle por hogar va a `salidas_protegidas/`, excluida del repositorio por `.gitignore`.

## 6. Reproducibilidad

| Qué | Cómo |
|---|---|
| Lógica de todos los componentes | 110 pruebas con datos sintéticos, sin necesidad de los datos reales (ver README) |
| Resultados publicados | Solo se reproducen con el ZIP del reto, en local |
| Aleatoriedad | Semilla fija en la segmentación de C1 (k-means y remuestreos) |
| Entorno | Python 3.12, solo biblioteca estándar; probado en Windows |
