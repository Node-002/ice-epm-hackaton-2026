"""Orquestación de C2: carga segura, capas A y B, modelos, reporte agregado y salida protegida."""
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from etl.carga import ErrorETL, extraer_zip, leer_csv, verificar_zip
from etl.config import SHA256_ZIP_INVENTARIO
from etl.esquema import a_fecha
from etl.reporte import MIN_HOGARES, SUPRIMIDO, carpeta_nueva, debe_suprimirse, verificar_sin_fechas, \
    verificar_sin_identificadores

from .salud_pago import K, Factura, ParametrosC2, analizar, clasificar_final

RAIZ_C2 = Path(__file__).resolve().parent


def construir_facturas(t_fac, t_mora, t_fp, p=ParametrosC2()):
    col = lambda t, c: t.indice(c)
    # D-011: solo relaciones id_bill → hogar inequívocas (un único hogar no vacío).
    hogares_de_bill = defaultdict(set)
    for f in t_fp.filas:
        hogares_de_bill[f[col(t_fp, "id_bill")].strip()].add(f[col(t_fp, "id_service")].strip())
    claves_fac = defaultdict(int)
    for f in t_fac.filas:
        claves_fac[(f[col(t_fac, "id_service")].strip(), a_fecha(f[col(t_fac, "date_expiration")])[0])] += 1
    mora, enlace = set(), {"enlazados": 0, "sin_hogar_unico": 0, "sin_factura_unica": 0}
    for f in t_mora.filas:
        hs = hogares_de_bill.get(f[col(t_mora, "id_bill")].strip(), set()) - {""}
        d = a_fecha(f[col(t_mora, "due_date")])[0]
        if len(hs) != 1 or d is None:
            enlace["sin_hogar_unico"] += 1
            continue
        h = next(iter(hs))
        if claves_fac[(h, d)] != 1:  # no se propaga la mora a facturas ambiguas
            enlace["sin_factura_unica"] += 1
            continue
        mora.add((h, d))
        enlace["enlazados"] += 1
    construir_facturas.enlace = enlace
    facturas = []
    for f in t_fac.filas:
        fac = Factura(hogar=f[col(t_fac, "id_service")].strip(), E=a_fecha(f[col(t_fac, "date")])[0],
                      V=a_fecha(f[col(t_fac, "date_expiration")])[0], P=a_fecha(f[col(t_fac, "date_payment")])[0],
                      estado=f[col(t_fac, "state")].strip())
        fac.en_mora = (fac.hogar, fac.V) in mora
        clasificar_final(fac, p)
        facturas.append(fac)
    return facturas


def _conteo(n_hogares, total, valor):
    """Muestra `valor` solo si el grupo de hogares que lo origina y su complemento pasan los controles."""
    return valor if not debe_suprimirse(valor, n_hogares, total, total - n_hogares) else SUPRIMIDO


