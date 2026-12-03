"""Orquestación de C4: señales (C1) + punta (C3) + tarifa (facturas) → recomendaciones por hogar."""
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean, median

from etl.carga import ErrorETL, extraer_zip, leer_csv, verificar_zip
from etl.config import SHA256_ZIP_INVENTARIO
from etl.esquema import a_lista
from etl.reporte import MIN_HOGARES, SUPRIMIDO, carpeta_nueva, debe_suprimirse, verificar_sin_fechas, \
    verificar_sin_identificadores

from c1.ejecutar import analizar as analizar_c1, lecturas_por_hogar
from c3.ice import PUNTA

from .recomendador import ACCIONES, recomendar, tarifa_de_facturas

RAIZ_C4 = Path(__file__).resolve().parent


def filas_hogar(aptos, punta=PUNTA):
    return {s.hogar: {"consumo_diario_kwh": s.consumo_diario_kwh, "carga_base_kwh_h": s.carga_base_kwh_h,
                      "fraccion_base": s.fraccion_base, "punta": sum(s.perfil[h] for h in punta)} for s in aptos}


def umbrales_de(filas):
    return {k: median(f[k] for f in filas.values()) for k in ("fraccion_base", "consumo_diario_kwh", "punta")}


def tarifas_por_hogar(t_fac):
    i_s, i_e, i_c = t_fac.indice("id_service"), t_fac.indice("state"), t_fac.indice("concepts")
    por = defaultdict(list)
    for f in t_fac.filas:
        por[f[i_s].strip()].append((f[i_e].strip(), a_lista(f[i_c])[0]))
    return {h: tarifa_de_facturas(v) for h, v in por.items()}


def analizar(filas, tarifas, escala=1.0):
    u = umbrales_de(filas)
    return {h: recomendar(f, u, tarifas.get(h), escala) for h, f in filas.items()}, u


def _visible(n, total):
    return not debe_suprimirse(n, n, total, total - n)


def totales(recs, total):
    """Totales por acción y globales, con controles (D-010, D-012)."""
    por_accion = {}
    ocultas = set()
    for k in ACCIONES:
        con = [(h, r) for h, rs in recs.items() for r in rs if r.accion.clave == k]
        hh = {h for h, _ in con}
        if not _visible(len(hh), total) and hh:
            ocultas.add(k)
        por_accion[k] = (len(hh), sum(r.kwh_mes for _, r in con), sum(r.cop_mes or 0 for _, r in con),
                         sum(r.kw_punta for _, r in con))
    # Si alguna acción se oculta, el total permitiría despejarla: también se oculta el total.
    tot = None if ocultas else (sum(v[1] for v in por_accion.values()), sum(v[2] for v in por_accion.values()),
                                sum(v[3] for v in por_accion.values()))
    return por_accion, ocultas, tot


