"""Reglas señal → oportunidad → acción → kWh → COP (C4).

Categoría de TODAS las acciones: **propuesta del equipo**. No son productos oficiales de EPM: no hay
catálogo oficial confirmado (DP-10, P-07). Los porcentajes de ahorro son **supuestos ilustrativos**
documentados (F-13 permite supuestos justificados); se acompañan de sensibilidad (×0,5 y ×1,5).
Tarifa: valor unitario de «Energía activa» (COP/kWh) de las facturas del hogar, sin «Cancelada»
(D-013); supuesto adoptado bajo D-018 sobre la variable económica. La regla 8 de D-011 sigue PENDIENTE:
los valores en COP no se publican en las versiones candidatas.
"""
from dataclasses import dataclass
from statistics import median

DIAS_MES = 30


@dataclass(frozen=True)
class Accion:
    clave: str
    senal: str
    accion: str
    supuesto: str
    reduccion: float  # fracción de la energía objetivo que se reduce (supuesto)


ACCIONES = {
    "carga_base": Accion(
        "carga_base", "Carga base persistente elevada (fracción de carga base ≥ mediana de la muestra)",
        "Revisar equipos de operación continua: refrigeración antigua, equipos en reposo, bombas o calentadores",
        "Se reduce un 15 % de la carga base", 0.15),
    "intensidad": Accion(
        "intensidad", "Consumo diario elevado (≥ mediana de la muestra)",
        "Eficiencia en usos habituales: iluminación LED, uso eficiente de electrodomésticos",
        "Se reduce un 5 % del consumo variable (consumo total menos carga base), sin solaparse con la acción de carga base", 0.05),
    "punta": Accion(
        "punta", "Concentración elevada en punta 18–22 h (≥ mediana de la muestra)",
        "Desplazar cargas flexibles (lavado, planchado, carga de equipos) fuera de 18–22 h",
        "Se desplaza un 10 % de la energía de punta a otras horas (no se ahorra energía)", 0.10),
}


@dataclass
class Recomendacion:
    accion: Accion
    kwh_mes: float  # energía ahorrada al mes (0 para el desplazamiento)
    kw_punta: float  # reducción media teórica en la franja de punta (kW); simultaneidad no medida
    cop_mes: float  # ahorro económico mensual estimado; None si el hogar no tiene tarifa válida


def tarifa_de_facturas(facturas_hogar):
    """Mediana del valor unitario de «Energía activa» en las facturas del hogar (sin «Cancelada»)."""
    valores = []
    for estado, conceptos in facturas_hogar:
        if estado == "Cancelada" or not conceptos:
            continue
        for c in conceptos:
            if isinstance(c, dict) and str(c.get("concept", "")).strip().lower() in ("energía activa", "energia activa"):
                try:
                    v = float(c.get("unit_value"))
                except (TypeError, ValueError):
                    continue
                if v > 0:
                    valores.append(v)
    return median(valores) if valores else None


def recomendar(fila, umbrales, tarifa, escala=1.0, horas_punta=4):
    """`fila`: dict con consumo_diario_kwh, carga_base_kwh_h, fraccion_base, punta (participación).
    `umbrales`: medianas de la muestra. Devuelve hasta 3 recomendaciones ordenadas por beneficio."""
    recs = []
    cop = (lambda kwh: kwh * tarifa) if tarifa else (lambda kwh: None)
    base_dia = fila["carga_base_kwh_h"] * 24
    if fila["fraccion_base"] >= umbrales["fraccion_base"]:
        a = ACCIONES["carga_base"]
        kwh = base_dia * DIAS_MES * a.reduccion * escala
        recs.append(Recomendacion(a, kwh, fila["carga_base_kwh_h"] * a.reduccion * escala, cop(kwh)))
    if fila["consumo_diario_kwh"] >= umbrales["consumo_diario_kwh"]:
        # Solo el consumo VARIABLE (total − carga base): no se solapa con la acción de carga base.
        a = ACCIONES["intensidad"]
        variable_dia = max(0.0, fila["consumo_diario_kwh"] - base_dia)
        variable_punta_kw = max(0.0, fila["consumo_diario_kwh"] * fila["punta"] / horas_punta - fila["carga_base_kwh_h"])
        kwh = variable_dia * DIAS_MES * a.reduccion * escala
        recs.append(Recomendacion(a, kwh, variable_punta_kw * a.reduccion * escala, cop(kwh)))
    if fila["punta"] >= umbrales["punta"]:
        a = ACCIONES["punta"]
        kw = fila["consumo_diario_kwh"] * fila["punta"] / horas_punta * a.reduccion * escala
        recs.append(Recomendacion(a, 0.0, kw, 0.0))
    # Prioridad: beneficio económico; a igualdad, reducción en punta (orden determinista).
    recs.sort(key=lambda r: (-(r.cop_mes or 0), -r.kwh_mes, -r.kw_punta, r.accion.clave))
    return recs[:3]
