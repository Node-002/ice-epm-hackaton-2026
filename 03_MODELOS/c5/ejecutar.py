"""Orquestación de C5: C1 + C4 (acciones) + C2 (salud de pago) → escenarios ante El Niño (agregado)."""
from datetime import datetime
from pathlib import Path

from etl.carga import ErrorETL, extraer_zip, leer_csv, verificar_zip
from etl.config import SHA256_ZIP_INVENTARIO
from etl.reporte import MIN_HOGARES, SUPRIMIDO, debe_suprimirse, verificar_sin_fechas, verificar_sin_identificadores

from c1.ejecutar import analizar as analizar_c1, lecturas_por_hogar
from c2.ejecutar import construir_facturas
from c2.salud_pago import analizar as analizar_c2
from c4.ejecutar import analizar as analizar_c4, filas_hogar, tarifas_por_hogar, totales

from .nino import ALZAS_SENSIBILIDAD, ALZA_TARIFA, DURACION_MESES, DURACIONES_SENSIBILIDAD, HOGARES_N2, UMBRAL_PROB_MORA, \
    escenario, expansion_n2, expuestos

RAIZ_C5 = Path(__file__).resolve().parent


def render(recs, expo, n, meta):
    sup = []
    L = ["# REPORTE C5 — Estrategia ante El Niño (AGREGADO)", "",
         "> **Estimaciones potenciales** bajo supuestos explícitos, no ahorros observados. Los 22 hogares no "
         "representan a todos los clientes de EPM. Reporte agregado bajo D-010 y D-012.", "",
         "| Campo | Valor |", "|---|---|"] + [f"| {k} | {v} |" for k, v in meta.items()]
    if n < MIN_HOGARES:
        return "\n".join(L + ["", f"Resultados {SUPRIMIDO}."]) + "\n", ["todo"]
    _, ocultas, _ = totales(recs, n)
    L += ["", "## 1. Supuestos del escenario", "",
          f"- Duración del episodio de El Niño: {DURACION_MESES} meses (sensibilidad: 3 y 12).",
          "- Ahorros por acción: los de C4 (propuestas del equipo, supuestos ilustrativos).",
          "- Potencia en punta: suma teórica de reducciones medias en 18–22 h (supuesto P-04), suponiendo "
          "activación simultánea; la simultaneidad no se midió.",
          f"- Alza tarifaria ilustrativa: {ALZA_TARIFA:.0%} sobre la tarifa de «Energía activa».",
          f"- «Grupo definido como expuesto al alza» (supuesto del equipo, no criterio oficial): probabilidad de "
          f"mora de la próxima factura ≥ {UMBRAL_PROB_MORA:.0%} (C2) y consumo diario ≥ mediana. Usa una "
          "probabilidad de mora, no capacidad de pago.",
          f"- Escalamiento N2: {HOGARES_N2:,} hogares hipotéticos con el comportamiento medio de la muestra "
          "(ilustrativo; no es la base de EPM)."]
    if ocultas:
        sup.append("escenario")
        L += ["", f"Escenario agregado {SUPRIMIDO}: alguna acción de C4 se apoya en menos de 5 hogares y el total la revelaría."]
    else:
        L += ["", "## 2. Métricas del entregable E-004 (muestra de 22 hogares, N1)", "",
              "| Duración | kWh ahorrados | GWh ahorrados | kW en punta (suma teórica) | MW en punta (suma teórica) | COP ahorrados |",
              "|---|---|---|---|---|---|"]
        for m in DURACIONES_SENSIBILIDAD:
            e = escenario(recs, m)
            cop = "incompleto (hogares sin tarifa)" if e.cop is None else f"{e.cop:,.0f}"
            L.append(f"| {m} meses | {e.kwh:,.0f} | {e.gwh:.6f} | {e.kw_punta:.2f} | {e.mw_punta:.5f} | {cop} |")
        e6 = escenario(recs)
        n2 = expansion_n2(e6, n)
        L += ["", "## 3. Escenario hipotético de expansión (N2, ilustrativo)", "",
              f"Si {HOGARES_N2:,} hogares se comportaran como la media de la muestra durante {DURACION_MESES} meses: "
              f"**{n2.gwh:.2f} GWh** ahorrados, **{n2.mw_punta:.1f} MW** en la franja de punta (suma teórica, sin "
              f"simultaneidad medida)" + ("" if n2.cop is None else f" y {n2.cop / 1e6:,.0f} millones de COP") +
              ". Es un cálculo ilustrativo, no una estimación de EPM."]
    ne = len(expo)
    visible = ne == 0 or not debe_suprimirse(ne, ne, n, n - ne)
    L += ["", "## 4. Grupo definido como expuesto al alza tarifaria", "",
          f"- Hogares en el grupo (definición del equipo, arriba): {ne if visible else SUPRIMIDO} de {n}."]
    con_coste = [v for v in expo.values() if v is not None]
    nc = len(con_coste)
    if visible and nc >= MIN_HOGARES and not debe_suprimirse(nc, nc, n, n - nc):
        if nc < ne:
            L.append(f"- El coste se calcula sobre los {nc} hogares del grupo con tarifa válida.")
        base = sum(con_coste) / nc / ALZA_TARIFA  # gasto mensual medio en energía activa
        L.append("- Coste adicional medio por hogar del grupo, según el alza supuesta: " +
                 "; ".join(f"{a:.0%} → {base * a:,.0f} COP/mes" for a in ALZAS_SENSIBILIDAD) + ".")
        L.append("- No se publican conteos con otros umbrales: las diferencias entre conteos podrían aislar grupos de "
                 "menos de 5 hogares.")
    if not visible:
        sup.append("expuestos")
    L += ["", "## 5. Clasificación de las métricas de E-004 (D-008)", "",
          "| Métrica | Clasificación | Evidencia y límite |", "|---|---|---|",
          "| GWh ahorrados | **Parcial** | Calculados para los 22 hogares con supuestos ilustrativos de ahorro no validados; "
          "el escalamiento N2 es hipotético |",
          "| MW evitados en punta | **Parcial** | Suma teórica de reducciones medias en una franja supuesta (P-04); "
          "simultaneidad no medida |",
          "| Clientes en riesgo por alza tarifaria | **Parcial** | Definición propia del equipo (P-06 sin respuesta), "
          "basada en probabilidad de mora y consumo, no en capacidad de pago |",
          "", f"## Supresiones ({len(sup)})", ""] + ([f"- {s}" for s in sup] or ["- Ninguna"])
    L += ["", "## Límites", "",
          "- Sin escenario oficial de El Niño, franja de punta ni definición oficial de cliente en riesgo (P-04 a P-06).",
          "- Los porcentajes de ahorro deberían validarse con un piloto con grupo de control antes de usarse para decidir.",
          "- Las cifras por hogar solo existen en salidas protegidas (D-014)."]
    return "\n".join(L) + "\n", sup


