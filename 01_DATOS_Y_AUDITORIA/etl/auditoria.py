"""Orquestación de la auditoría de datos con el protocolo de divulgación D-010.

Interfaz pública: `ejecutar_auditoria`, que devuelve solo `ResultadoAgregado` (sin identificadores ni
conjuntos de hogares, con la supresión aplicada). `_cargar` y `_calcular` son internas (AUD-001).
"""
from datetime import datetime

from . import calidad as q
from .carga import ErrorETL, extraer_zip, leer_csv, verificar_zip
from .config import ESQUEMA, SHA256_ZIP_INVENTARIO, TIPOS, Parametros
from .esquema import normalizar, validar_columnas
from .reporte import (carpeta_nueva, escribir_normalizados, publicar, render_reporte, resumen_json,
                      verificar_sin_fechas, verificar_sin_identificadores)

MENSAJE_BLOQUEO = (
    "Ejecución sobre datos reales bloqueada: falta la confirmación explícita. La auditoría solo se "
    "ejecuta en local bajo el protocolo de salidas D-010 (que resolvió DP-09), con autorización expresa del "
    "usuario para cada ejecución. Añada --confirmo-ejecucion-local."
)

COLUMNAS_ID = ("id_service", "id_account", "id_bill")


def _asignar_hogares(tablas):
    """Asocia cada fila a su hogar (directo o vía la tabla factura → hogar) para los controles."""
    hogar_de_factura = {}
    fp = tablas.get("fecha_pago.csv")
    if fp is not None and {"id_bill", "id_service"} <= set(fp.columnas):
        i_b, i_s = fp.columnas.index("id_bill"), fp.columnas.index("id_service")
        for f in fp.filas:
            b, s = f[i_b].strip(), f[i_s].strip()
            hogar_de_factura[b] = s if hogar_de_factura.get(b, s) == s else None
    for t in tablas.values():
        if "id_service" in t.columnas:
            i = t.columnas.index("id_service")
            t.hogares = [f[i].strip() or None for f in t.filas]
        elif "id_bill" in t.columnas:
            i = t.columnas.index("id_bill")
            t.hogares = [hogar_de_factura.get(f[i].strip()) for f in t.filas]


def _cargar(rutas, sha_esperado):
    """INTERNA. Verifica, extrae y lee las tablas (datos protegidos con identificadores)."""
    sha = verificar_zip(rutas.zip_original, sha_esperado)
    extraidos = {r.name: r for r in extraer_zip(rutas.zip_original, rutas.dir_crudos)}
    tablas = {n: leer_csv(extraidos[n]) for n in ESQUEMA if n in extraidos}
    _asignar_hogares(tablas)
    return sha, extraidos, tablas


