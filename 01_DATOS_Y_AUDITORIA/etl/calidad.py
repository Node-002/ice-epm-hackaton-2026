"""Comprobaciones de calidad, integridad y relaciones.

Capa INTERNA de cálculo. Cada comprobación usa un acumulador `Metricas` que guarda conjuntos de
hogares solo mientras calcula, dentro de la propia función. Al terminar, `_hallazgo` los reduce a
conteos y devuelve un `Hallazgo` interno, que no contiene identificadores de hogares, cuentas ni
facturas (AUD-001). Los valores del `Hallazgo` aún no tienen aplicada la supresión: la interfaz
pública (`reporte.publicar`) devuelve solo `ResultadoAgregado` con los controles de D-010.
No se generan detalles por hogar ni valores individuales (mínimos, máximos, fechas).
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import timedelta

from .config import CLAVES, ESTADOS_FACTURA, OPCIONALES
from .esquema import a_numero

SIN_ATRIBUCION = None  # hogar desconocido: la métrica solo se muestra si hay ≥ 5 hogares conocidos


@dataclass
class Hallazgo:
    """Resultado INTERNO de una comprobación, sin identificadores y sin supresión aplicada.

    Solo guarda conteos de hogares por métrica, que bastan para los controles de D-010.
    No es parte de la interfaz pública: usar `reporte.publicar`.
    """
    id: str
    tabla: str
    comprobacion: str
    estado: str  # OK | ADVERTENCIA | ERROR | NO_EJECUTABLE
    resultado: dict
    impacto: str = ""
    tratamiento: str = ""
    requiere_decision: bool = False
    n_hogares: dict = field(default_factory=dict)  # métrica -> nº de hogares conocidos que la originan
    n_base: dict = field(default_factory=dict)  # métrica -> nº de hogares evaluados (None = desconocido)
    # métrica -> nº de hogares cuyo resultado se deduciría por diferencia (supresión complementaria)
    n_complemento: dict = field(default_factory=dict)


class Metricas:
    """Acumulador interno. Sus conjuntos de hogares no salen de la comprobación que lo crea.

    `base`: hogares evaluados por la comprobación. Sirve para (1) decidir si un cero se puede mostrar
    (un cero describe a todos los hogares evaluados) y (2) la supresión complementaria por defecto:
    los hogares de la base que no originan la métrica se deducirían por diferencia.
    """

    def __init__(self, *claves, base=None):
        self.valores, self.hogares, self.complementos, self.bases = {}, {}, {}, {}
        self.base = None if base is None else set(base)
        for c in claves:
            self.valores[c], self.hogares[c] = 0, set()

    def complemento(self, clave, hogares):
        self.complementos[clave] = set(hogares)

    def base_metrica(self, clave, hogares):
        self.bases[clave] = set(hogares)

    def sumar(self, clave, hogar, n=1):
        self.valores[clave] = self.valores.get(clave, 0) + n
        self.hogares.setdefault(clave, set()).add(hogar)

    def poner(self, clave, valor, hogares):
        self.valores[clave], self.hogares[clave] = valor, set(hogares)

    def hay(self, *excluir):
        return any(v for k, v in self.valores.items() if k not in excluir)


def _estado(hay_problema, error=False):
    if not hay_problema:
        return "OK"
    return "ERROR" if error else "ADVERTENCIA"


def no_ejecutable(id_, tabla, comprobacion, motivo):
    return Hallazgo(id_, tabla, comprobacion, "NO_EJECUTABLE", {"motivo": motivo},
                    impacto="La comprobación no se pudo ejecutar.",
                    tratamiento="Resolver el motivo y volver a ejecutar la auditoría.")


def _conteos(m):
    """Reduce los conjuntos de hogares a conteos; ningún identificador sale de aquí."""
    n_hogares, n_base, n_complemento = {}, {}, {}
    for clave, hogares in m.hogares.items():
        conocidos = {x for x in hogares if x is not None}
        base = m.bases.get(clave, m.base)
        base = None if base is None else {x for x in base if x is not None} | conocidos
        complemento = {x for x in m.complementos.get(clave, set()) if x is not None}
        if base is not None:
            complemento |= base - conocidos
        n_hogares[clave] = len(conocidos)
        n_base[clave] = None if base is None else len(base)
        n_complemento[clave] = len(complemento)
    return n_hogares, n_base, n_complemento


def _hallazgo(id_, tabla, texto, m, problema, impacto, tratamiento, error=False, decision=False, extra=None):
    n_hogares, n_base, n_complemento = _conteos(m)
    return Hallazgo(id_, tabla, texto, _estado(problema, error), {**m.valores, **(extra or {})},
                    impacto, tratamiento, decision, n_hogares, n_base, n_complemento)


def _base(tabla):
    return {h for h in tabla.hogares if h is not None}


# ---------- Una tabla ----------

def comprobar_conteo(tabla, declaradas):
    m = Metricas(base=_base(tabla))
    m.poner("filas", len(tabla.filas), tabla.hogares)
    m.poner("filas_mal_formadas", len(tabla.indices_mal_formados),
            {tabla.hogares[i] for i in tabla.indices_mal_formados})
    m.poner("lineas_vacias", tabla.lineas_vacias, {SIN_ATRIBUCION} if tabla.lineas_vacias else set())
    dif = None if declaradas is None else len(tabla.filas) - declaradas
    return _hallazgo("Q01", tabla.nombre, "Número de filas frente al diccionario; filas mal formadas", m,
                     dif not in (0, None) or tabla.indices_mal_formados,
                     "Si no coincide, el diccionario o la extracción no describen bien el archivo.",
                     "Documentar la diferencia; no corregir sin evidencia.",
                     extra={"coincide_con_DIC": dif == 0 if dif is not None else "sin dato",
                            "delimitador": repr(tabla.delimitador), "codificacion": tabla.codificacion})


def comprobar_esquema(tabla, r):
    error = bool(r["faltantes"] or r["duplicadas"])
    return Hallazgo("Q02", tabla.nombre, "Columnas frente al diccionario de datos",
                    _estado(error or bool(r["sobrantes"]), error),
                    {"faltantes": ", ".join(r["faltantes"]) or "ninguna",
                     "sobrantes": ", ".join(r["sobrantes"]) or "ninguna",
                     "repetidas": ", ".join(r["duplicadas"]) or "ninguna",
                     "mismo_orden_que_DIC": r["orden_igual"]},
                    "Una columna faltante impide las comprobaciones que dependen de ella.",
                    "Contrastar con el diccionario; no renombrar columnas sin evidencia.", error)


def comprobar_nulos_tipos(t):
    opcionales = OPCIONALES.get(t.nombre, set())
    m, problema = Metricas(base=_base(t)), False
    for col in t.columnas:
        e = t.estados[col]
        if e["vacio"] or e["invalido"]:
            i = t.col(col)
            filas = [k for k, f in enumerate(t.filas) if f[i] is None or (f[i] == [] and e["vacio"])]
            m.poner(f"{col}: vacios", e["vacio"], {t.hogares[k] for k in filas})
            m.poner(f"{col}: no_interpretables", e["invalido"], {t.hogares[k] for k in filas})
            resto = set(range(len(t.filas))) - set(filas)
            m.complemento(f"{col}: vacios", {t.hogares[k] for k in resto})
            problema = problema or e["invalido"] or (e["vacio"] and col not in opcionales)
    if not m.valores:
        m.poner("columnas_con_vacios_o_invalidos", 0, set())
    return _hallazgo("Q03", t.nombre, "Valores vacíos y no interpretables por columna", m, problema,
                     "Los valores vacíos o no interpretables se excluyen de los cálculos.",
                     "No imputar sin evidencia; decidir en la Fase 2 cómo tratarlos.")


def comprobar_duplicados_exactos(tabla):
    grupos = defaultdict(list)
    for k, f in enumerate(tabla.filas):
        grupos[tuple(f)].append(k)
    rep = [v for v in grupos.values() if len(v) > 1]
    hogares = {tabla.hogares[k] for v in rep for k in v}
    m = Metricas(base=_base(tabla))
    m.poner("filas_duplicadas_extra", sum(len(v) - 1 for v in rep), hogares)
    m.poner("grupos_duplicados", len(rep), hogares)
    return _hallazgo("Q04", tabla.nombre, "Filas duplicadas exactas", m, m.hay(),
                     "Inflan conteos y sumas de consumo o facturación.",
                     "No eliminar: marcar y decidir el tratamiento en la Fase 2.")


def comprobar_claves(tabla):
    m, problema = Metricas(base=_base(tabla)), False
    for clave in CLAVES.get(tabla.nombre, []):
        nombre = " + ".join(clave)
        if not all(c in tabla.columnas for c in clave):
            m.poner(f"{nombre}: no_evaluable", 1, set())
            continue
        idx = [tabla.columnas.index(c) for c in clave]
        por_clave = defaultdict(list)
        for k, f in enumerate(tabla.filas):
            por_clave[tuple(f[i].strip() for i in idx)].append(k)
        rep = [v for v in por_clave.values() if len(v) > 1]
        parciales = [v for v in rep if len({tuple(tabla.filas[k]) for k in v}) > 1]
        m.poner(f"{nombre}: claves_repetidas", len(rep), {tabla.hogares[k] for v in rep for k in v})
        m.poner(f"{nombre}: con_valores_distintos", len(parciales),
                {tabla.hogares[k] for v in parciales for k in v})
        problema = problema or bool(rep)
    return _hallazgo("Q05", tabla.nombre, "Unicidad de claves candidatas", m, problema,
                     "Una clave repetida no sirve para unir tablas y puede duplicar registros.",
                     "Usar solo claves verificadas como únicas; documentar las repetidas.")


# ---------- Consumos horarios ----------

def _por_hogar(t, columna_valor=None):
    i_d = t.col("date")
    i_v = t.col(columna_valor) if columna_valor else None
    datos = defaultdict(list)
    for k, f in enumerate(t.filas):
        if t.hogares[k] is not None and f[i_d] is not None:
            datos[t.hogares[k]].append((f[i_d], f[i_v] if i_v is not None else None))
    return datos


def comprobar_cobertura_horaria(t):
    i_d = t.col("date")
    m = Metricas("hogares_con_huecos", "horas_faltantes_total", "dias_incompletos_total",
                 "lecturas_con_minuto_o_segundo_no_cero", "hogares_cobertura_99_5_o_mas",
                 "hogares_cobertura_95_a_99_5", "hogares_cobertura_menor_95", base=_base(t))
    for k, f in enumerate(t.filas):
        if f[i_d] is not None and (f[i_d].minute or f[i_d].second):
            m.sumar("lecturas_con_minuto_o_segundo_no_cero", t.hogares[k])
    datos = _por_hogar(t)
    for h, lecturas in datos.items():
        horas = {d.replace(minute=0, second=0, microsecond=0) for d, _ in lecturas}
        ini, fin = min(horas), max(horas)
        esperadas = int((fin - ini).total_seconds() // 3600) + 1
        faltan = esperadas - len(horas)
        por_dia = Counter(x.date() for x in horas)
        incompletos = sum(1 for j in range((fin.date() - ini.date()).days + 1)
                          if por_dia.get(ini.date() + timedelta(days=j), 0) < 24)
        cobertura = 100 * len(horas) / esperadas
        if faltan:
            m.sumar("hogares_con_huecos", h)
            m.sumar("horas_faltantes_total", h, faltan)
        if incompletos:
            m.sumar("dias_incompletos_total", h, incompletos)
        banda = ("hogares_cobertura_99_5_o_mas" if cobertura >= 99.5 else
                 "hogares_cobertura_95_a_99_5" if cobertura >= 95 else "hogares_cobertura_menor_95")
        m.sumar(banda, h)
    m.poner("hogares_con_lecturas", len(datos), datos.keys())
    for banda in ("hogares_cobertura_99_5_o_mas", "hogares_cobertura_95_a_99_5", "hogares_cobertura_menor_95"):
        m.complemento(banda, set(datos) - m.hogares[banda])
    problema = m.valores["horas_faltantes_total"] or m.valores["lecturas_con_minuto_o_segundo_no_cero"]
    return _hallazgo("Q06", t.nombre, "Lecturas horarias faltantes y días incompletos por hogar", m, problema,
                     "Los huecos sesgan perfiles, consumo permanente y cifras en punta.",
                     "No rellenar sin decisión; definir en la Fase 2 un umbral mínimo de cobertura.",
                     decision=bool(m.valores["horas_faltantes_total"]))


def comprobar_fechas_periodo(tipadas, p):
    ini, fin = p.periodo
    m = Metricas()
    for nombre, col, clave, fuera in (
            ("consumos.csv", "date", "consumos_fuera_del_periodo_DIC", lambda d: not (ini <= d.date() <= fin)),
            ("facturas.csv", "date", "facturas_emitidas_despues_del_corte", lambda d: d > p.fecha_corte),
            ("dias_mora.csv", "due_date", "mora_con_vencimiento_despues_del_corte", lambda d: d > p.fecha_corte)):
        t = tipadas.get(nombre)
        if t is None or not t.tiene(col):
            continue
        i = t.col(col)
        m.poner(clave, 0, set())
        m.base_metrica(clave, _base(t))
        for k, f in enumerate(t.filas):
            if f[i] is not None and fuera(f[i]):
                m.sumar(clave, t.hogares[k])
    if not m.valores:
        return no_ejecutable("Q07", "varias", "Fechas fuera del periodo esperado", "faltan tablas o columnas")
    return _hallazgo("Q07", "varias", "Fechas fuera del periodo esperado", m, m.hay(),
                     "Lecturas o facturas fuera de periodo pueden ser errores de carga.",
                     "Documentar; los días exactos del periodo no constan en el DIC.")


def _cuartiles(valores):
    v = sorted(valores)
    return v[len(v) // 4], v[(3 * len(v)) // 4]


def comprobar_rangos(t, umbrales):
    m, problema = Metricas(base=_base(t)), False
    k_iqr = umbrales["factor_iqr_extremos"]
    vmin, vmax = umbrales["voltaje_min"], umbrales["voltaje_max"]
    for col in [c for c in t.columnas if c not in ("id_service", "date")]:
        i = t.col(col)
        filas = [(k, f[i]) for k, f in enumerate(t.filas) if isinstance(f[i], float)]
        m.poner(f"{col}: lecturas", len(filas), {t.hogares[k] for k, _ in filas})
        positivos = [x for _, x in filas if x > 0]
        limite = None
        if len(positivos) >= 4:
            q1, q3 = _cuartiles(positivos)
            limite = q3 + k_iqr * (q3 - q1)
        for clave in ("negativos", "ceros", "extremos") + (("voltaje_fuera_de_rango",) if col in ("va", "vb", "vc") else ()):
            m.poner(f"{col}: {clave}", 0, set())
        for k, x in filas:
            if x < 0:
                m.sumar(f"{col}: negativos", t.hogares[k])
            if x == 0:
                m.sumar(f"{col}: ceros", t.hogares[k])
            if limite is not None and x > limite:
                m.sumar(f"{col}: extremos", t.hogares[k])
            if col in ("va", "vb", "vc") and x != 0 and not (vmin <= x <= vmax):
                m.sumar(f"{col}: voltaje_fuera_de_rango", t.hogares[k])
        m.complemento(f"{col}: ceros", {t.hogares[k] for k, x in filas if x != 0})
        problema = problema or m.valores[f"{col}: negativos"] or m.valores.get(f"{col}: voltaje_fuera_de_rango", 0)
    return _hallazgo("Q08", t.nombre, "Negativos, ceros, extremos [HIP] y voltajes fuera de rango [HIP]", m, problema,
                     "Valores imposibles o extremos distorsionan perfiles y totales.",
                     "Marcar, no eliminar. Los umbrales son de cribado, no reglas de EPM.")


def comprobar_constantes(t, umbrales):
    minimo = umbrales["horas_constantes"]
    m = Metricas("corridas", "horas_en_corridas", "corridas_en_cero", base=_base(t))
    for h, lecturas in _por_hogar(t, "cons").items():
        lecturas.sort(key=lambda x: x[0])
        largo, inicio = 1, 0
        for j in range(1, len(lecturas) + 1):
            if (j < len(lecturas) and lecturas[j][1] is not None and lecturas[j][1] == lecturas[j - 1][1]
                    and lecturas[j][0] - lecturas[j - 1][0] == timedelta(hours=1)):
                largo += 1
                continue
            if largo >= minimo and lecturas[inicio][1] is not None:
                m.sumar("corridas", h)
                m.sumar("horas_en_corridas", h, largo)
                if lecturas[inicio][1] == 0:
                    m.sumar("corridas_en_cero", h)
            largo, inicio = 1, j
    constantes = [c for c in t.columnas if c not in ("id_service", "date")
                  and len({f[t.col(c)] for f in t.filas if f[t.col(c)] is not None}) == 1]
    return _hallazgo("Q09", t.nombre, f"Corridas de `cons` constante ≥ {minimo} h y columnas constantes", m,
                     m.valores["corridas"],
                     "Un valor fijo durante muchas horas puede ser un medidor sin lectura real.",
                     "Revisar las corridas; una columna constante (p. ej., una fase sin uso) puede ser legítima.",
                     extra={"columnas_constantes_en_todo_el_archivo": ", ".join(constantes) or "ninguna"})


# ---------- Facturas y mora ----------

def comprobar_facturas(t, p):
    if not t.tiene("state", "date", "date_expiration", "date_payment", "payment_value", "platform_payments"):
        return no_ejecutable("Q10", t.nombre, "Consistencia de estado, fechas y pagos", "faltan columnas")
    i_s, i_d, i_v = t.col("state"), t.col("date"), t.col("date_expiration")
    i_p, i_val, i_pl = t.col("date_payment"), t.col("payment_value"), t.col("platform_payments")
    m = Metricas("estado_fuera_de_lista", "pagada_sin_fecha_de_pago", "pendiente_con_fecha_de_pago",
                 "pago_antes_de_emision", "vencimiento_antes_de_emision", "pago_despues_del_corte",
                 "valor_no_positivo", "pago_por_plataforma_sin_fecha_de_pago", base=_base(t))
    for k, f in enumerate(t.filas):
        estado, emision, vence, pago, h = f[i_s], f[i_d], f[i_v], f[i_p], t.hogares[k]
        reglas = {"estado_fuera_de_lista": estado is not None and estado not in ESTADOS_FACTURA,
                  "pagada_sin_fecha_de_pago": estado == "Pagada" and pago is None,
                  "pendiente_con_fecha_de_pago": estado == "Pendiente" and pago is not None,
                  "pago_antes_de_emision": None not in (pago, emision) and pago < emision,
                  "vencimiento_antes_de_emision": None not in (vence, emision) and vence < emision,
                  "pago_despues_del_corte": pago is not None and pago > p.fecha_corte,
                  "valor_no_positivo": f[i_val] is not None and f[i_val] <= 0,
                  "pago_por_plataforma_sin_fecha_de_pago": bool(f[i_pl]) and pago is None}
        for clave, cumple in reglas.items():
            if cumple:
                m.sumar(clave, h)
    return _hallazgo("Q10", t.nombre, "Consistencia de estado, fechas y pagos", m, m.hay(),
                     "Afecta la etiqueta de mora y la salud de pago (C2).",
                     "Documentar cada inconsistencia antes de definir la etiqueta (DP-04).",
                     extra={"estados_distintos": len({f[i_s] for f in t.filas if f[i_s] is not None})})


def _num(x):
    return None if x is None else a_numero(str(x))[0]


def comprobar_conceptos(t, umbrales):
    if not t.tiene("concepts", "payment_value"):
        return no_ejecutable("Q11", t.nombre, "Conceptos facturados frente al valor a pagar", "faltan columnas")
    tol = umbrales["tolerancia_pesos"]
    i_c, i_v = t.col("concepts"), t.col("payment_value")
    m = Metricas("conceptos_no_interpretables", "facturas_sin_conceptos", "elementos_no_diccionario",
                 "facturas_sin_energia_activa", "lineas_cantidad_por_valor_no_cuadran",
                 "facturas_no_reconciliables", "suma_de_conceptos_coincide", "suma_de_conceptos_no_coincide",
                 base=_base(t))
    for k, f in enumerate(t.filas):
        h, lista = t.hogares[k], f[i_c]
        if lista is None:
            m.sumar("conceptos_no_interpretables", h)
            continue
        if not lista:
            m.sumar("facturas_sin_conceptos", h)
            continue
        items = [c for c in lista if isinstance(c, dict)]
        if len(lista) > len(items):
            m.sumar("elementos_no_diccionario", h, len(lista) - len(items))
        if not ({"energía activa", "energia activa"} & {str(c.get("concept", "")).strip().lower() for c in items}):
            m.sumar("facturas_sin_energia_activa", h)
        for c in items:
            q, u, tot = _num(c.get("quantity")), _num(c.get("unit_value")), _num(c.get("total"))
            if None not in (q, u, tot) and abs(q * u - tot) > max(tol, 0.005 * abs(tot)):
                m.sumar("lineas_cantidad_por_valor_no_cuadran", h)
        totales = [_num(c.get("total")) for c in items]
        if None in totales or f[i_v] is None:
            m.sumar("facturas_no_reconciliables", h)
        elif abs(sum(totales) - f[i_v]) <= tol:
            m.sumar("suma_de_conceptos_coincide", h)
        else:
            m.sumar("suma_de_conceptos_no_coincide", h)
    return _hallazgo("Q11", t.nombre, "Conceptos facturados frente al valor a pagar [HIP: suma = valor]", m,
                     m.hay("suma_de_conceptos_coincide"),
                     "Sin conceptos interpretables no hay kWh ni tarifa por factura (S-05).",
                     "Revisar las facturas que no cuadran; la regla «suma = valor» es una hipótesis.")


def comprobar_mora(t, p):
    if not t.tiene("due_date", "days"):
        return no_ejecutable("Q12", t.nombre, "Días de mora frente a la fecha de corte", "faltan columnas")
    i_d, i_n = t.col("due_date"), t.col("days")
    m = Metricas("dias_no_cuadran_con_el_corte", "dias_no_positivos", "no_evaluables", base=_base(t))
    for k, f in enumerate(t.filas):
        vence, dias, h = f[i_d], f[i_n], t.hogares[k]
        if vence is None or dias is None:
            m.sumar("no_evaluables", h)
            continue
        if dias != (p.fecha_corte - vence).days:
            m.sumar("dias_no_cuadran_con_el_corte", h)
        if dias <= 0:
            m.sumar("dias_no_positivos", h)
    return _hallazgo("Q12", t.nombre, "Días de mora frente a la fecha de corte (DIC)", m, m.hay(),
                     "Define la etiqueta de mora del modelo supervisado (C2).",
                     "Si no cuadran, confirmar la fecha de corte o la definición de `days`.")


# ---------- Relaciones ----------

def comprobar_integridad(tipadas, p):
    cu = tipadas.get("cuentas.csv")
    if cu is None or not cu.tiene("id_service", "id_account"):
        return no_ejecutable("R01", "varias", "Integridad referencial", "falta cuentas.csv o sus llaves")
    i_s, i_a = cu.col("id_service"), cu.col("id_account")
    servicios = {f[i_s] for f in cu.filas if f[i_s] is not None}
    cuenta_de = defaultdict(set)
    for f in cu.filas:
        cuenta_de[f[i_s]].add(f[i_a])
    m = Metricas(base=servicios)
    m.poner("hogares_en_cuentas", len(servicios), servicios)
    for nombre in ("consumos.csv", "facturas.csv", "fecha_pago.csv"):
        t = tipadas.get(nombre)
        if t is None or not t.tiene("id_service"):
            continue
        ids = {f[t.col("id_service")] for f in t.filas if f[t.col("id_service")] is not None}
        m.poner(f"{nombre}: hogares", len(ids), ids)
        m.poner(f"{nombre}: hogares_huerfanos", len(ids - servicios), ids - servicios)
        m.poner(f"{nombre}: hogares_de_cuentas_sin_registros", len(servicios - ids), servicios - ids)
        for sufijo in ("hogares", "hogares_huerfanos", "hogares_de_cuentas_sin_registros"):
            m.base_metrica(f"{nombre}: {sufijo}", ids | servicios)
    fac = tipadas.get("facturas.csv")
    if fac is not None and fac.tiene("id_service", "id_account"):
        j_s, j_a = fac.col("id_service"), fac.col("id_account")
        m.poner("facturas: cuenta_distinta_a_la_de_cuentas", 0, set())
        m.base_metrica("facturas: cuenta_distinta_a_la_de_cuentas", _base(fac))
        for f in fac.filas:
            if f[j_s] in cuenta_de and f[j_a] not in cuenta_de[f[j_s]]:
                m.sumar("facturas: cuenta_distinta_a_la_de_cuentas", f[j_s])
    mora, fp = tipadas.get("dias_mora.csv"), tipadas.get("fecha_pago.csv")
    if mora is not None and fp is not None and mora.tiene("id_bill") and fp.tiene("id_bill"):
        conocidas = {f[fp.col("id_bill")] for f in fp.filas}
        m.poner("dias_mora: id_bill_sin_relacion_en_fecha_pago", 0, set())
        m.base_metrica("dias_mora: id_bill_sin_relacion_en_fecha_pago", _base(mora))
        for k, f in enumerate(mora.filas):
            if f[mora.col("id_bill")] not in conocidas:
                m.sumar("dias_mora: id_bill_sin_relacion_en_fecha_pago", mora.hogares[k])
    problema = any(v for k, v in m.valores.items() if "huerfanos" in k or "distinta" in k or "sin_relacion" in k)
    return _hallazgo("R01", "varias", "Integridad referencial entre tablas", m,
                     problema or len(servicios) != p.hogares_declarados,
                     "Registros huérfanos no se pueden atribuir a un hogar.", "No unir registros huérfanos.",
                     extra={"hogares_coinciden_con_DIC": len(servicios) == p.hogares_declarados})


def comprobar_cardinalidad_cuentas(cu):
    if not cu.tiene("id_service", "id_account"):
        return no_ejecutable("R02", cu.nombre, "Relación hogar ↔ cuenta", "faltan columnas")
    i_s, i_a = cu.col("id_service"), cu.col("id_account")
    cuentas_por_hogar, hogares_por_cuenta = defaultdict(set), defaultdict(set)
    for f in cu.filas:
        cuentas_por_hogar[f[i_s]].add(f[i_a])
        hogares_por_cuenta[f[i_a]].add(f[i_s])
    varias_c = {h for h, v in cuentas_por_hogar.items() if len(v) > 1}
    varios_h = {h for v in hogares_por_cuenta.values() if len(v) > 1 for h in v}
    m = Metricas(base=set(cuentas_por_hogar))
    m.poner("hogares_con_varias_cuentas", len(varias_c), varias_c)
    m.poner("hogares_que_comparten_cuenta", len(varios_h), varios_h)
    return _hallazgo("R02", cu.nombre, "Relación hogar ↔ cuenta (DIC: 1 a 1)", m, m.hay(),
                     "Si no es 1 a 1, las facturas no se atribuyen sin ambigüedad.",
                     "Usar `id_service` como unidad de análisis (A-04).",
                     extra={"categorias_de_titular_distintas":
                            len({f[cu.col("account_category")] for f in cu.filas}) if cu.tiene("account_category") else "sin dato"})


def comprobar_mora_facturas(tipadas, p):
    mora, fp, fac = (tipadas.get(n) for n in ("dias_mora.csv", "fecha_pago.csv", "facturas.csv"))
    if None in (mora, fp, fac) or not (mora.tiene("id_bill", "due_date") and fp.tiene("id_bill", "id_service")
                                       and fac.tiene("id_service", "date_expiration", "date_payment", "state")):
        return no_ejecutable("R03", "varias", "Mora ↔ facturas (hogar + vencimiento)", "faltan tablas o columnas")
    hogar_de = defaultdict(set)
    for f in fp.filas:
        hogar_de[f[fp.col("id_bill")]].add(f[fp.col("id_service")])
    indice = defaultdict(list)
    for f in fac.filas:
        indice[(f[fac.col("id_service")], f[fac.col("date_expiration")])].append(f)
    m = Metricas("mora_con_una_factura", "mora_con_varias_facturas_posibles", "mora_sin_factura_con_ese_vencimiento",
                 "mora_sin_hogar_unico", "mora_cuya_factura_figura_pagada_antes_del_corte",
                 "facturas_vencidas_sin_pago_al_corte", base=_base(mora))
    m.base_metrica("facturas_vencidas_sin_pago_al_corte", _base(fac))
    m.poner("registros_de_mora", len(mora.filas), set(mora.hogares))
    for k, f in enumerate(mora.filas):
        hogares = hogar_de.get(f[mora.col("id_bill")], set())
        if len(hogares) != 1:
            m.sumar("mora_sin_hogar_unico", SIN_ATRIBUCION)
            continue
        h = next(iter(hogares))
        coincidencias = indice.get((h, f[mora.col("due_date")]), [])
        if not coincidencias:
            m.sumar("mora_sin_factura_con_ese_vencimiento", h)
        elif len(coincidencias) > 1:
            m.sumar("mora_con_varias_facturas_posibles", h)
        else:
            m.sumar("mora_con_una_factura", h)
            pago = coincidencias[0][fac.col("date_payment")]
            if pago is not None and pago <= p.fecha_corte:
                m.sumar("mora_cuya_factura_figura_pagada_antes_del_corte", h)
    for f in fac.filas:
        vence = f[fac.col("date_expiration")]
        if vence is not None and vence < p.fecha_corte and f[fac.col("date_payment")] is None \
                and f[fac.col("state")] != "Cancelada":
            m.sumar("facturas_vencidas_sin_pago_al_corte", f[fac.col("id_service")])
    # Ambos conteos se acercan a `registros_de_mora`; su diferencia revelaría las métricas pequeñas de mora.
    pequenos = set().union(*(m.hogares[k] for k in ("mora_cuya_factura_figura_pagada_antes_del_corte",
                                                    "mora_sin_factura_con_ese_vencimiento",
                                                    "mora_con_varias_facturas_posibles")))
    m.complemento("facturas_vencidas_sin_pago_al_corte", pequenos)
    m.complemento("mora_con_una_factura", m.hogares["mora_con_varias_facturas_posibles"]
                  | m.hogares["mora_sin_factura_con_ese_vencimiento"])
    v = m.valores
    problema = any(v[k] for k in ("mora_con_varias_facturas_posibles", "mora_sin_factura_con_ese_vencimiento",
                                  "mora_sin_hogar_unico", "mora_cuya_factura_figura_pagada_antes_del_corte")) \
        or v["facturas_vencidas_sin_pago_al_corte"] != v["registros_de_mora"]
    return _hallazgo("R03", "varias", "Mora ↔ facturas por hogar y vencimiento (L-12)", m, problema,
                     "Si un registro de mora apunta a varias facturas, la unión es muchos a muchos.",
                     "Unir solo cuando la combinación hogar + vencimiento sea única; decidir los casos ambiguos.",
                     decision=bool(v["mora_con_varias_facturas_posibles"]))


def comprobar_facturas_vs_relacion(tipadas):
    fac, fp = tipadas.get("facturas.csv"), tipadas.get("fecha_pago.csv")
    if fac is None or fp is None or not (fac.tiene("id_service") and fp.tiene("id_service")):
        return no_ejecutable("R04", "varias", "Facturas frente a la tabla factura → hogar", "faltan tablas")
    a = Counter(f[fac.col("id_service")] for f in fac.filas)
    b = Counter(f[fp.col("id_service")] for f in fp.filas)
    distintos = {h for h in set(a) | set(b) if a[h] != b[h]}
    m = Metricas(base=set(a) | set(b))
    m.poner("facturas", len(fac.filas), set(a))
    m.poner("filas_fecha_pago", len(fp.filas), set(b))
    m.poner("diferencia_total", len(fac.filas) - len(fp.filas), distintos)
    m.poner("hogares_con_diferencia", len(distintos), distintos)
    return _hallazgo("R04", "varias", "Facturas por hogar frente a la tabla factura → hogar (L-11)", m,
                     bool(distintos), "Sin `id_bill` en facturas, la diferencia no se explica fila a fila.",
                     "Decidir qué tabla es la referencia de facturas por hogar.", decision=bool(distintos))