def render(recs, tarifas, filas, meta, sens):
    total = len(recs)
    sup = []
    L = ["# REPORTE C4 — Recomendaciones de acción (AGREGADO)", "",
         "> Todas las acciones son **propuestas del equipo**, no productos oficiales de EPM (no hay catálogo "
         "oficial confirmado: DP-10, P-07). Los ahorros son **estimaciones potenciales** con supuestos explícitos, "
         "no ahorros observados. Reporte agregado bajo D-010 y D-012.", "", "| Campo | Valor |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in meta.items()]
    if total < MIN_HOGARES:
        return "\n".join(L + ["", f"Resultados {SUPRIMIDO}."]) + "\n", ["todo"]
    t_validas = [t for t in tarifas.values() if t]
    L += ["", "## 1. Reglas (señal → acción → supuesto)", "", "| Señal | Acción | Supuesto |", "|---|---|---|"]
    L += [f"| {a.senal} | {a.accion} | {a.supuesto} |" for a in ACCIONES.values()]
    if len(t_validas) >= MIN_HOGARES:
        L += ["", f"Tarifa media de «Energía activa» en la muestra: {mean(t_validas):.0f} COP/kWh "
                  f"(mediana por hogar, sin facturas «Cancelada»)."]
    por_accion, ocultas, tot = totales(recs, total)
    L += ["", "## 2. Resultado agregado por acción (mensual)", "",
          "| Acción | kWh/mes ahorrados | COP/mes | kW en punta (suma teórica) |", "|---|---|---|---|"]
    # No se publica cuántos hogares recibe cada acción: los umbrales coinciden con los ejes del segmento por
    # reglas de C1 y la resta entre ambos reportes revelaría segmentos suprimidos (auditoría C4/C5).
    for k, (n, kwh, cop, kw) in por_accion.items():
        if k in ocultas:
            sup.append(f"accion_{k}")
            L.append(f"| {ACCIONES[k].accion[:60]}… | {SUPRIMIDO} | — | — |")
        else:
            L.append(f"| {ACCIONES[k].accion[:60]}… | {kwh:.0f} | {cop:,.0f} | {kw:.2f} |")
    if tot:
        L += ["", f"**Total de la muestra:** {tot[0]:.0f} kWh/mes, {tot[1]:,.0f} COP/mes y {tot[2]:.2f} kW en la "
                  f"franja de punta (suma teórica de reducciones medias, suponiendo que todas las acciones se aplican a la vez; "
                  f"la simultaneidad no se midió)."]
    else:
        sup.append("total")
        L += ["", f"Total de la muestra: {SUPRIMIDO} (alguna acción está suprimida y el total permitiría despejarla)."]
    sin_tarifa = {h for h, rs in recs.items() if any(r.cop_mes is None and r.kwh_mes > 0 for r in rs)}
    if sin_tarifa:
        n_st = len(sin_tarifa)
        cuantos = n_st if not debe_suprimirse(n_st, n_st, total, total - n_st) else SUPRIMIDO
        L += ["", f"**COP parcial:** los importes en COP excluyen los hogares sin tarifa válida ({cuantos}); "
                  "no se presentan como cero."]
    L += ["", "## 3. Sensibilidad de los supuestos de ahorro", "", "| Escala de los supuestos | kWh/mes | COP/mes |",
          "|---|---|---|"]
    for esc, t in sens.items():
        L.append(f"| ×{esc} | {f'{t[0]:.0f}' if t else SUPRIMIDO} | {f'{t[1]:,.0f}' if t else SUPRIMIDO} |")
    L += ["", f"## Supresiones ({len(sup)})", ""] + ([f"- {s}" for s in sup] or ["- Ninguna"])
    L += ["", "## Límites", "",
          "- Umbrales relativos a la muestra (mediana): señalan dónde hay más oportunidad, no un estándar absoluto.",
          "- Los porcentajes de ahorro son supuestos ilustrativos; deben validarse con fuentes públicas (F-13) o con un piloto con grupo de control.",
          "- El desplazamiento de carga no ahorra energía ni dinero sin tarifa horaria; su valor es la reducción en punta (C5).",
          "- La gestión de excedentes de autogeneración no se cuantifica (pocos hogares; suprimido en C1).",
          "- Las recomendaciones por hogar solo existen en la salida protegida (D-014)."]
    return "\n".join(L) + "\n", sup


def ejecutar_c4(rutas, confirmado=False, sha_esperado=SHA256_ZIP_INVENTARIO, marca=None, raiz_salidas=RAIZ_C4):
    if not confirmado:
        raise ErrorETL("C4 bloqueado: falta --confirmo-ejecucion-local (D-010, D-018).")
    sha = verificar_zip(rutas.zip_original, sha_esperado)
    ext = {x.name: x for x in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
    datos = lecturas_por_hogar(leer_csv(ext["consumos.csv"]))
    aptos = [s for s in analizar_c1(datos)["senales"] if s.apto_segmentacion]
    filas = filas_hogar(aptos)
    tarifas = tarifas_por_hogar(leer_csv(ext["facturas.csv"]))
    recs, umbrales = analizar(filas, tarifas)
    sens = {}
    for esc in (0.5, 1.0, 1.5):
        r_esc, _ = analizar(filas, tarifas, esc)
        _, ocultas, tot = totales(r_esc, len(r_esc))
        sens[esc] = tot
    marca = marca or datetime.now().strftime("%Y%m%d_%H%M%S")
    meta = {"Ejecución": marca, "SHA-256 del ZIP verificado": sha[:16] + "…", "Franja de punta": "18–22 h (supuesto P-04)"}
    texto, sup = render(recs, tarifas, filas, meta, sens)
    verificar_sin_identificadores(texto, set(datos) | set(tarifas))
    verificar_sin_fechas(texto, set())
    d = Path(raiz_salidas) / "resultados"
    d.mkdir(parents=True, exist_ok=True)
    rep = d / f"REPORTE_C4_{marca}.md"
    if rep.exists():
        raise ErrorETL(f"{rep.name} ya existe; no se sobrescribe.")
    rep.write_text(texto, encoding="utf-8")
    carpeta = carpeta_nueva(Path(raiz_salidas) / "salidas_protegidas", marca)
    with open(carpeta / "recomendaciones_por_hogar.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["hogar", "prioridad", "accion", "categoria", "kwh_mes", "cop_mes", "kw_punta", "tarifa_cop_kwh"])
        for h, rs in sorted(recs.items()):
            for i, r in enumerate(rs, 1):
                w.writerow([h, i, r.accion.clave, "propuesta del equipo", r.kwh_mes, r.cop_mes, r.kw_punta, tarifas.get(h)])
    return {"reporte": rep, "supresiones": sup, "dir_protegido": carpeta, "recs": recs, "filas": filas, "tarifas": tarifas}
