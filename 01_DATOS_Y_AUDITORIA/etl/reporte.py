"""Escritura de resultados con controles de divulgación (D-010).

Interfaz pública: `publicar(hallazgos)` devuelve `ResultadoAgregado`, sin identificadores ni conjuntos
de hogares y con la supresión ya aplicada (AUD-001). Los `Hallazgo` de `calidad` son internos.

Reglas aplicadas (AUD-002: sin excepción automática para los ceros):
1. Toda métrica atribuible a hogares se suprime si se origina en menos de cinco hogares, sea
   positiva, negativa o cero. Un valor distinto de cero se origina en los hogares que lo aportan;
   un cero describe a todos los hogares evaluados (su base), así que se suprime si la base tiene
   menos de cinco hogares o es desconocida. Las métricas de origen no atribuible se suprimen.
   Supresión complementaria: también se suprime si de 1 a 4 hogares quedarían deducidos por
   diferencia (por defecto, los hogares de la base que no originan la métrica).
2. No hay mínimos, máximos ni anomalías de hogares individuales (las comprobaciones no los calculan).
3. No hay fechas de consumo o pago: el reporte se bloquea si aparece una fecha distinta de las
   documentales permitidas.
4. No hay identificadores de hogar, cuenta o factura: el reporte se bloquea si aparece alguno.
5. No se escriben detalles por hogar ni resultados seudonimizados individuales.
6. Cada supresión queda documentada en el reporte.
"""
import csv
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from types import MappingProxyType

from .carga import ErrorETL

MIN_HOGARES = 5
SUPRIMIDO = "suprimido (<5 hogares)"

AVISO_PRIVACIDAD = (
    "> Reporte **agregado** bajo el protocolo D-010: sin identificadores, registros, fechas de consumo "
    "o pago, ni mínimos o máximos de hogares individuales. Se suprime todo resultado originado en "
    "menos de cinco hogares; cada supresión se documenta al final."
)


def carpeta_nueva(base, nombre):
    """Crea una carpeta que no exista todavía; nunca reutiliza ni sobrescribe una anterior."""
    base = Path(base)
    candidata, k = base / nombre, 2
    while candidata.exists():
        candidata, k = base / f"{nombre}_{k}", k + 1
    candidata.mkdir(parents=True)
    return candidata


@dataclass(frozen=True)
class ResultadoAgregado:
    """Resultado PÚBLICO de una comprobación: solo valores agregados ya controlados por D-010."""
    id: str
    tabla: str
    comprobacion: str
    estado: str
    resultado: MappingProxyType  # métrica -> valor publicable o SUPRIMIDO (solo lectura)
    impacto: str
    tratamiento: str
    requiere_decision: bool


def _es_cero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and valor == 0


def debe_suprimirse(valor, n_hogares, n_base, n_complemento):
    """Regla de D-010 para una métrica atribuible a hogares (sin excepción para ceros)."""
    origen = n_base if _es_cero(valor) else n_hogares
    if origen is None or origen < MIN_HOGARES:
        return True
    return 0 < (n_complemento or 0) < MIN_HOGARES


def aplicar_controles(hallazgos):
    """Devuelve (resultados visibles por hallazgo, lista de supresiones)."""
    publicables, supresiones = [], []
    for h in hallazgos:
        visible = {}
        for clave, valor in h.resultado.items():
            if clave in h.n_hogares and debe_suprimirse(valor, h.n_hogares[clave], h.n_base.get(clave),
                                                        h.n_complemento.get(clave)):
                visible[clave] = SUPRIMIDO
                supresiones.append((h.id, h.tabla, clave))
                continue
            visible[clave] = valor
        publicables.append(visible)
    return publicables, supresiones


def publicar(hallazgos):
    """Convierte hallazgos internos en `ResultadoAgregado` públicos. Devuelve (resultados, supresiones)."""
    visibles, supresiones = aplicar_controles(hallazgos)
    resultados = [ResultadoAgregado(h.id, h.tabla, h.comprobacion, h.estado, MappingProxyType(dict(v)),
                                    h.impacto, h.tratamiento, h.requiere_decision)
                  for h, v in zip(hallazgos, visibles)]
    return resultados, supresiones


