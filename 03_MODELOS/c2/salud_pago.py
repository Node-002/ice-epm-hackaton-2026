"""Lógica de C2 según DP-04 v5 (`00_PROBLEMA/PROPUESTA_DP-04_SALUD_DE_PAGO.md`).

Capa A (§5): reconstrucción temporal SOLO con fechas E, V y P anteriores a c.
Capa B (§6): calidad del registro y etiqueta final al corte K (usa estado y mora al corte).
Parámetros fijados ANTES de ver resultados (D-018): T0 (U = V), corte C = 2026-04-01, a = 1.
"""
import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

K = date(2026, 9, 14)  # corte (DIC)


@dataclass(frozen=True)
class ParametrosC2:
    tolerancia_dias: int = 0  # T0 (DP-04 §4); T-k quedaría como sensibilidad
    corte_entrenamiento: date = date(2026, 4, 1)  # C, fijado antes de ver resultados
    suavizado: float = 1.0  # a de B1
    iteraciones_logit: int = 5000
    paso_logit: float = 0.1
    tolerancia_logit: float = 1e-9  # cambio mínimo de la pérdida para considerar convergencia


@dataclass
class Factura:
    hogar: str
    E: date
    V: date
    P: date  # None si no se pagó
    estado: str
    en_mora: bool = False  # figura en dias_mora.csv (foto al corte)
    categoria: str = ""  # capa B
    clase: int = None  # capa B: 1 positiva, 0 negativa, None fuera
    motivos: list = field(default_factory=list)


def umbral(f, p):
    from datetime import timedelta
    return f.V + timedelta(days=p.tolerancia_dias)


# ---------- Capa B: calidad y etiqueta final ----------

def clasificar_final(f, p):
    """Asigna categoría y clase al corte K (DP-04 §6). Primera regla que se cumple."""
    if f.estado == "Cancelada":
        f.categoria = "FUERA-D013"
        return
    if f.P is not None and f.P == K:
        f.categoria = "AMB-K"
        return
    if f.estado not in ("Pagada", "Pendiente"):
        f.motivos.append("estado vacío o fuera de lista")
    if f.E is None or f.V is None:
        f.motivos.append("falta emisión o vencimiento")
    else:
        if f.E > K:
            f.motivos.append("emisión posterior al corte")
        if f.V < f.E:
            f.motivos.append("vencimiento anterior a la emisión")
        if f.P is not None and f.P < f.E:
            f.motivos.append("pago anterior a la emisión")
    if f.P is not None and f.P > K:
        f.motivos.append("pago posterior al corte")
    if f.estado == "Pagada" and f.P is None:
        f.motivos.append("«Pagada» sin fecha de pago")
    if f.estado == "Pendiente" and f.P is not None:
        f.motivos.append("«Pendiente» con fecha de pago")
    if f.en_mora and f.P is not None:
        f.motivos.append("en mora con fecha de pago")
    if f.motivos:
        f.categoria = "CAL"
        return
    u = umbral(f, p)
    if f.P is not None:
        f.categoria, f.clase = ("Negativa", 0) if f.P <= u else ("Positiva", 1)
    elif u < K:
        f.categoria, f.clase = "Positiva", 1
    else:
        f.categoria = "No observable"


# ---------- Capa A: lo que se sabía en c ----------

def utilizable_en(f, c):
    """DP-04 §5.2: solo condiciones de fechas comprobables antes de c."""
    if f.E is None or f.V is None or not f.E < c or f.E > f.V:
        return False
    return not (f.P is not None and f.P < c and f.P < f.E)


def resultado_en(f, c, p):
    """DP-04 §5.3: 1 positiva, 0 negativa, None no resuelta en c. Solo fechas anteriores a c."""
    u = umbral(f, p)
    if f.P is not None and f.P < c:
        return 0 if f.P <= u else 1
    return 1 if u < c else None


def historial(facturas_hogar, objetivo, t, p):
    """H1 (previas resueltas en t) y H2 (previas positivas en t). Excluye la propia factura y, por
    D-013 y la decisión de la auditoría de DP-04 v5, las «Cancelada» no se usan como ETIQUETA, pero
    sí cuentan en el historial por sus fechas (capa A no usa el estado)."""
    h1 = h2 = 0
    for j in facturas_hogar:
        if j is objetivo or not utilizable_en(j, t):
            continue
        r = resultado_en(j, t, p)
        if r is not None:
            h1 += 1
            h2 += r
    return h1, h2


# ---------- Modelos ----------

def b1(h1, h2, pi, a):
    return (h2 + a * pi) / (h1 + a)


