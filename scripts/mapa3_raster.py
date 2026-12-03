"""Población por distrito en Pasco (WorldPop 2000 y 2020) y mapa del cambio.

Uso (desde la carpeta mapas_moraruiz):
    .venv\\Scripts\\python.exe scripts\\mapa3_raster.py

Pasos:
  1. Recorta los dos rasters de WorldPop (1 km) al departamento de Pasco y los
     guarda en datos/pasco_pob_2000.tif y datos/pasco_pob_2020.tif.
  2. Suma la población de las celdas de cada distrito (GADM nivel 3) con
     rasterstats. Una celda cuenta para un distrito si su centro cae dentro.
  3. Calcula el cambio porcentual 2000-2020 y la densidad 2020 (hab/km²),
     con el área medida en UTM 18S.
  4. Guarda mapas/indicadores.csv y mapas/mapa3_raster.png (200 dpi).
"""

from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib import patheffects
from matplotlib.colors import BoundaryNorm, ListedColormap
from rasterio.mask import mask
from rasterstats import zonal_stats

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
GADM3 = DATOS / "gadm41_PER_3.json"
ANIOS = [2000, 2020]
SALIDA_CSV = RAIZ / "mapas" / "indicadores.csv"
SALIDA_PNG = RAIZ / "mapas" / "mapa3_raster.png"
NODATA = -99999.0


def recortar(anio: int, region: gpd.GeoDataFrame) -> Path:
    origen = DATOS / f"per_ppp_{anio}_1km_Aggregated.tif"
    destino = DATOS / f"pasco_pob_{anio}.tif"
    with rasterio.open(origen) as src:
        geom = region.to_crs(src.crs).union_all()
        datos, transform = mask(src, [geom], crop=True, nodata=NODATA)
        perfil = src.profile | {
            "height": datos.shape[1], "width": datos.shape[2],
            "transform": transform, "nodata": NODATA, "compress": "deflate",
        }
    with rasterio.open(destino, "w", **perfil) as dst:
        dst.write(datos)
    validos = datos[datos != NODATA]
    print(f"Recorte {anio}: {datos.shape[2]} x {datos.shape[1]} celdas, "
          f"población total {validos.sum():,.0f} -> {destino.name}")
    return destino