def _calcular(tablas, p):
    """INTERNA. Devuelve (hallazgos internos sin identificadores, tablas tipadas, identificadores).

    Las tablas tipadas y los identificadores son datos protegidos: solo sirven para escribir los
    normalizados locales y para bloquear un reporte que los contuviera; nunca se devuelven al usuario.
    """
    hallazgos, tipadas, identificadores = [], {}, set()
    for nombre, esperadas in ESQUEMA.items():
        if nombre not in tablas:
            hallazgos.append(q.no_ejecutable("Q00", nombre, "Archivo presente en el ZIP",
                                             "el archivo no está en el ZIP"))
            continue
        tabla = tablas[nombre]
        for col in COLUMNAS_ID:
            if col in tabla.columnas:
                i = tabla.columnas.index(col)
                identificadores |= {f[i].strip() for f in tabla.filas if f[i].strip()}
        r = validar_columnas(tabla, esperadas)
        hallazgos += [q.comprobar_conteo(tabla, p.filas_declaradas.get(nombre)),
                      q.comprobar_esquema(tabla, r), q.comprobar_duplicados_exactos(tabla),
                      q.comprobar_claves(tabla)]
        if r["faltantes"] or r["duplicadas"]:
            continue
        tipadas[nombre] = normalizar(tabla, TIPOS[nombre])
        hallazgos.append(q.comprobar_nulos_tipos(tipadas[nombre]))

    c = tipadas.get("consumos.csv")
    if c is not None:
        hallazgos += [q.comprobar_cobertura_horaria(c), q.comprobar_rangos(c, p.umbrales),
                      q.comprobar_constantes(c, p.umbrales)]
    else:
        hallazgos += [q.no_ejecutable(i, "consumos.csv", n, "consumos no disponible o con columnas faltantes")
                      for i, n in (("Q06", "Cobertura horaria"), ("Q08", "Rangos"), ("Q09", "Valores constantes"))]
    hallazgos.append(q.comprobar_fechas_periodo(tipadas, p))
    f = tipadas.get("facturas.csv")
    if f is not None:
        hallazgos += [q.comprobar_facturas(f, p), q.comprobar_conceptos(f, p.umbrales)]
    else:
        hallazgos += [q.no_ejecutable(i, "facturas.csv", n, "facturas no disponible o con columnas faltantes")
                      for i, n in (("Q10", "Consistencia de pagos"), ("Q11", "Conceptos"))]
    m = tipadas.get("dias_mora.csv")
    hallazgos.append(q.comprobar_mora(m, p) if m is not None else
                     q.no_ejecutable("Q12", "dias_mora.csv", "Días de mora", "tabla no disponible"))
    cu = tipadas.get("cuentas.csv")
    hallazgos += [q.comprobar_integridad(tipadas, p),
                  q.comprobar_cardinalidad_cuentas(cu) if cu is not None else
                  q.no_ejecutable("R02", "cuentas.csv", "Relación hogar ↔ cuenta", "tabla no disponible"),
                  q.comprobar_mora_facturas(tipadas, p), q.comprobar_facturas_vs_relacion(tipadas)]
    hallazgos.sort(key=lambda h: (h.id, h.tabla))
    return hallazgos, tipadas, identificadores


def ejecutar_auditoria(rutas, confirmado=False, parametros=None, sha_esperado=SHA256_ZIP_INVENTARIO,
                       marca=None):
    if not confirmado:
        raise ErrorETL(MENSAJE_BLOQUEO)
    p = parametros or Parametros()
    sha, extraidos, tablas = _cargar(rutas, sha_esperado)
    hallazgos, tipadas, identificadores = _calcular(tablas, p)

    marca = marca or datetime.now().strftime("%Y%m%d_%H%M%S")
    dir_ejecucion = carpeta_nueva(rutas.dir_resultados, f"ejecucion_{marca}")
    dir_normalizados = carpeta_nueva(rutas.dir_normalizados, f"ejecucion_{marca}")
    meta = {"ejecucion": dir_ejecucion.name, "sha256_zip_verificado": sha,
            "archivos_en_zip": len(extraidos),
            "archivos_esperados_ausentes": ", ".join(n for n in ESQUEMA if n not in extraidos) or "ninguno",
            "archivos_no_esperados": ", ".join(sorted(n for n in extraidos if n not in ESQUEMA)) or "ninguno",
            "periodo_supuesto_DIC": f"{p.periodo[0]} a {p.periodo[1]}", "fecha_corte_DIC": str(p.fecha_corte)}
    permitidas = {str(p.periodo[0]), str(p.periodo[1]), str(p.fecha_corte)}
    resultados, supresiones = publicar(hallazgos)
    texto = render_reporte(resultados, supresiones, meta)
    resumen = resumen_json(resultados, supresiones, meta)
    for contenido in (texto, resumen):
        verificar_sin_identificadores(contenido, identificadores)
        verificar_sin_fechas(contenido, permitidas)
    (dir_ejecucion / "REPORTE_CALIDAD_DATOS.md").write_text(texto, encoding="utf-8")
    (dir_ejecucion / "resumen_agregado.json").write_text(resumen, encoding="utf-8")
    rutas.reporte_agregado.write_text(texto, encoding="utf-8")
    escribir_normalizados(tipadas, dir_normalizados)
    return {"meta": meta, "hallazgos": resultados, "supresiones": supresiones,
            "dir_ejecucion": dir_ejecucion, "dir_normalizados": dir_normalizados}
