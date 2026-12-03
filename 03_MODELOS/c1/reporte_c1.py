"""Reporte AGREGADO de C1 con los controles de D-010 y D-012 (vía etl.reporte.debe_suprimirse).

Solo se publican medias de grupos de al menos 5 hogares, con supresión complementaria sobre los
tamaños de segmento. Un segmento suprimido no muestra ni su tamaño, ni su nombre, ni sus medias.
No hay identificadores, fechas, mínimos ni máximos individuales.
"""
from statistics import mean

from etl.reporte import MIN_HOGARES, SUPRIMIDO, debe_suprimirse

from .config_c1 import BLOQUES
from .segmentacion import ari


def _pct(x):
    return "—" if x is None else f"{100 * x:.1f} %"


def _num(x, dec=1):
    return "—" if x is None else f"{x:.{dec}f}"


def _conteo(n, base):
    """Conteo de hogares publicable o SUPRIMIDO (incluye complemento base − n)."""
    return n if not debe_suprimirse(n, n, base, base - n) else SUPRIMIDO


def segmentos_suprimidos(etiquetas, total):
    """Supresión complementaria sobre la PARTICIÓN de segmentos (D-010, D-012).

    1. Se suprime todo segmento con menos de 5 hogares, o cuyo complemento (total − tamaño) tenga 1 a 4.
    2. Como los tamaños visibles y el total permiten deducir por resta la suma de los suprimidos,
       mientras esa suma esté entre 1 y 4 se suprime además el segmento visible más pequeño.
    Devuelve el conjunto de segmentos a suprimir.
    """
    tamanos = {g: etiquetas.count(g) for g in set(etiquetas)}
    ocultos = {g for g, n in tamanos.items() if debe_suprimirse(n, n, total, total - n)}
    while 0 < sum(tamanos[g] for g in ocultos) < MIN_HOGARES:
        visibles = sorted((n, g) for g, n in tamanos.items() if g not in ocultos)
        if not visibles:
            break
        ocultos.add(visibles[0][1])
    return ocultos


def _media(valores):
    valores = [v for v in valores if v is not None]
    return mean(valores) if len(valores) >= MIN_HOGARES else None


def _medias_grupo(senales):
    return {
        "consumo_diario_kwh": _media(s.consumo_diario_kwh for s in senales),
        "fraccion_base": _media(s.fraccion_base for s in senales),
        "cv_diario": _media(s.cv_diario for s in senales),
        "cv_mensual": _media(s.cv_mensual for s in senales),
        **{b: _media(s.bloques.get(b) for s in senales) for b in BLOQUES},
    }


def _perfil_medio(perfiles):
    perfiles = [p for p in perfiles if p]
    if len(perfiles) < MIN_HOGARES:
        return None
    return [mean(p[h] for p in perfiles) for h in range(24)]