def main() -> None:
    distritos = gpd.read_file(GADM3)
    distritos = distritos[distritos["NAME_1"] == "Pasco"][["GID_3", "NAME_2", "NAME_3", "geometry"]]
    distritos = distritos.rename(columns={"NAME_2": "provincia", "NAME_3": "distrito"}).reset_index(drop=True)
    print(f"Distritos de Pasco en GADM: {len(distritos)}")

    # 1. Recorte de los rasters
    rasters = {anio: recortar(anio, distritos) for anio in ANIOS}

    # 2. Población por distrito
    for anio, ruta in rasters.items():
        stats = zonal_stats(distritos, str(ruta), stats=["sum", "count"], nodata=NODATA)
        distritos[f"pob_{anio}"] = [s["sum"] for s in stats]
        distritos[f"celdas_{anio}"] = [s["count"] for s in stats]

    # 3. Indicadores
    distritos["area_km2"] = distritos.to_crs(32718).area / 1e6
    distritos["cambio_pct"] = (distritos["pob_2020"] / distritos["pob_2000"] - 1) * 100
    distritos["densidad_2020"] = distritos["pob_2020"] / distritos["area_km2"]

    tabla = distritos.drop(columns=["geometry", "celdas_2020"]).rename(columns={"celdas_2000": "celdas"})
    tabla = tabla.round({"pob_2000": 0, "pob_2020": 0, "area_km2": 1, "cambio_pct": 1, "densidad_2020": 1})
    tabla = tabla.sort_values(["provincia", "distrito"])
    SALIDA_CSV.parent.mkdir(exist_ok=True)
    tabla.to_csv(SALIDA_CSV, index=False, encoding="utf-8-sig")
    print(f"Tabla guardada en: {SALIDA_CSV}")
    print(f"Población Pasco por distritos: 2000 = {tabla['pob_2000'].sum():,.0f}, "
          f"2020 = {tabla['pob_2020'].sum():,.0f}")

    # 4. Mapa del cambio porcentual (divergente: rojo = pierde, azul = gana)
    limites = [-100, -20, -10, -0.0001, 0.0001, 10, 20, 40, 1000]
    etiquetas = ["Menos de -20 %", "-20 % a -10 %", "-10 % a 0 %", "",
                 "0 % a 10 %", "10 % a 20 %", "20 % a 40 %", "Más de 40 %"]
    colores = ["#b2182b", "#e3707a", "#f4b9be", "#f0efec", "#b7d3f6", "#6da7ec", "#2a78d6", "#0d366b"]
    presentes = np.unique(np.digitize(distritos["cambio_pct"], limites[1:-1]))
    cmap = ListedColormap(colores)
    norma = BoundaryNorm(limites, cmap.N)

    # Cada distrito lleva un número (orden de la tabla) y la lista al costado da
    # nombre y cambio. Los distritos chicos del oeste se ven en un recuadro ampliado.
    d = distritos.sort_values(["provincia", "distrito"]).reset_index(drop=True).to_crs(32718)
    d["n"] = range(1, len(d) + 1)
    oeste = d[d["provincia"] != "Oxapampa"]
    halo = [patheffects.withStroke(linewidth=2.2, foreground="white")]

    fig = plt.figure(figsize=(13, 7.5))
    ax = fig.add_axes((0.0, 0.07, 0.43, 0.76))
    ax_zoom = fig.add_axes((0.42, 0.07, 0.34, 0.76))

    def numerar(eje, filas, tam):
        for _, fila in filas.iterrows():
            p = fila.geometry.representative_point()
            eje.annotate(str(fila["n"]), xy=(p.x, p.y), ha="center", va="center",
                         fontsize=tam, fontweight="bold", color="#222222", path_effects=halo)

    for eje, capa in [(ax, d), (ax_zoom, oeste)]:
        capa.plot(ax=eje, column="cambio_pct", cmap=cmap, norm=norma, edgecolor="white", linewidth=0.7)
        eje.set_axis_off()
    numerar(ax, d[d["provincia"] == "Oxapampa"], 8)
    numerar(ax_zoom, oeste, 7.5)

    x0, y0, x1, y1 = oeste.total_bounds
    ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False,
                               edgecolor="#555555", linewidth=0.8, linestyle="--"))
    ax.annotate("Ampliado →", xy=(x0, y1), xytext=(0, 4), textcoords="offset points",
                fontsize=7.5, color="#555555")
    ax_zoom.set_title("Provincias de Pasco y Daniel A. Carrión (ampliado)",
                      fontsize=8.5, color="#555555", loc="left")

    from matplotlib.patches import Patch
    manijas = [Patch(facecolor=colores[i], label=etiquetas[i]) for i in presentes if etiquetas[i]]
    ax.legend(handles=manijas, title="Cambio de población 2000–2020", loc="upper left",
              frameon=False, fontsize=8.5, title_fontsize=9, alignment="left")

    # Lista de distritos, agrupada por provincia
    y = 0.83
    for provincia, grupo in d.groupby("provincia", sort=False):
        fig.text(0.78, y, provincia, fontsize=8, fontweight="bold", va="top")
        y -= 0.024
        for _, fila in grupo.iterrows():
            fig.text(0.78, y, f"{fila['n']:>2}  {fila['distrito']}", fontsize=7.5, va="top")
            fig.text(0.985, y, f"{fila['cambio_pct']:+.0f} %", fontsize=7.5, va="top", ha="right")
            y -= 0.0225
        y -= 0.01

    fig.text(0.01, 0.955, "Pasco: cambio de población por distrito, 2000–2020",
             fontsize=14, fontweight="bold", ha="left", va="top")
    fig.text(0.01, 0.905, f"{len(d)} distritos; población estimada en celdas de 1 km",
             fontsize=10, color="#555555", ha="left", va="top")
    fig.text(0.01, 0.02,
             "Fuente: WorldPop, Global 2000–2020, personas por celda de 1 km (sin ajuste ONU). "
             "Límites: GADM 4.1.",
             fontsize=7.5, color="#555555", ha="left", va="bottom")
    fig.savefig(SALIDA_PNG, dpi=200, facecolor="white")
    print(f"Mapa guardado en: {SALIDA_PNG}")


if __name__ == "__main__":
    main()
