"""Validación de esquema y normalización de tipos (sin imputar ni corregir valores)."""
import ast
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from .carga import ErrorEsquema


def validar_columnas(tabla, esperadas):
    presentes = set(tabla.columnas)
    esperadas_set = set(esperadas)
    return {
        "faltantes": [c for c in esperadas if c not in presentes],
        "sobrantes": [c for c in tabla.columnas if c not in esperadas_set],
        "duplicadas": sorted({c for c in tabla.columnas if tabla.columnas.count(c) > 1}),
        "orden_igual": tabla.columnas == list(esperadas),
    }


def exigir_columnas(tabla, esperadas):
    r = validar_columnas(tabla, esperadas)
    if r["faltantes"] or r["duplicadas"]:
        raise ErrorEsquema(f"{tabla.nombre}: columnas faltantes {r['faltantes']} o repetidas "
                           f"{r['duplicadas']}. Compare el archivo con el diccionario de datos.")
    return r


def a_numero(texto):
    """Devuelve (valor, estado) con estado 'ok', 'vacio' o 'invalido'. Acepta coma decimal."""
    t = (texto or "").strip()
    if t == "":
        return None, "vacio"
    try:
        return float(t), "ok"
    except ValueError:
        pass
    if t.count(",") == 1 and "." not in t:
        try:
            return float(t.replace(",", ".")), "ok"
        except ValueError:
            pass
    return None, "invalido"


def a_fecha_hora(texto):
    t = (texto or "").strip()
    if t == "":
        return None, "vacio"
    try:
        return datetime.fromisoformat(t.replace("T", " ")), "ok"
    except ValueError:
        return None, "invalido"


def a_fecha(texto):
    valor, estado = a_fecha_hora(texto)
    return (valor.date() if valor else None), estado


def a_lista(texto):
    """Interpreta texto con formato de lista de Python o JSON. Vacío → lista vacía."""
    t = (texto or "").strip()
    if t == "":
        return [], "vacio"
    for interpretar in (ast.literal_eval, json.loads):
        try:
            valor = interpretar(t)
        except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
            continue
        return (valor, "ok") if isinstance(valor, list) else (None, "invalido")
    return None, "invalido"


def a_texto(texto):
    t = (texto or "").strip()
    return (t, "ok") if t else (None, "vacio")


CONVERSORES = {"texto": a_texto, "numero": a_numero, "fecha": a_fecha,
               "fecha_hora": a_fecha_hora, "lista": a_lista}


@dataclass
class TablaTipada:
    nombre: str
    columnas: list
    filas: list
    estados: dict  # columna -> Counter de 'ok' / 'vacio' / 'invalido'
    hogares: list = None  # hogar de cada fila (alineado con `filas`)

    def col(self, nombre):
        return self.columnas.index(nombre)

    def tiene(self, *nombres):
        return all(n in self.columnas for n in nombres)


def normalizar(tabla, tipos):
    """Convierte cada valor a su tipo. Los no interpretables quedan en None y se cuentan."""
    conversores = [CONVERSORES[tipos.get(c, "texto")] for c in tabla.columnas]
    estados = {c: Counter() for c in tabla.columnas}
    filas = []
    for fila in tabla.filas:
        nueva = []
        for columna, conv, valor in zip(tabla.columnas, conversores, fila):
            v, e = conv(valor)
            estados[columna][e] += 1
            nueva.append(v)
        filas.append(nueva)
    return TablaTipada(tabla.nombre, list(tabla.columnas), filas, estados, list(tabla.hogares))