def render(r, meta):
    facturas = r["facturas"]
    hogares = {f.hogar for f in facturas}
    total = len(hogares)
    sup = []

    def c(nombre, fs):
        hh = {f.hogar for f in fs}
        v = _conteo(len(hh), total, len(fs))
        if v == SUPRIMIDO:
            sup.append(nombre)
        return v

    L = ["# REPORTE C2 — Salud de pago (AGREGADO)", "",
         "> Indicador independiente del ICE (D-015). Metodología DP-04 v5 (D-018). Reporte agregado bajo D-010 y "
         "D-012: sin identificadores ni fechas; solo resultados de grupos de al menos 5 hogares.", "",
         "| Campo | Valor |", "|---|---|"] + [f"| {k} | {v} |" for k, v in meta.items()]
    L += ["", "## 1. Clasificación final de las facturas (capa B)", "", "| Categoría | Facturas |", "|---|---|"]
    cats = ("Negativa", "Positiva", "No observable", "AMB-K", "FUERA-D013", "CAL")
    grupos = {cat: [f for f in facturas if f.categoria == cat] for cat in cats}
    ocultas = {cat for cat, fs in grupos.items()
               if _conteo(len({f.hogar for f in fs}), total, len(fs)) == SUPRIMIDO}

    def hogares_ocultos():
        return {f.hogar for cat in ocultas for f in grupos[cat]}
    # El total de facturas es público (DIC): nunca una sola celda oculta, y las ocultas deben sumar
    # al menos 5 hogares; si no, se ocultan más celdas visibles (la menor primero).
    while ocultas and (len(ocultas) == 1 or 0 < len(hogares_ocultos()) < MIN_HOGARES):
        visibles = sorted((len(grupos[cat]), cat) for cat in cats if cat not in ocultas and grupos[cat])
        if not visibles:
            break
        ocultas.add(visibles[0][1])
    for cat in cats:
        if cat in ocultas:
            sup.append("categoria_" + cat)
        L.append(f"| {cat} | {SUPRIMIDO if cat in ocultas else len(grupos[cat])} |")
    clasificadas = [f for f in facturas if f.clase is not None]
    tasa = (sum(f.clase for f in clasificadas) / len(clasificadas)) if clasificadas else None
    hh_cl = {f.hogar for f in clasificadas}
    # La proporción permite despejar los conteos de positivas y negativas: si alguno está suprimido, se suprime.
    sup_clases = any(s in sup for s in ("categoria_Negativa", "categoria_Positiva"))
    tasa_txt = (SUPRIMIDO if sup_clases else _conteo(len(hh_cl), total, f"{100 * tasa:.1f} %")) if tasa is not None else "—"
    if tasa_txt == SUPRIMIDO:
        sup.append("proporcion_mora")
    L += ["", f"Proporción de facturas en mora (pagadas tarde o vencidas sin pago), sobre las clasificadas: "
              f"{tasa_txt} (descriptivo)."]

    en = getattr(construir_facturas, "enlace", None)
    if en:
        L += ["", f"Enlace de la mora (D-011): registros enlazados a una factura única {en['enlazados']}; "
                  f"sin hogar único {en['sin_hogar_unico']}; sin factura única {en['sin_factura_unica']} (no se propagan)."]
    L += ["", "## 2. Validación temporal (corte C fijado antes de ver resultados)", "", "| Indicador | Valor |", "|---|---|"]
    tr_h = {f.hogar for f in r["train"]}
    pos_h = {f.hogar for f, y in zip(r["train"], r["y_train"]) if y == 1}
    neg_h = {f.hogar for f, y in zip(r["train"], r["y_train"]) if y == 0}
    pi_ok = r["pi"] is not None and all(
        not debe_suprimirse(len(g), len(g), total, total - len(g)) for g in (pos_h, neg_h))
    pi_txt = f"{100 * r['pi']:.1f} %" if pi_ok else (SUPRIMIDO if r["pi"] is not None else None)
    if pi_txt == SUPRIMIDO:
        sup.append("prevalencia")
    ev_h = {f.hogar for f in r["evalu"]}
    L += [f"| Facturas de entrenamiento | {c('train', r['train'])} |",
          f"| Hogares en entrenamiento | {_conteo(len(tr_h), total, len(tr_h))} |",
          f"| Facturas de evaluación | {c('evaluacion', r['evalu'])} |",
          f"| Hogares en evaluación | {_conteo(len(ev_h), total, len(ev_h))} |",
          f"| Hogares con facturas en mora en evaluación | "
          f"{_conteo(len(r['hogares_pos_eval']), total, len(r['hogares_pos_eval']))} |",
          f"| Prevalencia de entrenamiento (π) | {pi_txt or '—'} |",
          f"| ¿Suficiencia mínima para un modelo (DP-04 §9)? | "
          f"{('Sí' if r['suficiente'] else 'No') if _conteo(len(r['hogares_pos_eval']), total, 1) != SUPRIMIDO else SUPRIMIDO} |"]
    publicable = len(ev_h) >= MIN_HOGARES and not debe_suprimirse(len(ev_h), len(ev_h), total, total - len(ev_h))
    L += ["", "| Modelo | Brier (evaluación) |", "|---|---|"]
    for m, nombre in (("B0", "B0 — prevalencia"), ("B1", "B1 — historial del hogar suavizado"),
                      ("M", "M — regresión logística (H3, H1)")):
        v = r["briers"].get(m)
        L.append(f"| {nombre} | {SUPRIMIDO if not publicable else ('no ajustado' if v is None else f'{v:.4f}')} |")
    L += ["", f"**Modelo elegido por la regla (el más simple salvo mejora en Brier):** {r['elegido'] or 'ninguno'}."]
    estado = ("Parcial: el modelo supervisado supera a los baselines en un único corte temporal "
              "(comparación exploratoria; no demuestra estabilidad)" if r["elegido"] == "M" and r["suficiente"] else
              "Parcial (baseline del historial del hogar con validación limitada)" if r["elegido"] == "B1" else
              "No alcanzado (solo la prevalencia: ningún modelo aporta señal predictiva)")
    L += [f"**Clasificación de C2 (D-008):** {estado}."]

    probs = list(r["proximas"].values())
    if len(probs) >= MIN_HOGARES:
        bandas = {"baja (< 10 %)": [x for x in probs if x < 0.10], "media (10–30 %)": [x for x in probs if 0.10 <= x < 0.30],
                  "alta (≥ 30 %)": [x for x in probs if x >= 0.30]}
        from c1.reporte_c1 import segmentos_suprimidos
        etq = [0 if x < 0.10 else 1 if x < 0.30 else 2 for x in probs]
        ocultos = segmentos_suprimidos(etq, len(probs))
        L += ["", "## 3. Probabilidad de mora de la próxima factura (por hogar, solo agregada)", "",
              f"- Media: {100 * sum(probs) / len(probs):.1f} %", ""]
        for i, (nombre, xs) in enumerate(bandas.items()):
            if i in ocultos:
                sup.append(f"banda_{i}")
            L.append(f"- Hogares con probabilidad {nombre}: {SUPRIMIDO if i in ocultos else len(xs)}")
    L += ["", f"## Supresiones ({len(sup)})", ""] + ([f"- {s}" for s in sup] or ["- Ninguna"])
    L += ["", "## Límites", "", "- 22 hogares y pocos casos: validación exploratoria, sin generalizar.",
          "- T0, corte C y suavizado son supuestos fijados antes de ver resultados (D-018).",
          "- Las facturas «Cancelada» no se usan como etiqueta (D-013); sus escenarios S1 y S2 no se calcularon.",
          "- Las probabilidades por hogar solo existen en la salida protegida (D-014)."]
    return "\n".join(L) + "\n", sup


