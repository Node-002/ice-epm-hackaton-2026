"""Orquestación de C3: señales de C1 → ICE, sensibilidad, reporte agregado y salida protegida."""
import csv
from datetime import datetime
from pathlib import Path
from statistics import mean

from etl.carga import ErrorETL, extraer_zip, leer_csv, verificar_zip
from etl.config import SHA256_ZIP_INVENTARIO
from etl.reporte import MIN_HOGARES, SUPRIMIDO, carpeta_nueva, verificar_sin_fechas, verificar_sin_identificadores

from c1.config_c1 import ParametrosC1
from c1.ejecutar import analizar as analizar_c1, lecturas_por_hogar
from c1.reporte_c1 import segmentos_suprimidos

from .ice import PUNTA, SUBINDICES, calcular, sensibilidad, spearman

RAIZ_C3 = Path(__file__).resolve().parent
BANDAS = ((0, 40, "bajo (< 40)"), (40, 60, "medio (40–60)"), (60, 101, "alto (≥ 60)"))


def render(res, sens, meta):
    n = len(res.ice)
    sup = []
    L = ["# REPORTE C3 — Índice ICE (AGREGADO)", "",
         "> ICE = posición **relativa a la muestra** de patrones energéticos observables, de 0 a 100. Por "
         "**convención de diseño**, 100 corresponde al menor consumo, la menor carga base relativa, la menor "
         "concentración en punta y la mayor estabilidad. Es un criterio de oportunidad de gestión de demanda, no "
         "un juicio sobre bienestar ni sobre derroche: una carga base alta puede deberse a equipos necesarios. "
         "No mide confort, ocupación ni eficiencia de equipos. La salud de pago va aparte (D-015). "
         "Reporte agregado bajo D-010 y D-012.", "", "| Campo | Valor |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in meta.items()]
    if n < MIN_HOGARES:
        return "\n".join(L + ["", f"Resultados {SUPRIMIDO}: menos de 5 hogares."]) + "\n", ["todo"]
    L += ["", "## 1. Definición de los subíndices (pesos iguales, 25 % cada uno)", "",
          "| Subíndice | Métrica cruda | 100 significa |", "|---|---|---|",
          "| Intensidad | Consumo diario medio (kWh/día) | el menor consumo de la muestra |",
          "| Carga base | Fracción del consumo diario que es carga base | la menor carga permanente relativa |",
          "| Punta | Participación del consumo en 18–22 h (supuesto P-04) | la menor concentración en punta |",
          "| Estabilidad | Variabilidad diaria (CV) | el consumo más estable |",
          "", "Cada subíndice = 100 × (1 − rango percentil medio) entre los hogares analizados; ICE = media."]
    L += ["", "## 2. Distribución del ICE", "", f"- Hogares con ICE: {n}", f"- ICE medio: {mean(res.ice):.1f}"]
    etq = [next(i for i, (a, b, _) in enumerate(BANDAS) if a <= x < b) for x in res.ice]
    ocultos = segmentos_suprimidos(etq, n)
    for i, (_, _, nombre) in enumerate(BANDAS):
        v = SUPRIMIDO if i in ocultos else etq.count(i)
        if i in ocultos:
            sup.append(f"banda_ice_{i}")
        L.append(f"- Hogares con ICE {nombre}: {v}")
    L += ["", "## 3. Correlación de rangos entre subíndices (Spearman)", "",
          "| | " + " | ".join(SUBINDICES) + " |", "|---|" + "---|" * len(SUBINDICES)]
    for a in SUBINDICES:
        celdas = []
        for b in SUBINDICES:
            rho = spearman(res.crudos[a], res.crudos[b])
            celdas.append("n/c" if rho is None else f"{rho:.2f}")  # variable constante: no calculable
        L.append(f"| {a} | " + " | ".join(celdas) + " |")
    L += ["", "Una correlación alta entre dos subíndices indica que miden en parte lo mismo.",
          "", "## 4. Sensibilidad del ICE (frente al ICE base)", "",
          "| Variante | Correlación de rangos | Cambio máximo de puesto |", "|---|---|---|"]
    for nombre, (rho, salto) in sens.items():
        L.append(f"| {nombre} | {'n/c' if rho is None else f'{rho:.2f}'} | {salto:.0f} |")
    L += ["", f"## Supresiones ({len(sup)})", ""] + ([f"- {s}" for s in sup] or ["- Ninguna"])
    L += ["", "## Límites", "",
          "- Es un índice **relativo a la muestra**. Para puntuar hogares nuevos habría que congelar los percentiles de referencia.",
          "- La franja de punta (18–22 h) es un supuesto (P-04 sin respuesta); se prueba la alternativa 19–23 h.",
          "- Pesos iguales como decisión provisional de transparencia: no representan una importancia causal ni normativa equivalente.",
          "- La sensibilidad cubre pesos y franja horaria, **no** cambios de muestra: con otros hogares, los percentiles cambiarían.",
          "- El ICE medio y las correlaciones son agregados de todos los hogares; no se publican por grupos, para evitar deducciones combinadas.",
          "- Los ICE por hogar solo existen en la salida protegida (D-014)."]
    return "\n".join(L) + "\n", sup


def ejecutar_c3(rutas, confirmado=False, sha_esperado=SHA256_ZIP_INVENTARIO, marca=None, raiz_salidas=RAIZ_C3,
                p1=ParametrosC1()):
    if not confirmado:
        raise ErrorETL("C3 bloqueado: falta --confirmo-ejecucion-local (D-010, D-018).")
    sha = verificar_zip(rutas.zip_original, sha_esperado)
    ext = {x.name: x for x in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
    datos = lecturas_por_hogar(leer_csv(ext["consumos.csv"]))
    r1 = analizar_c1(datos, p1)
    aptos = [s for s in r1["senales"] if s.apto_segmentacion]
    res = calcular(aptos)
    sens = sensibilidad(aptos, res) if len(aptos) >= MIN_HOGARES else {}
    marca = marca or datetime.now().strftime("%Y%m%d_%H%M%S")
    meta = {"Ejecución": marca, "SHA-256 del ZIP verificado": sha,
            "Franja de punta (horas de inicio)": ", ".join(map(str, PUNTA)), "Pesos": "iguales (25 %)",
            "Parámetros de C1": f"corrida de ceros {p1.horas_corrida_cero} h; días completos mínimos "
                                f"{p1.min_dias_completos}; mínimo por mes {p1.min_dias_mes}",
            "Método": "rango percentil medio invertido; versión C3-1"}
    texto, sup = render(res, sens, meta)
    verificar_sin_identificadores(texto, set(datos))
    verificar_sin_fechas(texto, set())
    d = Path(raiz_salidas) / "resultados"
    d.mkdir(parents=True, exist_ok=True)
    rep = d / f"REPORTE_C3_{marca}.md"
    if rep.exists():
        raise ErrorETL(f"{rep.name} ya existe; no se sobrescribe.")
    rep.write_text(texto, encoding="utf-8")
    carpeta = carpeta_nueva(Path(raiz_salidas) / "salidas_protegidas", marca)
    segm = dict(zip([s.hogar for s in aptos], [r1["reglas"][1][e] for e in r1["reglas"][0]]))
    with open(carpeta / "ice_por_hogar.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["hogar", "ice", *[f"sub_{k}" for k in SUBINDICES], *[f"cruda_{k}" for k in SUBINDICES],
                    "segmento_reglas", "carga_base_kwh_h", "consumo_diario_kwh"])
        por = {s.hogar: s for s in aptos}
        for i, h in enumerate(res.hogares):
            w.writerow([h, res.ice[i], *[res.subindices[k][i] for k in SUBINDICES],
                        *[res.crudos[k][i] for k in SUBINDICES], segm.get(h, ""), por[h].carga_base_kwh_h,
                        por[h].consumo_diario_kwh])
    return {"reporte": rep, "supresiones": sup, "dir_protegido": carpeta}