def _sensibilidad(resultado, sens):
    """Comparación agregada con el análisis SIN excluir corridas de cero (D-017)."""
    def resumen(r):
        aptos = [s for s in r["senales"] if s.apto_segmentacion]
        e = r["segmentacion"].elegido
        etiquetas = {s.hogar: et for s, et in zip(aptos, e.etiquetas)} if e else {}
        return aptos, e, etiquetas
    a1, e1, et1 = resumen(resultado)
    a2, e2, et2 = resumen(sens)
    total = len(resultado["senales"])
    afectados = sum(1 for s in resultado["senales"] if s.horas_excluidas_corrida_cero)
    cabecera = ["", "## 5. Sensibilidad: sin excluir corridas de cero (D-017)", ""]
    if afectados == 0:
        return cabecera + ["- Ningún hogar tiene corridas de cero: ambos análisis son idénticos."]
    if debe_suprimirse(afectados, afectados, total, total - afectados):
        # Las diferencias entre ambos análisis se deben solo a los hogares afectados: si son menos de
        # 5 (o su complemento lo es), compararlas revelaría información de un grupo pequeño.
        return cabecera + [f"- Comparación {SUPRIMIDO}: los hogares afectados por la exclusión no superan los controles de D-010."]
    # Las medias y el ARI de cada análisis se calculan sobre sus hogares aptos. Si la exclusión cambia la
    # aptitud de 1 a 4 hogares, la diferencia entre análisis revelaría información de ese grupo pequeño.
    cambian = {s.hogar for s in a1} ^ {s.hogar for s in a2}
    if len(cambian) and debe_suprimirse(len(cambian), len(cambian), total, total - len(cambian)):
        return cabecera + [f"- Comparación {SUPRIMIDO}: la exclusión cambia la aptitud de menos de 5 hogares."]
    comunes = sorted(set(et1) & set(et2))
    acuerdo = ari([et1[h] for h in comunes], [et2[h] for h in comunes]) if len(comunes) >= 5 else None
    g1, g2 = _medias_grupo(a1), _medias_grupo(a2)
    return cabecera + [
            "| Indicador | Con exclusión (principal) | Sin exclusión |", "|---|---|---|",
            f"| k elegido | {e1.k if e1 else 'ninguno'} | {e2.k if e2 else 'ninguno'} |",
            f"| Consumo diario medio (kWh/día) | {_num(g1['consumo_diario_kwh'])} | {_num(g2['consumo_diario_kwh'])} |",
            f"| Fracción de carga base media | {_pct(g1['fraccion_base'])} | {_pct(g2['fraccion_base'])} |",
            f"| Variabilidad diaria media | {_num(g1['cv_diario'], 2)} | {_num(g2['cv_diario'], 2)} |",
            "", f"Acuerdo entre las dos segmentaciones (ARI sobre los hogares segmentados en ambas): "
            f"{_num(acuerdo, 2) if acuerdo is not None else 'no calculable'}."]