def _texto(valor):
    return str(valor).replace("|", "/").replace("\n", " ")


def render_reporte(resultados, supresiones, meta):
    """Recibe solo resultados públicos (`publicar`)."""
    lineas = ["# REPORTE DE CALIDAD DE DATOS — generado automáticamente", "", AVISO_PRIVACIDAD, "",
              "| Campo | Valor |", "|---|---|"]
    lineas += [f"| {k} | {_texto(v)} |" for k, v in meta.items()]
    conteo = {}
    for h in resultados:
        conteo[h.estado] = conteo.get(h.estado, 0) + 1
    lineas += ["", "## Resumen", "", "| Estado | Comprobaciones |", "|---|---|"]
    lineas += [f"| {e} | {n} |" for e, n in sorted(conteo.items())]
    lineas += ["", "## Hallazgos", "",
               "| ID | Tabla | Comprobación | Estado | Resultado | Impacto | Tratamiento recomendado | ¿Decisión del usuario? |",
               "|---|---|---|---|---|---|---|---|"]
    for h in resultados:
        resultado = "; ".join(f"{k}: {v}" for k, v in h.resultado.items())
        lineas.append(f"| {h.id} | {h.tabla} | {_texto(h.comprobacion)} | {h.estado} | {_texto(resultado)} | "
                      f"{_texto(h.impacto)} | {_texto(h.tratamiento)} | {'Sí' if h.requiere_decision else 'No'} |")
    lineas += ["", f"## Supresiones ({len(supresiones)})", "",
               "Resultados no mostrados porque se originan en menos de cinco hogares o no se pueden atribuir.", ""]
    lineas += [f"- {i} · {t} · {c}" for i, t, c in supresiones] or ["- Ninguna"]
    return "\n".join(lineas) + "\n"


def verificar_sin_identificadores(texto, identificadores):
    for ident in identificadores:
        if ident and re.search(rf"(?<![\w-]){re.escape(ident)}(?![\w-])", texto):
            raise ErrorETL("El reporte agregado contendría identificadores de hogar, cuenta o factura; "
                           "no se escribe.")


def verificar_sin_fechas(texto, permitidas):
    for fecha in re.findall(r"\d{4}-\d{2}-\d{2}", texto):
        if fecha not in permitidas:
            raise ErrorETL("El reporte agregado contendría una fecha de los datos; no se escribe.")


def resumen_json(resultados, supresiones, meta):
    return json.dumps({"meta": meta, "hallazgos": [
        {"id": h.id, "tabla": h.tabla, "comprobacion": h.comprobacion, "estado": h.estado,
         "resultado": dict(h.resultado), "requiere_decision": h.requiere_decision} for h in resultados],
        "supresiones": [{"id": i, "tabla": t, "metrica": c} for i, t, c in supresiones]},
        ensure_ascii=False, indent=2, default=str)


def _serializar(valor):
    if valor is None:
        return ""
    if isinstance(valor, (datetime, date)):
        return valor.isoformat(sep=" ") if isinstance(valor, datetime) else valor.isoformat()
    if isinstance(valor, (list, dict)):
        return json.dumps(valor, ensure_ascii=False, default=str)
    return str(valor)


def escribir_normalizados(tipadas, carpeta):
    """Guarda las tablas normalizadas: datos PROTEGIDOS con registros por hogar, solo locales,
    excluidos de git y nunca divulgables (no son salidas de D-010)."""
    carpeta = Path(carpeta)
    escritos = []
    for nombre, t in tipadas.items():
        ruta = carpeta / nombre
        with open(ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(t.columnas)
            w.writerows([[_serializar(v) for v in fila] for fila in t.filas])
        escritos.append(ruta)
    return escritos
