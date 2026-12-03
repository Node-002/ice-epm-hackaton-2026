"""Señales de comportamiento por hogar a partir de las lecturas horarias (C1).

Entrada: lecturas (hogar, fecha_hora, cons, injec). `cons` está en kWh por hora (F-10).
Salida por hogar (dato PROTEGIDO, solo local): perfil horario, carga base, intensidad,
variabilidad, autogeneración y metadatos de calidad.
"""
import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from statistics import mean, median, pstdev

from .config_c1 import BLOQUES, ParametrosC1


@dataclass
class SenalesHogar:
    hogar: str
    dias_completos: int
    horas_validas: int
    horas_excluidas_corrida_cero: int
    lecturas_duplicadas: int = 0  # filas con la misma fecha y hora que una anterior (se descartan)
    consumo_diario_kwh: float = None  # media de los días completos
    carga_base_kwh_h: float = None  # mediana diaria del mínimo horario
    fraccion_base: float = None  # carga base × 24 / consumo diario medio
    perfil: list = None  # 24 participaciones (suman 1), todos los días completos
    perfil_laborable: list = None  # lunes a viernes (sin festivos: limitación)
    perfil_fin_semana: list = None
    bloques: dict = field(default_factory=dict)  # participación por bloque horario
    cv_diario: float = None
    cv_mensual: float = None
    meses_validos: int = 0
    fraccion_horas_inyeccion: float = None
    razon_inyeccion_consumo: float = None
    apto_segmentacion: bool = False

    @property
    def log_consumo_diario(self):
        return math.log(self.consumo_diario_kwh) if self.consumo_diario_kwh else None

    def vector(self, variables):
        valores = {**self.bloques, "fraccion_base": self.fraccion_base,
                   "log_consumo_diario": self.log_consumo_diario, "cv_diario": self.cv_diario}
        return [valores[v] for v in variables]


def _horas_corrida_cero(lecturas, minimo):
    """Devuelve el conjunto de horas (datetime) en corridas de cons == 0 de al menos `minimo` horas
    consecutivas (horas contiguas, sin saltos)."""
    excluidas, corrida = set(), []
    if minimo <= 0:  # 0 desactiva la exclusión (análisis de sensibilidad)
        return excluidas
    previo = None
    for momento, cons, _ in lecturas:
        contigua = previo is not None and momento - previo == timedelta(hours=1)
        if cons == 0 and (contigua or not corrida):
            corrida.append(momento)
        else:
            if len(corrida) >= minimo:
                excluidas.update(corrida)
            corrida = [momento] if cons == 0 else []
        previo = momento
    if len(corrida) >= minimo:
        excluidas.update(corrida)
    return excluidas


def _perfil(dias):
    """Media por hora de los días dados (lista de listas de 24 valores), normalizada a suma 1."""
    if not dias:
        return None
    por_hora = [mean(d[h] for d in dias) for h in range(24)]
    total = sum(por_hora)
    return [v / total for v in por_hora] if total > 0 else None


def _cv(valores):
    m = mean(valores) if valores else 0
    return pstdev(valores) / m if len(valores) >= 2 and m > 0 else None


def senales_hogar(hogar, lecturas, p=ParametrosC1()):
    """`lecturas`: lista de (datetime, cons, injec) de un hogar; cons o injec pueden ser None."""
    lecturas = sorted((x for x in lecturas if x[0] is not None), key=lambda x: x[0])
    # Duplicados de fecha y hora: se conserva la primera lectura y se cuentan las demás.
    unicas, vistos, duplicadas = [], set(), 0
    for x in lecturas:
        if x[0] in vistos:
            duplicadas += 1
            continue
        vistos.add(x[0])
        unicas.append(x)
    lecturas = unicas
    excluidas = _horas_corrida_cero(lecturas, p.horas_corrida_cero)
    por_dia = defaultdict(dict)
    iny_horas, iny_kwh, cons_kwh, horas_validas = 0, 0.0, 0.0, 0
    for momento, cons, injec in lecturas:
        if cons is None or cons < 0 or momento in excluidas or momento.minute or momento.second:
            continue
        por_dia[momento.date()][momento.hour] = cons
        horas_validas += 1
        cons_kwh += cons
        if injec is not None and injec > 0:
            iny_horas += 1
            iny_kwh += injec
    completos = {d: [h[i] for i in range(24)] for d, h in por_dia.items() if len(h) >= p.horas_dia_completo}
    s = SenalesHogar(hogar, len(completos), horas_validas, len(excluidas), duplicadas)
    if horas_validas:
        s.fraccion_horas_inyeccion = iny_horas / horas_validas
        s.razon_inyeccion_consumo = iny_kwh / cons_kwh if cons_kwh > 0 else None
    if not completos:
        return s
    totales = [sum(v) for v in completos.values()]
    s.consumo_diario_kwh = mean(totales)
    s.carga_base_kwh_h = median(min(v) for v in completos.values())
    s.fraccion_base = (s.carga_base_kwh_h * 24 / s.consumo_diario_kwh) if s.consumo_diario_kwh > 0 else None
    s.perfil = _perfil(list(completos.values()))
    s.perfil_laborable = _perfil([v for d, v in completos.items() if d.weekday() < 5])
    s.perfil_fin_semana = _perfil([v for d, v in completos.items() if d.weekday() >= 5])
    if s.perfil:
        s.bloques = {nombre: sum(s.perfil[h] for h in horas) for nombre, horas in BLOQUES.items()}
    s.cv_diario = _cv(totales)
    por_mes = defaultdict(list)
    for d, v in completos.items():
        por_mes[(d.year, d.month)].append(sum(v))
    # Total mensual normalizado por día (los meses tienen distinto número de días completos).
    mensuales = [mean(v) for v in por_mes.values() if len(v) >= p.min_dias_mes]
    s.meses_validos = len(mensuales)
    s.cv_mensual = _cv(mensuales)
    s.apto_segmentacion = (s.dias_completos >= p.min_dias_completos and s.consumo_diario_kwh > 0
                           and None not in s.vector(p.variables_segmentacion))
    return s
