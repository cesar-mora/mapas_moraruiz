"""Mapa coroplético: número de compromisos por departamento.

Uso (desde la carpeta mapas_moraruiz):
    .venv\\Scripts\\python.exe scripts\\mapa2_coropleta.py

Cuenta los compromisos por la columna REGIÓN del CSV (no por las coordenadas, que
tienen errores) y los une a los límites de GADM nivel 1 por nombre, sin tildes ni
espacios. Los departamentos sin compromisos quedan en gris.
Guarda mapas/mapa2_coropleta.png a 200 dpi.
"""

import unicodedata
from pathlib import Path

import geopandas as gpd
import mapclassify
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
GADM = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"

# Rampa secuencial de un solo tono (claro = pocos, oscuro = muchos)
AZULES = ["#b7d3f6", "#6da7ec", "#2a78d6", "#1c5cab", "#0d366b"]
GRIS_SIN_DATOS = "#dcdcd8"
BORDE = "white"


def clave(nombre: str) -> str:
    """Nombre sin tildes, sin espacios y en mayúsculas, para unir CSV y GADM."""
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return sin_tildes.replace(" ", "").upper()


def main() -> None:
    df = pd.read_csv(CSV, sep=";", encoding="latin-1", dtype=str)
    conteo = df.groupby(df["REGIÓN"].map(clave)).size().rename("compromisos")

    deps = gpd.read_file(GADM)[["NAME_1", "geometry"]]
    deps["clave"] = deps["NAME_1"].map(clave)
    deps = deps.merge(conteo, left_on="clave", right_index=True, how="left")

    sin_unir = set(conteo.index) - set(deps["clave"])
    if sin_unir:
        raise ValueError(f"Regiones del CSV que no coinciden con GADM: {sin_unir}")
    print(f"Compromisos en el CSV: {len(df)}; unidos al mapa: {int(deps['compromisos'].sum())}")
    print(f"Departamentos con datos: {deps['compromisos'].notna().sum()} de {len(deps)}")

    # Proyección UTM 18S para que el Perú no se vea deformado
    deps = deps.to_crs(32718)
    con_datos = deps[deps["compromisos"].notna()].copy()
    sin_datos = deps[deps["compromisos"].isna()]

    clases = mapclassify.NaturalBreaks(con_datos["compromisos"], k=len(AZULES))
    con_datos["clase"] = clases.yb

    fig, ax = plt.subplots(figsize=(7.5, 9.5))
    sin_datos.plot(ax=ax, color=GRIS_SIN_DATOS, edgecolor=BORDE, linewidth=0.8)
    for i, color in enumerate(AZULES):
        con_datos[con_datos["clase"] == i].plot(ax=ax, color=color, edgecolor=BORDE, linewidth=0.8)

    # Número de compromisos sobre cada departamento con datos
    for _, fila in con_datos.iterrows():
        punto = fila.geometry.representative_point()
        oscuro = fila["clase"] >= 2
        ax.annotate(
            f"{int(fila['compromisos'])}",
            xy=(punto.x, punto.y),
            ha="center", va="center", fontsize=8, fontweight="bold",
            color="white" if oscuro else "#222222",
        )

    # Leyenda con los rangos de cada clase
    limites = [int(con_datos["compromisos"].min()) - 1] + [int(b) for b in clases.bins]
    etiquetas = [f"{limites[i] + 1} – {limites[i + 1]}" for i in range(len(AZULES))]
    manijas = [Patch(facecolor=c, edgecolor="none", label=e) for c, e in zip(AZULES, etiquetas)]
    manijas.append(Patch(facecolor=GRIS_SIN_DATOS, edgecolor="none", label="Sin compromisos"))
    ax.legend(
        handles=manijas, title="N.° de compromisos", loc="lower left",
        frameon=False, fontsize=9, title_fontsize=9, alignment="left",
    )

    ax.set_title(
        "Compromisos en espacios de diálogo por departamento",
        fontsize=13, fontweight="bold", loc="left", pad=12,
    )
    ax.text(
        0, 1.0, f"Perú, {len(df)} compromisos registrados a junio de 2026",
        transform=ax.transAxes, fontsize=9.5, color="#555555", va="bottom",
    )
    fig.text(
        0.02, 0.015,
        "Fuente: PCM, Compromisos Abiertos en Espacios de Diálogo (jun. 2026), "
        "Plataforma Nacional de Datos Abiertos.\nLímites: GADM 4.1.",
        fontsize=7.5, color="#555555", ha="left", va="bottom",
    )
    ax.set_axis_off()
    fig.tight_layout(rect=(0, 0.04, 1, 1))

    SALIDA.parent.mkdir(exist_ok=True)
    fig.savefig(SALIDA, dpi=200, facecolor="white")
    print(f"Guardado en: {SALIDA}")


if __name__ == "__main__":
    main()
