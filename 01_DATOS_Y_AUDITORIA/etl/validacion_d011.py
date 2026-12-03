"""Validación de integridad de D-011: facturas.csv, fecha_pago.csv y cuentas.csv.

Interfaz pública: `validar` y `ejecutar_validacion`, que devuelven solo `ResultadoAgregado` con los
controles de D-010 (AUD-001). `_calcular` es interna: sin identificadores, pero sin supresión.
No asigna hogares por aproximación: los bloques de códigos se usan solo como
evidencia explicativa [INFERIDO], nunca para asignar.
"""
import re
from collections import Counter, defaultdict
from datetime import datetime

from .auditoria import _asignar_hogares
from .calidad import Metricas, _hallazgo
from .carga import ErrorETL, extraer_zip, leer_csv, verificar_zip
from .config import SHA256_ZIP_INVENTARIO
from .reporte import carpeta_nueva, publicar, render_reporte, verificar_sin_fechas, verificar_sin_identificadores

TABLAS = ("facturas.csv", "fecha_pago.csv", "cuentas.csv")


def _col(t, nombre):
    i = t.columnas.index(nombre)
    return [f[i].strip() for f in t.filas]


def _calcular(tablas):
    """INTERNA. Hallazgos sin identificadores y aún sin supresión."""
    fac, fp, cu = (tablas[n] for n in TABLAS)
    hallazgos = []
    serv_cu, cuenta_cu = _col(cu, "id_service"), _col(cu, "id_account")
    cuenta_de = defaultdict(set)
    for s, a in zip(serv_cu, cuenta_cu):
        cuenta_de[s].add(a)

    # V1 · facturas → cuentas
    m = Metricas("facturas_sin_hogar", "facturas_con_hogar_inexistente_en_cuentas",
                 "facturas_con_cuenta_distinta", "filas_duplicadas_exactas", base=_hogares(fac))
    s_fac, a_fac = _col(fac, "id_service"), _col(fac, "id_account")
    m.poner("facturas", len(fac.filas), set(s_fac))
    for s, a in zip(s_fac, a_fac):
        if not s:
            m.sumar("facturas_sin_hogar", None)
        elif s not in cuenta_de:
            m.sumar("facturas_con_hogar_inexistente_en_cuentas", s)
        elif a not in cuenta_de[s]:
            m.sumar("facturas_con_cuenta_distinta", s)
    for fila, n in Counter(tuple(f) for f in fac.filas).items():
        if n > 1:
            m.sumar("filas_duplicadas_exactas", fila[fac.columnas.index("id_service")].strip(), n - 1)
    hogares_unicos_cuentas = len(set(serv_cu)) == len(serv_cu)
    hallazgos.append(_hallazgo("V1", "facturas.csv", "Facturas → hogar → cuenta (asignación directa por `id_service`)",
                               m, m.hay("facturas"), "Define si cada factura tiene un hogar inequívoco.",
                               "Usar `id_service` de facturas.csv; no inferir hogares.",
                               extra={"id_service_unico_en_cuentas": hogares_unicos_cuentas,
                                      "cardinalidad_facturas_a_hogar": "N:1" if not m.hay("facturas") else "con excepciones"}))

    # V2 · relación factura → hogar
    m = Metricas("id_bill_vacios", "id_bill_repetidos", "id_bill_con_varios_hogares",
                 "relaciones_con_hogar_inexistente_en_cuentas", "pares_duplicados", base=_hogares(fp))
    b_fp, s_fp = _col(fp, "id_bill"), _col(fp, "id_service")
    m.poner("relaciones", len(fp.filas), set(s_fp))
    por_bill = defaultdict(list)
    for b, s in zip(b_fp, s_fp):
        if not b:
            m.sumar("id_bill_vacios", s or None)
        por_bill[b].append(s)
        if s not in cuenta_de:
            m.sumar("relaciones_con_hogar_inexistente_en_cuentas", s or None)
    for b, ss in por_bill.items():
        if b and len(ss) > 1:
            m.sumar("id_bill_repetidos", ss[0])
            if len(set(ss)) > 1:
                m.sumar("id_bill_con_varios_hogares", None)
    for par, n in Counter(zip(b_fp, s_fp)).items():
        if n > 1:
            m.sumar("pares_duplicados", par[1], n - 1)
    hallazgos.append(_hallazgo("V2", "fecha_pago.csv", "Relación id_bill → hogar: unicidad y cardinalidad",
                               m, m.hay("relaciones"), "Un id_bill ambiguo impediría ligar facturas a hogares.",
                               "Usar solo relaciones 1:1 verificadas.",
                               extra={"cardinalidad_id_bill_a_hogar": "1:1 por id_bill, N:1 por hogar"
                                      if not m.hay("relaciones") else "con excepciones"}))

    # V3 · diferencias por hogar
    n_fac, n_fp = Counter(s_fac), Counter(s_fp)
    m = Metricas("hogares_con_mas_facturas_que_relaciones", "hogares_con_menos_facturas_que_relaciones",
                 "hogares_sin_diferencia", base=set(n_fac) | set(n_fp))
    for s in set(n_fac) | set(n_fp):
        d = n_fac[s] - n_fp[s]
        clave = ("hogares_con_mas_facturas_que_relaciones" if d > 0 else
                 "hogares_con_menos_facturas_que_relaciones" if d < 0 else "hogares_sin_diferencia")
        m.sumar(clave, s)
        # No se crean métricas por magnitud de la diferencia: su nombre revelaría un valor por hogar
        # aunque el conteo se suprimiera.
    m.poner("diferencia_total", len(fac.filas) - len(fp.filas), {s for s in n_fac if n_fac[s] != n_fp[s]})
    todos = set(n_fac) | set(n_fp)
    for clave in [k for k in m.valores if k.startswith("hogares_")]:
        m.complemento(clave, todos - m.hogares[clave])
    hallazgos.append(_hallazgo("V3", "varias", "Diferencias por hogar entre facturas y relaciones",
                               m, m.valores["hogares_con_menos_facturas_que_relaciones"] > 0,
                               "Explica las 21 diferencias a nivel de hogar.",
                               "Las facturas sin relación conservan su hogar (V1) pero no tienen id_bill."))

    # V4 · códigos id_bill [INFERIDO]: numeración y bloques por hogar
    numeros = {}
    for b, s in zip(b_fp, s_fp):
        g = re.fullmatch(r"[A-Za-z]*0*(\d+)", b)
        if g:
            numeros[int(g.group(1))] = s
    m = Metricas(base=_hogares(fp))
    if numeros:
        maximo = max(numeros)
        faltan = sorted(set(range(1, maximo + 1)) - set(numeros))
        bloques = defaultdict(list)
        for n, s in numeros.items():
            bloques[s].append(n)
        rangos = {s: (min(v), max(v)) for s, v in bloques.items()}
        solapados = sum(1 for s, (a, b) in rangos.items()
                        for t, (c, d) in rangos.items() if s < t and a <= d and c <= b)
        dentro = defaultdict(set)
        for n in faltan:
            duenos = [s for s, (a, b) in rangos.items() if a < n < b]
            dentro["dentro_de_un_bloque" if len(duenos) == 1 else "fuera_o_ambiguo"].add(duenos[0] if len(duenos) == 1 else None)
        m.poner("numeros_faltantes_en_la_secuencia", len(faltan), set().union(*dentro.values()) if dentro else set())
        m.poner("faltantes_dentro_del_bloque_de_un_hogar",
                sum(1 for n in faltan if sum(1 for a, b in rangos.values() if a < n < b) == 1),
                dentro.get("dentro_de_un_bloque", set()))
        extra = {"codigo_maximo_igual_a_total_facturas": maximo == len(fac.filas),
                 "bloques_de_codigos_por_hogar_solapados": solapados}
    else:
        extra = {"codigos_numericos": "no interpretables"}
    hallazgos.append(_hallazgo("V4", "fecha_pago.csv", "Numeración de id_bill [INFERIDO; no se usa para asignar]",
                               m, bool(m.valores.get("numeros_faltantes_en_la_secuencia")),
                               "Indica si la relación omite facturas de una numeración completa.",
                               "Solo explicativo; prohibido usarlo para asignar facturas (D-011, regla 3).",
                               extra=extra))
    return hallazgos


