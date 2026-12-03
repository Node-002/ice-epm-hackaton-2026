"""Configuración del ETL.

El esquema, los conteos y las fechas vienen del diccionario de datos
(00_PROBLEMA/diccionario-datos.pdf, «DIC») y del inventario de archivos.
Son DECLARACIONES: la auditoría las contrasta con los datos, no las da por ciertas.
"""
import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

RAIZ_DATOS = Path(__file__).resolve().parents[1]  # 01_DATOS_Y_AUDITORIA

# Huella SHA-256 esperada del ZIP de datos del reto. No se publica en el repositorio: cada equipo
# autorizado la define en local con la variable de entorno ICE_EPM_SHA256_ZIP. Si no está definida,
# la verificación del ZIP falla y no se procesa ningún dato (comportamiento seguro por defecto).
SHA256_ZIP_INVENTARIO = os.environ.get("ICE_EPM_SHA256_ZIP", "").strip().lower()

ESQUEMA = {
    "consumos.csv": ["id_service", "date", "cons", "injec", "reactive_in", "reactive_in_ex",
                     "reactive_cap", "reactive_ex", "ia", "ib", "ic", "va", "vb", "vc"],
    "facturas.csv": ["id_service", "id_account", "date", "date_expiration", "date_payment",
                     "state", "payment_value", "concepts", "platform_payments"],
    "dias_mora.csv": ["id_bill", "due_date", "days"],
    "fecha_pago.csv": ["id_bill", "id_service"],
    "cuentas.csv": ["id_account", "account_category", "id_service"],
}

_NUMERICAS_CONSUMO = ESQUEMA["consumos.csv"][2:]
TIPOS = {
    "consumos.csv": {"id_service": "texto", "date": "fecha_hora",
                     **{c: "numero" for c in _NUMERICAS_CONSUMO}},
    "facturas.csv": {"id_service": "texto", "id_account": "texto", "date": "fecha",
                     "date_expiration": "fecha", "date_payment": "fecha", "state": "texto",
                     "payment_value": "numero", "concepts": "lista", "platform_payments": "lista"},
    "dias_mora.csv": {"id_bill": "texto", "due_date": "fecha", "days": "numero"},
    "fecha_pago.csv": {"id_bill": "texto", "id_service": "texto"},
    "cuentas.csv": {"id_account": "texto", "account_category": "texto", "id_service": "texto"},
}

# Columnas que pueden venir vacías según el DIC.
OPCIONALES = {"facturas.csv": {"date_payment", "platform_payments"}}

# Claves candidatas a verificar (no se suponen únicas).
CLAVES = {
    "consumos.csv": [("id_service", "date")],
    "facturas.csv": [("id_service", "date"), ("id_service", "date_expiration")],
    "dias_mora.csv": [("id_bill",)],
    "fecha_pago.csv": [("id_bill",)],
    "cuentas.csv": [("id_service",), ("id_account",)],
}

FILAS_DECLARADAS = {"consumos.csv": 249450, "facturas.csv": 345, "dias_mora.csv": 32,
                    "fecha_pago.csv": 324, "cuentas.csv": 22}
HOGARES_DECLARADOS = 22
FECHA_CORTE = date(2026, 9, 14)
# DIC: «abril de 2025 a septiembre de 2026». Los días exactos no constan.
PERIODO_DECLARADO = (date(2025, 4, 1), date(2026, 9, 30))
ESTADOS_FACTURA = frozenset({"Pagada", "Pendiente", "Cancelada"})

# Umbrales de cribado [HIP]: no son reglas de EPM; solo marcan casos para revisar.
UMBRALES = {
    "voltaje_min": 90.0,          # se ignoran ceros (fases no usadas)
    "voltaje_max": 280.0,
    "horas_constantes": 24,       # corrida mínima de valores idénticos de `cons`
    "factor_iqr_extremos": 3.0,   # extremo si > Q3 + k·IQR (sobre valores > 0)
    "tolerancia_pesos": 1.0,      # para reconciliar conceptos y valor a pagar
}


@dataclass(frozen=True)
class Parametros:
    filas_declaradas: dict = field(default_factory=lambda: dict(FILAS_DECLARADAS))
    hogares_declarados: int = HOGARES_DECLARADOS
    fecha_corte: date = FECHA_CORTE
    periodo: tuple = PERIODO_DECLARADO
    umbrales: dict = field(default_factory=lambda: dict(UMBRALES))


@dataclass(frozen=True)
class Rutas:
    zip_original: Path
    dir_crudos: Path
    dir_normalizados: Path
    dir_resultados: Path
    reporte_agregado: Path

    @classmethod
    def por_defecto(cls):
        r = RAIZ_DATOS
        return cls(zip_original=r / "01_DATOS_ORIGINALES" / "datos-reto.zip",
                   dir_crudos=r / "02_DATOS_EXTRAIDOS" / "crudos",
                   dir_normalizados=r / "02_DATOS_EXTRAIDOS" / "normalizados",
                   dir_resultados=r / "03_RESULTADOS_AUDITORIA",
                   reporte_agregado=r / "REPORTE_CALIDAD_DATOS.md")
