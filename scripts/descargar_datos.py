"""Descarga los datos del proyecto a la carpeta datos/ y descomprime los .zip.

Uso (desde la carpeta mapas_moraruiz):
    .venv\\Scripts\\python.exe scripts\\descargar_datos.py

Si un archivo ya existe en datos/, no se vuelve a descargar.
Si una descarga falla, el script sigue con las demás y al final muestra un resumen.
"""

import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

URLS = [
    # Compromisos abiertos en espacios de diálogo (PCM, Plataforma de Datos Abiertos)
    "https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
    # Límites administrativos GADM 4.1: departamentos (nivel 1) y distritos (nivel 3)
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
    # Población WorldPop 1 km, años 2000 y 2020
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif",
]

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "datos"
CABECERAS = {"User-Agent": "descargar-datos-python/1.0"}


def nombre_archivo(url: str) -> str:
    return unquote(Path(urlparse(url).path).name)


def tamano_legible(n_bytes: int) -> str:
    for unidad in ["B", "KB", "MB", "GB"]:
        if n_bytes < 1024 or unidad == "GB":
            return f"{n_bytes:.1f} {unidad}" if unidad != "B" else f"{n_bytes} B"
        n_bytes /= 1024


def descargar(url: str, destino: Path) -> None:
    temporal = destino.with_name(destino.name + ".part")
    with requests.get(url, headers=CABECERAS, stream=True, timeout=(30, 120)) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length", 0))
        bajado = 0
        with open(temporal, "wb") as f:
            for bloque in r.iter_content(chunk_size=1024 * 1024):
                f.write(bloque)
                bajado += len(bloque)
                if total:
                    print(f"\r   {bajado / total:6.1%} de {tamano_legible(total)}", end="", flush=True)
        print()
    if total and bajado != total:
        temporal.unlink(missing_ok=True)
        raise IOError(f"descarga incompleta ({bajado} de {total} bytes)")
    temporal.replace(destino)


def descomprimir(zip_path: Path, carpeta: Path) -> list[Path]:
    extraidos = []
    with zipfile.ZipFile(zip_path) as z:
        for miembro in z.infolist():
            ruta = (carpeta / miembro.filename).resolve()
            if carpeta.resolve() not in ruta.parents:  # evita rutas fuera de datos/
                raise ValueError(f"ruta sospechosa dentro del zip: {miembro.filename}")
            z.extract(miembro, carpeta)
            extraidos.append(ruta)
    return extraidos


def main() -> int:
    CARPETA_DATOS.mkdir(exist_ok=True)
    resumen, errores = [], []

    for url in URLS:
        nombre = nombre_archivo(url)
        destino = CARPETA_DATOS / nombre
        print(f"-> {nombre}")
        try:
            if destino.exists():
                print("   ya existe, no se descarga de nuevo")
            else:
                descargar(url, destino)
            resumen.append(destino)
            if destino.suffix.lower() == ".zip":
                for archivo in descomprimir(destino, CARPETA_DATOS):
                    print(f"   descomprimido: {archivo.name}")
                    resumen.append(archivo)
        except Exception as e:  # seguimos con los demás archivos
            print(f"   ERROR: {e}")
            errores.append((nombre, str(e)))

    print("\nArchivos en datos/:")
    for archivo in resumen:
        print(f"   {archivo.name:70s} {tamano_legible(archivo.stat().st_size):>10s}")

    if errores:
        print("\nNo se pudieron descargar:")
        for nombre, motivo in errores:
            print(f"   {nombre}: {motivo}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