def _hogares(t):
    return {h for h in t.hogares if h}


def validar(tablas):
    """PÚBLICA. Devuelve (ResultadoAgregado con supresión aplicada, supresiones)."""
    return publicar(_calcular(tablas))


def ejecutar_validacion(rutas, confirmado=False, sha_esperado=SHA256_ZIP_INVENTARIO, marca=None):
    if not confirmado:
        raise ErrorETL("Validación bloqueada: falta --confirmo-ejecucion-local (D-010).")
    sha = verificar_zip(rutas.zip_original, sha_esperado)
    extraidos = {r.name: r for r in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
    faltan = [n for n in TABLAS if n not in extraidos]
    if faltan:
        raise ErrorETL(f"Faltan tablas para validar D-011: {', '.join(faltan)}")
    tablas = {n: leer_csv(extraidos[n]) for n in TABLAS}
    _asignar_hogares(tablas)
    resultados, supresiones = validar(tablas)
    ids = {v for t in tablas.values() for c in ("id_service", "id_account", "id_bill")
           if c in t.columnas for v in _col(t, c) if v}
    meta = {"validacion": "D-011", "sha256_zip_verificado": sha, "tablas": ", ".join(TABLAS)}
    texto = render_reporte(resultados, supresiones, meta)
    verificar_sin_identificadores(texto, ids)
    verificar_sin_fechas(texto, set())
    carpeta = carpeta_nueva(rutas.dir_resultados, f"validacion_d011_{marca or datetime.now().strftime('%Y%m%d_%H%M%S')}")
    (carpeta / "REPORTE_VALIDACION_D011.md").write_text(texto, encoding="utf-8")
    return {"hallazgos": resultados, "supresiones": supresiones, "reporte": carpeta / "REPORTE_VALIDACION_D011.md"}