def ajustar_logit(X, y, p):
    """Regresión logística por descenso de gradiente (estandarización interna). Devuelve predictor."""
    n, d = len(X), len(X[0])
    medias = [sum(x[k] for x in X) / n for k in range(d)]
    desv = [math.sqrt(sum((x[k] - medias[k]) ** 2 for x in X) / n) or 1.0 for k in range(d)]
    Z = [[(x[k] - medias[k]) / desv[k] for k in range(d)] for x in X]
    w, b = [0.0] * d, 0.0
    sig = lambda z: 1 / (1 + math.exp(-max(-35, min(35, z))))

    def perdida():
        eps = 1e-12
        total = 0.0
        for z, yi in zip(Z, y):
            q = sig(sum(wk * zk for wk, zk in zip(w, z)) + b)
            total -= yi * math.log(max(eps, q)) + (1 - yi) * math.log(max(eps, 1 - q))
        return total / n
    inicial = perdida()
    anterior, convergio = inicial, False
    if p.paso_logit <= 0:
        return None  # sin paso no hay optimización
    for it in range(p.iteraciones_logit):
        gw, gb = [0.0] * d, 0.0
        for z, yi in zip(Z, y):
            e = sig(sum(wk * zk for wk, zk in zip(w, z)) + b) - yi
            gb += e
            for k in range(d):
                gw[k] += e * z[k]
        b -= p.paso_logit * gb / n
        w = [wk - p.paso_logit * g / n for wk, g in zip(w, gw)]
        if it % 25 == 24:
            actual = perdida()
            if abs(anterior - actual) < p.tolerancia_logit:
                convergio = True
                break
            anterior = actual
    # Convergencia CON progreso: la pérdida final debe ser menor que la inicial (ronda 2 de Codex).
    if not convergio or not perdida() < inicial - p.tolerancia_logit:
        return None  # M no se presenta si no converge o no mejora

    def predecir(x):
        z = [(x[k] - medias[k]) / desv[k] for k in range(d)]
        return sig(sum(wk * zk for wk, zk in zip(w, z)) + b)
    return predecir


def brier(probs, y):
    return sum((pr - yi) ** 2 for pr, yi in zip(probs, y)) / len(y) if y else None


def analizar(facturas, p=ParametrosC2()):
    """Núcleo de C2. `facturas`: lista de Factura con categoría ya asignada (capa B). Resultado INTERNO."""
    por_hogar = defaultdict(list)
    for f in facturas:
        por_hogar[f.hogar].append(f)
    C = p.corte_entrenamiento
    # Entrenamiento: capa A en C, sin «Cancelada» como etiqueta (D-013). Ningún otro control de K.
    train = [f for f in facturas if f.estado != "Cancelada" and utilizable_en(f, C)
             and resultado_en(f, C, p) is not None]
    y_train = [resultado_en(f, C, p) for f in train]
    pi = sum(y_train) / len(y_train) if y_train else None
    # Evaluación: E ≥ C con clase final supervisada (capa B).
    evalu = [f for f in facturas if f.E is not None and f.E >= C and f.clase is not None]
    y_eval = [f.clase for f in evalu]

    def rasgos(f):
        return historial(por_hogar[f.hogar], f, f.E, p)

    hogares_pos_eval = {f.hogar for f in evalu if f.clase == 1}
    suficiente = (pi is not None and 0 < sum(y_train) < len(y_train) and 0 < sum(y_eval) < len(y_eval)
                  and len(hogares_pos_eval) > 1)
    preds = {}
    if pi is not None and evalu:
        preds["B0"] = [pi] * len(evalu)
        r_eval = [rasgos(f) for f in evalu]
        preds["B1"] = [b1(h1, h2, pi, p.suavizado) for h1, h2 in r_eval]
        modelo = None
        if suficiente:
            r_train = [rasgos(f) for f in train]
            filas = [((h2 / h1, h1), y) for (h1, h2), y in zip(r_train, y_train) if h1 >= 1]
            if filas and 0 < sum(y for _, y in filas) < len(filas):
                modelo = ajustar_logit([list(x) for x, _ in filas], [y for _, y in filas], p)
        if modelo:
            preds["M"] = [modelo([h2 / h1, h1]) if h1 >= 1 else pi for h1, h2 in r_eval]
    briers = {k: brier(v, y_eval) for k, v in preds.items()}
    # Regla de decisión (DP-04 §8.3): el más complejo solo si su Brier es menor.
    elegido = "B0" if "B0" in briers else None
    if "B1" in briers and briers["B1"] < briers["B0"]:
        elegido = "B1"
    if "M" in briers and briers["M"] < briers.get(elegido, float("inf")):
        elegido = "M"
    # Probabilidad de la próxima factura por hogar (predicción en K con todo el historial < K).
    proximas = {}
    if elegido and pi is not None:
        for h, fs in por_hogar.items():
            h1 = h2 = 0
            for j in fs:
                if utilizable_en(j, K):
                    r = resultado_en(j, K, p)
                    if r is not None:
                        h1 += 1
                        h2 += r
            if elegido == "M" and h1 >= 1:
                proximas[h] = modelo([h2 / h1, h1])
            elif elegido in ("B1", "M"):
                proximas[h] = b1(h1, h2, pi, p.suavizado)
            else:
                proximas[h] = pi
    return {"facturas": facturas, "train": train, "y_train": y_train, "pi": pi, "evalu": evalu, "y_eval": y_eval,
            "hogares_pos_eval": hogares_pos_eval, "suficiente": suficiente, "briers": briers,
            "elegido": elegido, "proximas": proximas, "por_hogar": por_hogar}
