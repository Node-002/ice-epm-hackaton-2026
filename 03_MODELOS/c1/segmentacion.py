"""Segmentación no supervisada de hogares (C1): k-means con estandarización, silueta y estabilidad.

Implementación propia con la biblioteca estándar (22 hogares: el coste es mínimo). Reproducible
con semilla fija. No fuerza ningún k: si ningún k es estable, no se presentan segmentos.
"""
import math
import random
from collections import Counter
from dataclasses import dataclass
from statistics import mean, pstdev

from .config_c1 import ParametrosC1


def estandarizar(matriz):
    columnas = list(zip(*matriz))
    medias = [mean(c) for c in columnas]
    desv = [pstdev(c) or 1.0 for c in columnas]
    return [[(x - m) / d for x, m, d in zip(fila, medias, desv)] for fila in matriz], medias, desv


def _d2(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def _kmeans_una(puntos, k, rng, iter_max=100):
    # Inicialización k-means++
    centros = [list(rng.choice(puntos))]
    while len(centros) < k:
        d = [min(_d2(p, c) for c in centros) for p in puntos]
        total = sum(d)
        if total == 0:
            centros.append(list(rng.choice(puntos)))
            continue
        r, acum = rng.random() * total, 0.0
        for p, di in zip(puntos, d):
            acum += di
            if acum >= r:
                centros.append(list(p))
                break
    etiquetas = None
    for _ in range(iter_max):
        nuevas = [min(range(k), key=lambda j: _d2(p, centros[j])) for p in puntos]
        if nuevas == etiquetas:
            break
        reubicado = False
        for j in range(k):
            miembros = [p for p, e in zip(puntos, nuevas) if e == j]
            if miembros:
                centros[j] = [mean(c) for c in zip(*miembros)]
            else:
                # Grupo vacío: se reubica en el punto más alejado de su centro asignado.
                lejano = max(range(len(puntos)), key=lambda i: _d2(puntos[i], centros[nuevas[i]]))
                centros[j] = list(puntos[lejano])
                reubicado = True
        etiquetas = None if reubicado else nuevas  # tras reubicar, fuerza otra iteración
    if etiquetas is None:  # terminó tras reubicar un grupo vacío: asignación final
        etiquetas = [min(range(k), key=lambda j: _d2(p, centros[j])) for p in puntos]
    inercia = sum(_d2(p, centros[e]) for p, e in zip(puntos, etiquetas))
    return etiquetas, inercia


def kmeans(puntos, k, reinicios, semilla):
    """Mejor solución (menor inercia) entre `reinicios` ejecuciones; etiquetas canónicas
    (numeradas por orden de primera aparición) para que el resultado sea determinista."""
    rng = random.Random(semilla)
    mejor = min((_kmeans_una(puntos, k, rng) for _ in range(reinicios)), key=lambda x: x[1])
    mapa = {}
    canon = [mapa.setdefault(e, len(mapa)) for e in mejor[0]]
    return canon, mejor[1]


def silueta(puntos, etiquetas):
    """Silueta media. Con un solo grupo o grupos unitarios, los puntos aislados valen 0."""
    grupos = set(etiquetas)
    if len(grupos) < 2:
        return None
    valores = []
    for i, p in enumerate(puntos):
        propio = [math.sqrt(_d2(p, q)) for j, q in enumerate(puntos) if j != i and etiquetas[j] == etiquetas[i]]
        if not propio:
            valores.append(0.0)
            continue
        a = mean(propio)
        b = min(mean(math.sqrt(_d2(p, q)) for j, q in enumerate(puntos) if etiquetas[j] == g)
                for g in grupos if g != etiquetas[i])
        valores.append((b - a) / max(a, b) if max(a, b) > 0 else 0.0)
    return mean(valores)


def ari(x, y):
    """Índice de Rand ajustado entre dos particiones de los mismos elementos."""
    n = len(x)
    if n < 2:
        return None
    pares = lambda m: m * (m - 1) / 2
    cont = Counter(zip(x, y))
    suma_ij = sum(pares(v) for v in cont.values())
    suma_a = sum(pares(v) for v in Counter(x).values())
    suma_b = sum(pares(v) for v in Counter(y).values())
    esperado = suma_a * suma_b / pares(n)
    maximo = (suma_a + suma_b) / 2
    return 1.0 if maximo == esperado else (suma_ij - esperado) / (maximo - esperado)


def estabilidad(puntos, etiquetas, k, p):
    """ARI medio entre la solución completa y soluciones sobre remuestreos de hogares (sin reemplazo)."""
    rng = random.Random(p.semilla + k)
    n = len(puntos)
    m = max(k + 1, int(round(p.fraccion_remuestreo * n)))
    valores = []
    for b in range(p.remuestreos):
        idx = sorted(rng.sample(range(n), m))
        sub, _ = kmeans([puntos[i] for i in idx], k, max(5, p.reinicios // 5), p.semilla + 1000 * k + b)
        valores.append(ari([etiquetas[i] for i in idx], sub))
    return mean(valores)


@dataclass
class ResultadoK:
    k: int
    etiquetas: list
    silueta: float
    estabilidad: float
    tamanos: list
    todos_ge_minimo: bool


@dataclass
class Segmentacion:
    candidatos: list  # ResultadoK por cada k comparado
    elegido: ResultadoK  # None si ningún k es estable
    motivo: str


def segmentar(puntos, p=ParametrosC1(), min_hogares=5):
    """Compara los k de `p.ks` y elige según la regla documentada en METODO_C1.md:
    (1) solo k con estabilidad ≥ umbral; (2) entre ellos, preferir los que tienen todos los
    segmentos con ≥ min_hogares (describibles bajo D-010); (3) mayor silueta; (4) empate → menor k."""
    z, _, _ = estandarizar(puntos)
    candidatos = []
    for k in p.ks:
        if k >= len(z):
            continue
        etiquetas, _ = kmeans(z, k, p.reinicios, p.semilla + k)
        if len(set(etiquetas)) != k:
            continue  # menos grupos efectivos que k (p. ej., puntos idénticos): el candidato no vale
        tamanos = sorted(Counter(etiquetas).values(), reverse=True)
        candidatos.append(ResultadoK(k, etiquetas, silueta(z, etiquetas), estabilidad(z, etiquetas, k, p),
                                     tamanos, min(tamanos) >= min_hogares))
    estables = [c for c in candidatos if c.estabilidad is not None and c.estabilidad >= p.umbral_estabilidad]
    if not estables:
        return Segmentacion(candidatos, None, "Ningún k alcanzó la estabilidad mínima: no se presentan segmentos.")
    describibles = [c for c in estables if c.todos_ge_minimo]
    grupo = describibles or estables
    elegido = max(grupo, key=lambda c: (round(c.silueta, 6), -c.k))
    motivo = ("k estable con todos los segmentos describibles y mayor silueta." if describibles else
              "k estable con mayor silueta; algunos segmentos tienen menos de 5 hogares y se suprimen en el reporte.")
    return Segmentacion(candidatos, elegido, motivo)


def segmentos_reglas(senales):
    """Segmento energético por REGLAS interpretables (alternativa a k-means si no es estable; D-018).

    Dos ejes fijados por interpretabilidad (visión maestra: carga base persistente y concentración
    horaria), divididos por la mediana de la muestra:
      - carga base: fracción de carga base ≥ mediana → «Base alta», si no «Base baja»;
      - noche: participación 18–24 h ≥ mediana → «Noche alta», si no «Noche baja».
    Es una clasificación relativa a los hogares analizados, no una segmentación estadística.
    Devuelve (etiquetas 0..3, nombres).
    """
    from statistics import median
    senales = [s for s in senales if s.fraccion_base is not None and s.bloques.get("noche_18_24") is not None]
    if not senales:
        return [], {}
    base = median(s.fraccion_base for s in senales)
    noche = median(s.bloques["noche_18_24"] for s in senales)
    nombres = {0: "Base alta · Noche alta", 1: "Base alta · Noche baja",
               2: "Base baja · Noche alta", 3: "Base baja · Noche baja"}
    etiquetas = [(0 if s.fraccion_base >= base else 2) + (0 if s.bloques["noche_18_24"] >= noche else 1)
                 for s in senales]
    return etiquetas, nombres


ETIQUETAS_VARIABLES = {
    "madrugada_0_6": ("Más consumo de madrugada (0–6 h)", "Menos consumo de madrugada (0–6 h)"),
    "manana_6_12": ("Más consumo de mañana (6–12 h)", "Menos consumo de mañana (6–12 h)"),
    "tarde_12_18": ("Más consumo de tarde (12–18 h)", "Menos consumo de tarde (12–18 h)"),
    "noche_18_24": ("Más consumo de noche (18–24 h)", "Menos consumo de noche (18–24 h)"),
    "fraccion_base": ("Carga base alta", "Carga base baja"),
    "log_consumo_diario": ("Consumo alto", "Consumo bajo"),
    "cv_diario": ("Consumo variable", "Consumo estable"),
}


def nombrar(puntos, etiquetas, variables):
    """Nombre interpretable de cada segmento: las dos variables en que su media estandarizada más se
    aparta de 0 (la media de todos los hogares), con su dirección."""
    z, _, _ = estandarizar(puntos)
    nombres = {}
    for g in sorted(set(etiquetas)):
        centro = [mean(c) for c in zip(*[p for p, e in zip(z, etiquetas) if e == g])]
        orden = sorted(range(len(variables)), key=lambda i: -abs(centro[i]))[:2]
        partes = [ETIQUETAS_VARIABLES[variables[i]][0 if centro[i] > 0 else 1] for i in orden]
        nombres[g] = " · ".join(partes)
    return nombres