def render(resultado, meta, sensibilidad=None):
    senales = resultado["senales"]
    aptos = [s for s in senales if s.apto_segmentacion]
    n_total, n_aptos = len(senales), len(aptos)
    seg = resultado["segmentacion"]
    supresiones = []

    def cont(nombre, n, base):
        v = _conteo(n, base)
        if v == SUPRIMIDO:
            supresiones.append(nombre)
        return v

    L = ["# REPORTE C1 — Perfiles y segmentación (AGREGADO)", "",
         "> Reporte agregado bajo D-010 y D-012: sin identificadores, fechas ni valores de hogares individuales. "
         "Solo medias de grupos de al menos 5 hogares; supresión complementaria en los tamaños de segmento.", "",
         "| Campo | Valor |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in meta.items()]

    L += ["", "## 1. Cobertura", "", "| Indicador | Valor |", "|---|---|",
          f"| Hogares con lecturas | {_conteo(n_total, n_total) if n_total >= MIN_HOGARES else SUPRIMIDO} |",
          f"| Hogares aptos para segmentar | {cont('hogares_aptos', n_aptos, n_total)} |",
          f"| Hogares con horas excluidas por corridas de cero | "
          f"{cont('hogares_con_corridas_cero', sum(1 for s in senales if s.horas_excluidas_corrida_cero), n_total)} |",
          f"| Hogares con lecturas duplicadas (se conserva la primera) | "
          f"{cont('hogares_con_duplicados', sum(1 for s in senales if s.lecturas_duplicadas), n_total)} |",
          f"| Hogares con inyección (autogeneración) | "
          f"{cont('hogares_con_inyeccion', sum(1 for s in senales if s.fraccion_horas_inyeccion), n_total)} |"]

    g = _medias_grupo(aptos)
    L += ["", "## 2. Señales medias de los hogares aptos", "", "| Señal | Media |", "|---|---|",
          f"| Consumo diario (kWh/día) | {_num(g['consumo_diario_kwh'])} |",
          f"| Fracción de carga base (carga base × 24 / consumo diario) | {_pct(g['fraccion_base'])} |",
          f"| Variabilidad diaria (coeficiente de variación) | {_num(g['cv_diario'], 2)} |",
          f"| Variabilidad mensual (coeficiente de variación) | {_num(g['cv_mensual'], 2)} |"]
    L += [f"| Participación {b.replace('_', ' ')} | {_pct(g[b])} |" for b in BLOQUES]

    for titulo, attr in (("todos los días", "perfil"), ("días laborables", "perfil_laborable"),
                         ("fines de semana", "perfil_fin_semana")):
        pm = _perfil_medio(getattr(s, attr) for s in aptos)
        L += ["", f"### Perfil horario medio — {titulo} (participación por hora)", ""]
        if pm is None:
            L.append(f"- {SUPRIMIDO}")
            supresiones.append(f"perfil_{attr}")
        else:
            L += ["| Hora | " + " | ".join(str(h) for h in range(24)) + " |",
                  "|---|" + "---|" * 24,
                  "| % | " + " | ".join(f"{100 * v:.1f}" for v in pm) + " |"]

    L += ["", "## 3. Comparación de números de segmentos (no se fuerza ninguno)", "",
          "| k | Silueta | Estabilidad (ARI medio) |", "|---|---|---|"]
    for c in seg.candidatos:
        L.append(f"| {c.k} | {_num(c.silueta, 2)} | {_num(c.estabilidad, 2)} |")
    L += ["", f"**Decisión de la regla:** {seg.motivo}"]

    if seg.elegido is not None:
        e = seg.elegido
        nombres = resultado["nombres"]
        L += ["", f"## 4. Segmentos con k = {e.k}", ""]
        ocultos = segmentos_suprimidos(e.etiquetas, n_aptos)
        for gid in sorted(set(e.etiquetas)):
            miembros = [s for s, et in zip(aptos, e.etiquetas) if et == gid]
            tam = len(miembros)
            if gid in ocultos:
                tam = SUPRIMIDO
                supresiones.append(f"segmento_{gid + 1}_tamano")
            if tam == SUPRIMIDO:
                L += [f"### Segmento {gid + 1}: {SUPRIMIDO}", ""]
                continue
            m = _medias_grupo(miembros)
            pm = _perfil_medio(s.perfil for s in miembros)
            L += [f"### Segmento {gid + 1}: {nombres[gid]}", "", f"- Hogares: {tam}",
                  f"- Consumo diario medio: {_num(m['consumo_diario_kwh'])} kWh/día",
                  f"- Fracción de carga base: {_pct(m['fraccion_base'])}",
                  f"- Variabilidad diaria: {_num(m['cv_diario'], 2)}",
                  "- Participación por bloque: " + "; ".join(f"{b.replace('_', ' ')} {_pct(m[b])}" for b in BLOQUES)]
            if pm:
                L += ["- Perfil horario medio (%): " + " · ".join(f"{h}h {100 * v:.1f}" for h, v in enumerate(pm))]
            L.append("")

    etq_r, nom_r = resultado.get("reglas", ([], {}))
    if etq_r:
        L += ["", "## 4b. Segmento energético por reglas (carga base y concentración nocturna)", "",
              "> Clasificación interpretable por dos ejes divididos por la mediana de la muestra. Se usa porque la "
              "segmentación no supervisada no fue estable (o como complemento). No es una segmentación estadística.", ""]
        ocultos_r = segmentos_suprimidos(etq_r, n_aptos)
        for gid in sorted(set(etq_r)):
            miembros = [s for s, et in zip(aptos, etq_r) if et == gid]
            if gid in ocultos_r:
                supresiones.append(f"segmento_reglas_{gid + 1}")
                L += [f"- Segmento {gid + 1}: {SUPRIMIDO}"]
                continue
            m = _medias_grupo(miembros)
            L += [f"- **{nom_r[gid]}:** {len(miembros)} hogares · consumo {_num(m['consumo_diario_kwh'])} kWh/día · "
                  f"carga base {_pct(m['fraccion_base'])} · noche 18–24 h {_pct(m['noche_18_24'])} · "
                  f"variabilidad {_num(m['cv_diario'], 2)}"]

    if sensibilidad is not None:
        L += _sensibilidad(resultado, sensibilidad)

    L += ["", f"## Supresiones ({len(supresiones)})", ""]
    L += [f"- {s}" for s in supresiones] or ["- Ninguna"]
    L += ["", "## Límites", "",
          "- Son **señales** de comportamiento observadas en lecturas horarias; no identifican electrodomésticos ni usos finales.",
          "- Los parámetros (corridas de cero, días completos, bloques, k, estabilidad) son supuestos metodológicos de METODO_C1.md, pendientes de verificación del usuario.",
          "- Los días laborables no excluyen festivos.",
          "- Resultados válidos solo para los hogares analizados; no representan a todos los clientes de EPM."]
    return "\n".join(L) + "\n", supresiones