def ejecutar_c5(rutas, confirmado=False, sha_esperado=SHA256_ZIP_INVENTARIO, marca=None, raiz_salidas=RAIZ_C5):
    if not confirmado:
        raise ErrorETL("C5 bloqueado: falta --confirmo-ejecucion-local (D-010, D-018).")
    sha = verificar_zip(rutas.zip_original, sha_esperado)
    ext = {x.name: x for x in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
    datos = lecturas_por_hogar(leer_csv(ext["consumos.csv"]))
    aptos = [s for s in analizar_c1(datos)["senales"] if s.apto_segmentacion]
    filas = filas_hogar(aptos)
    t_fac = leer_csv(ext["facturas.csv"])
    tarifas = tarifas_por_hogar(t_fac)
    recs, _ = analizar_c4(filas, tarifas)
    r2 = analizar_c2(construir_facturas(t_fac, leer_csv(ext["dias_mora.csv"]), leer_csv(ext["fecha_pago.csv"])))
    expo = expuestos(filas, r2["proximas"], tarifas)
    marca = marca or datetime.now().strftime("%Y%m%d_%H%M%S")
    texto, sup = render(recs, expo, len(recs), {"Ejecución": marca, "SHA-256 del ZIP verificado": sha[:16] + "…"})
    verificar_sin_identificadores(texto, set(datos) | set(tarifas))
    verificar_sin_fechas(texto, set())
    d = Path(raiz_salidas) / "resultados"
    d.mkdir(parents=True, exist_ok=True)
    rep = d / f"REPORTE_C5_{marca}.md"
    if rep.exists():
        raise ErrorETL(f"{rep.name} ya existe; no se sobrescribe.")
    rep.write_text(texto, encoding="utf-8")
    return {"reporte": rep, "supresiones": sup}
