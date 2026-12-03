"""Cálculo del ICE (C3) a partir de las señales de C1.

Orientación (DP-01: supuesto adoptado bajo D-018, pendiente de aprobación del usuario): **100 = comportamiento energético observable más favorable**
dentro de la muestra (menor intensidad, menor fracción de carga base, menor concentración en punta y
mayor estabilidad). Cada subíndice = 100 × (1 − rango percentil medio de la métrica cruda), es decir,
relativo a los hogares analizados. ICE = media de los cuatro subíndices (pesos iguales). No mide
confort, ocupación, número de personas ni eficiencia de los equipos.
"""
from dataclasses import dataclass, field
from statistics import mean

# Franja de punta (P-04 sin respuesta oficial): SUPUESTO documentado, 18–22 h (horas de inicio 18, 19,
# 20 y 21), coherente con la figura del reto (pico hacia las 8 p. m.). Sensibilidad: 19–23 h.
PUNTA = (18, 19, 20, 21)
PUNTA_ALTERNATIVA = (19, 20, 21, 22)

SUBINDICES = {
    # nombre: (función que extrae la métrica cruda de las señales, descripción)
    "intensidad": (lambda s, punta: s.consumo_diario_kwh, "Consumo diario medio (kWh/día)"),
    "carga_base": (lambda s, punta: s.fraccion_base, "Fracción del consumo diario que es carga base"),
    "punta": (lambda s, punta: sum(s.perfil[h] for h in punta), "Participación del consumo en la franja de punta"),
    "estabilidad": (lambda s, punta: s.cv_diario, "Variabilidad diaria (coeficiente de variación)"),
}
PESOS_BASE = {k: 0.25 for k in SUBINDICES}


def rango_percentil(valores):
    """Rango percentil medio en [0, 1] (empates con rango promedio). Un solo valor → 0,5."""
    n = len(valores)
    if n == 1:
        return [0.5]
    orden = sorted(range(n), key=lambda i: valores[i])
    rangos = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and valores[orden[j + 1]] == valores[orden[i]]:
            j += 1
        r = (i + j) / 2
        for k in range(i, j + 1):
            rangos[orden[k]] = r / (n - 1)
        i = j + 1
    return rangos


@dataclass
class ResultadoICE:
    hogares: list
    crudos: dict  # subíndice -> lista de métricas crudas
    subindices: dict  # subíndice -> lista de puntajes 0–100
    ice: list
    pesos: dict = field(default_factory=lambda: dict(PESOS_BASE))


def calcular(senales, punta=PUNTA, pesos=None):
    """`senales`: hogares aptos de C1 (con todas las métricas definidas)."""
    pesos = pesos or PESOS_BASE
    hogares = [s.hogar for s in senales]
    crudos = {k: [f(s, punta) for s in senales] for k, (f, _) in SUBINDICES.items()}
    sub = {k: [100 * (1 - r) for r in rango_percentil(v)] for k, v in crudos.items()}
    total = sum(pesos.values())
    ice = [sum(pesos[k] * sub[k][i] for k in pesos) / total for i in range(len(hogares))]
    return ResultadoICE(hogares, crudos, sub, ice, dict(pesos))


def spearman(a, b):
    ra, rb = rango_percentil(a), rango_percentil(b)
    ma, mb = mean(ra), mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else None


def sensibilidad(senales, base):
    """Variantes de pesos y de franja de punta frente al ICE base: correlación de rangos y cambio
    máximo de posición (en puestos). Resultados agregados."""
    variantes = {}
    for quitar in SUBINDICES:
        pesos = {k: (0 if k == quitar else 1) for k in SUBINDICES}
        variantes[f"sin {quitar}"] = calcular(senales, pesos=pesos)
    variantes["intensidad doble"] = calcular(senales, pesos={**{k: 1 for k in SUBINDICES}, "intensidad": 2})
    variantes["punta 19–23 h"] = calcular(senales, punta=PUNTA_ALTERNATIVA)
    n = len(base.ice)
    pos = lambda v: {h: r for h, r in zip(base.hogares, rango_percentil(v))}
    pb = pos(base.ice)
    salida = {}
    for nombre, r in variantes.items():
        pv = pos(r.ice)
        salida[nombre] = (spearman(base.ice, r.ice), max(abs(pb[h] - pv[h]) for h in pb) * (n - 1))
    return salida
