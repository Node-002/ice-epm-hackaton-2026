"""Orquestación de C1: carga segura (ETL), señales por hogar, segmentación y salidas.

- Salida PROTEGIDA (solo local, nunca divulgable): `salidas_protegidas/<marca>/senales_por_hogar.csv`.
- Salida DIVULGABLE: `resultados/REPORTE_C1_<marca>.md`, agregado con los controles de D-010 y D-012.
"""
import csv
from collections import defaultdict
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from etl.carga import ErrorETL, extraer_zip, leer_csv, verificar_zip
from etl.config import SHA256_ZIP_INVENTARIO
from etl.esquema import a_fecha_hora, a_numero
from etl.reporte import carpeta_nueva, verificar_sin_fechas, verificar_sin_identificadores

from .config_c1 import BLOQUES, ParametrosC1
from .perfiles import senales_hogar
from .reporte_c1 import render
from .segmentacion import nombrar, segmentar, segmentos_reglas

RAIZ_C1 = Path(__file__).resolve().parent


def lecturas_por_hogar(tabla):
    """Agrupa las lecturas de consumos.csv por hogar: {hogar: [(datetime, cons, injec), ...]}."""
    i_s, i_d = tabla.indice("id_service"), tabla.indice("date")
    i_c, i_i = tabla.indice("cons"), tabla.indice("injec")
    datos = defaultdict(list)
    for f in tabla.filas:
        hogar = f[i_s].strip()
        if hogar:
            datos[hogar].append((a_fecha_hora(f[i_d])[0], a_numero(f[i_c])[0], a_numero(f[i_i])[0]))
    return datos


def analizar(datos, p=ParametrosC1()):
    """Núcleo de C1. `datos`: {hogar: [(datetime, cons, injec)]}. Resultado INTERNO (contiene hogares)."""
    senales = [senales_hogar(h, datos[h], p) for h in sorted(datos)]
    aptos = [s for s in senales if s.apto_segmentacion]
    puntos = [s.vector(p.variables_segmentacion) for s in aptos]
    if len(puntos) > max(p.ks):
        seg = segmentar(puntos, p)
    else:
        from .segmentacion import Segmentacion
        seg = Segmentacion([], None, "Hay muy pocos hogares aptos para comparar segmentaciones.")
    nombres = nombrar(puntos, seg.elegido.etiquetas, p.variables_segmentacion) if seg.elegido else {}
    reglas = segmentos_reglas(aptos) if aptos else ([], {})
    return {"senales": senales, "segmentacion": seg, "nombres": nombres, "reglas": reglas}


def _escribir_protegido(resultado, p, carpeta):
    aptos = [s for s in resultado["senales"] if s.apto_segmentacion]
    seg = resultado["segmentacion"]
    segmento = {}
    if seg.elegido:
        segmento = {s.hogar: et + 1 for s, et in zip(aptos, seg.elegido.etiquetas)}
    seg_reglas = {s.hogar: resultado["reglas"][1][et] for s, et in zip(aptos, resultado["reglas"][0])}
    ruta = carpeta / "senales_por_hogar.csv"
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["hogar", "segmento", "nombre_segmento", "segmento_reglas", "apto_segmentacion", "dias_completos",
                    "horas_excluidas_corrida_cero", "lecturas_duplicadas", "consumo_diario_kwh", "carga_base_kwh_h", "fraccion_base",
                    *BLOQUES, "cv_diario", "cv_mensual", "fraccion_horas_inyeccion", "razon_inyeccion_consumo",
                    *[f"perfil_h{h}" for h in range(24)]])
        for s in resultado["senales"]:
            g = segmento.get(s.hogar)
            w.writerow([s.hogar, g or "", resultado["nombres"].get(g - 1, "") if g else "", seg_reglas.get(s.hogar, ""),
                        s.apto_segmentacion,
                        s.dias_completos, s.horas_excluidas_corrida_cero, s.lecturas_duplicadas, s.consumo_diario_kwh, s.carga_base_kwh_h,
                        s.fraccion_base, *[s.bloques.get(b) for b in BLOQUES], s.cv_diario, s.cv_mensual,
                        s.fraccion_horas_inyeccion, s.razon_inyeccion_consumo, *(s.perfil or [""] * 24)])
    return ruta


def ejecutar_c1(rutas, confirmado=False, sha_esperado=SHA256_ZIP_INVENTARIO, marca=None, p=ParametrosC1(),
                raiz_salidas=RAIZ_C1):
    if not confirmado:
        raise ErrorETL("C1 bloqueado: falta --confirmo-ejecucion-local (D-010, D-016).")
    sha = verificar_zip(rutas.zip_original, sha_esperado)
    extraidos = {r.name: r for r in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
    if "consumos.csv" not in extraidos:
        raise ErrorETL("Falta consumos.csv en el ZIP.")
    tabla = leer_csv(extraidos["consumos.csv"])
    datos = lecturas_por_hogar(tabla)
    resultado = analizar(datos, p)
    sensibilidad = analizar(datos, replace(p, horas_corrida_cero=0))  # sin excluir corridas de cero (D-017)
    marca = marca or datetime.now().strftime("%Y%m%d_%H%M%S")
    meta = {"Ejecución": marca, "SHA-256 del ZIP verificado": sha[:16] + "…",
            "Corrida mínima de ceros excluida (h)": p.horas_corrida_cero,
            "Días completos mínimos por hogar": p.min_dias_completos, "k comparados": ", ".join(map(str, p.ks)),
            "Umbral de estabilidad (ARI)": p.umbral_estabilidad, "Remuestreos": p.remuestreos}
    texto, supresiones = render(resultado, meta, sensibilidad)
    verificar_sin_identificadores(texto, set(datos))
    verificar_sin_fechas(texto, set())
    dir_res = Path(raiz_salidas) / "resultados"
    dir_res.mkdir(parents=True, exist_ok=True)
    reporte = dir_res / f"REPORTE_C1_{marca}.md"
    if reporte.exists():
        raise ErrorETL(f"{reporte.name} ya existe; no se sobrescribe.")
    reporte.write_text(texto, encoding="utf-8")
    protegido = _escribir_protegido(resultado, p, carpeta_nueva(Path(raiz_salidas) / "salidas_protegidas", marca))
    return {"reporte": reporte, "supresiones": supresiones, "dir_protegido": protegido.parent,
            "k_elegido": resultado["segmentacion"].elegido.k if resultado["segmentacion"].elegido else None}
