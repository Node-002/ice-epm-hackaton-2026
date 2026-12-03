"""Escenarios ante El Niño a partir de las recomendaciones de C4 y la salud de pago de C2.

Supuestos (D-018; F-13 y F-14 permiten supuestos explícitos y justificados):
- Duración del escenario de El Niño: 6 meses (sensibilidad: 3 y 12). No hay escenario oficial (P-05).
- Potencia en punta: SUMA TEÓRICA de las reducciones medias de cada hogar en la franja 18–22 h
  (P-04, supuesto), suponiendo que todas las acciones se aplican a la vez. La simultaneidad no se midió:
  no es la reducción del pico máximo ni una demanda coincidente demostrada.
- Alza tarifaria del escenario: 15 % sobre la tarifa de «Energía activa» (sin fuente oficial; ilustrativo).
- Hogar «expuesto al alza» (definición explícita): probabilidad de mora de su próxima factura ≥ 30 % (C2)
  y consumo diario ≥ mediana de la muestra.
- Escalamiento N2 (hipotético e ilustrativo, F-14): 100.000 hogares que se comportaran como la media
  de la muestra. NO es una estimación de la base de clientes de EPM (N3 no se promete).
"""
from dataclasses import dataclass
from statistics import median

DURACION_MESES = 6
DURACIONES_SENSIBILIDAD = (3, 6, 12)
ALZA_TARIFA = 0.15
ALZAS_SENSIBILIDAD = (0.10, 0.15, 0.20)
UMBRAL_PROB_MORA = 0.30
HOGARES_N2 = 100_000


@dataclass
class Escenario:
    meses: int
    kwh: float
    gwh: float
    kw_punta: float
    mw_punta: float
    cop: float


def escenario(recs, meses=DURACION_MESES):
    kwh_mes = sum(r.kwh_mes for rs in recs.values() for r in rs)
    kw = sum(r.kw_punta for rs in recs.values() for r in rs)
    cops = [r.cop_mes for rs in recs.values() for r in rs if r.kwh_mes > 0]
    # Si falta la tarifa de alguna acción con ahorro de energía, el COP total queda incompleto: None.
    cop = None if any(c is None for c in cops) else sum(cops) * meses
    return Escenario(meses, kwh_mes * meses, kwh_mes * meses / 1e6, kw, kw / 1000, cop)


def expansion_n2(esc, n_muestra, n_objetivo=HOGARES_N2):
    factor = n_objetivo / n_muestra
    return Escenario(esc.meses, esc.kwh * factor, esc.gwh * factor, esc.kw_punta * factor, esc.mw_punta * factor,
                     None if esc.cop is None else esc.cop * factor)


def expuestos(filas, prob_mora, tarifas, alza=ALZA_TARIFA, umbral=UMBRAL_PROB_MORA):
    """Grupo expuesto (solo mora y consumo) → coste mensual adicional con el alza, o None sin tarifa válida."""
    med = median(f["consumo_diario_kwh"] for f in filas.values())
    out = {}
    for h, f in filas.items():
        p = prob_mora.get(h)
        if p is not None and p >= umbral and f["consumo_diario_kwh"] >= med:
            out[h] = f["consumo_diario_kwh"] * 30 * tarifas[h] * alza if tarifas.get(h) else None
    return out
