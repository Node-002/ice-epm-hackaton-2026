"""Carga segura: verificación del ZIP, extracción sin sobrescribir y lectura de CSV."""
import csv
import hashlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


class ErrorETL(Exception):
    """Error del ETL con un mensaje comprensible para el usuario."""


class ErrorIntegridad(ErrorETL):
    pass


class ErrorEsquema(ErrorETL):
    pass


def sha256_archivo(ruta, bloque=1 << 20):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(bloque), b""):
            h.update(trozo)
    return h.hexdigest()


def verificar_zip(ruta, sha_esperado):
    ruta = Path(ruta)
    if not ruta.is_file():
        raise ErrorIntegridad(f"No existe el ZIP original: {ruta}")
    real = sha256_archivo(ruta)
    if real != sha_esperado:
        raise ErrorIntegridad("La huella SHA-256 del ZIP no coincide con la del inventario: "
                              "el archivo cambió o no es el original. No se continúa.")
    return real


def extraer_zip(ruta_zip, destino):
    """Extrae los archivos del ZIP en `destino`. Nunca sobrescribe un archivo distinto."""
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    rutas = []
    with zipfile.ZipFile(ruta_zip) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            nombre = PurePosixPath(info.filename)
            if nombre.is_absolute() or ".." in nombre.parts or len(nombre.parts) != 1:
                raise ErrorIntegridad(f"Ruta no permitida dentro del ZIP: {info.filename!r}")
            salida = destino / nombre.name
            contenido = z.read(info)
            if salida.exists():
                if hashlib.sha256(salida.read_bytes()).digest() != hashlib.sha256(contenido).digest():
                    raise ErrorIntegridad(f"{salida.name} ya existe en {destino} con contenido distinto; "
                                          "no se sobrescribe. Muévalo o bórrelo usted si corresponde.")
            else:
                salida.write_bytes(contenido)
            rutas.append(salida)
    return rutas


@dataclass
class Tabla:
    """Tabla tal como viene en el archivo: textos sin interpretar."""
    nombre: str
    columnas: list
    filas: list
    delimitador: str
    codificacion: str
    indices_mal_formados: list
    lineas_vacias: int
    hogares: list = None  # hogar de cada fila (para controles de divulgación); se asigna después

    @property
    def filas_mal_formadas(self):
        return len(self.indices_mal_formados)

    def indice(self, columna):
        try:
            return self.columnas.index(columna)
        except ValueError:
            raise ErrorEsquema(f"{self.nombre}: falta la columna {columna!r}") from None


def _detectar_delimitador(primera_linea):
    candidatos = [",", ";", "\t", "|"]
    return max(candidatos, key=primera_linea.count) if any(c in primera_linea for c in candidatos) else ","


def leer_csv(ruta):
    ruta = Path(ruta)
    crudo = ruta.read_bytes()
    try:
        texto, codificacion = crudo.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        texto, codificacion = crudo.decode("latin-1"), "latin-1"
    if not texto.strip():
        raise ErrorEsquema(f"{ruta.name}: el archivo está vacío")
    delimitador = _detectar_delimitador(texto.splitlines()[0])
    filas = list(csv.reader(io.StringIO(texto, newline=""), delimiter=delimitador))
    encabezado = [c.strip() for c in filas[0]]
    cuerpo = [f for f in filas[1:] if f]
    vacias = len(filas) - 1 - len(cuerpo)
    n = len(encabezado)
    mal_formadas = [k for k, f in enumerate(cuerpo) if len(f) != n]
    # Se alinea cada fila al encabezado sin perder la cuenta de las mal formadas.
    cuerpo = [(f + [""] * n)[:n] for f in cuerpo]
    return Tabla(ruta.name, encabezado, cuerpo, delimitador, codificacion, mal_formadas, vacias,
                 [None] * len(cuerpo))