def ejecutar_c2(rutas, confirmado=False, sha_esperado=SHA256_ZIP_INVENTARIO, marca=None, p=ParametrosC2(),
                raiz_salidas=RAIZ_C2):
    if not confirmado:
        raise ErrorETL("C2 bloqueado: falta --confirmo-ejecucion-local (D-010, D-018).")
    sha = verificar_zip(rutas.zip_original, sha_esperado)
    ext = {x.name: x for x in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
    for n in ("facturas.csv", "dias_mora.csv", "fecha_pago.csv"):
        if n not in ext:
            raise ErrorETL(f"Falta {n} en el ZIP.")
    facturas = construir_facturas(leer_csv(ext["facturas.csv"]), leer_csv(ext["dias_mora.csv"]),
                                  leer_csv(ext["fecha_pago.csv"]), p)
    r = analizar(facturas, p)
    marca = marca or datetime.now().strftime("%Y%m%d_%H%M%S")
    meta = {"Ejecución": marca, "SHA-256 del ZIP verificado": sha[:16] + "…", "Tolerancia T (días)": p.tolerancia_dias,
            "Corte de entrenamiento C": "primer día de abril del último año del periodo", "Suavizado a": p.suavizado}
    texto, sup = render(r, meta)
    ids = {f.hogar for f in facturas}
    verificar_sin_identificadores(texto, ids)
    verificar_sin_fechas(texto, set())
    d = Path(raiz_salidas) / "resultados"
    d.mkdir(parents=True, exist_ok=True)
    rep = d / f"REPORTE_C2_{marca}.md"
    if rep.exists():
        raise ErrorETL(f"{rep.name} ya existe; no se sobrescribe.")
    rep.write_text(texto, encoding="utf-8")
    carpeta = carpeta_nueva(Path(raiz_salidas) / "salidas_protegidas", marca)
    with open(carpeta / "salud_pago_por_hogar.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["hogar", "modelo", "probabilidad_proxima_factura", "facturas_clasificadas", "facturas_en_mora"])
        cuenta = defaultdict(lambda: [0, 0])
        for f in facturas:
            if f.clase is not None:
                cuenta[f.hogar][0] += 1
                cuenta[f.hogar][1] += f.clase
        for h in sorted(ids):
            w.writerow([h, r["elegido"], r["proximas"].get(h, ""), *cuenta[h]])
    return {"reporte": rep, "supresiones": sup, "dir_protegido": carpeta, "elegido": r["elegido"]}
