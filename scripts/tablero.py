"""Tablero en un solo archivo: index.html, en la raíz del repositorio.

Uso (desde la carpeta mapas_moraruiz):
    .venv\\Scripts\\python.exe scripts\\mapa3_raster.py   # antes, una vez: crea los recortes de Pasco
    .venv\\Scripts\\python.exe scripts\\tablero.py
    .venv\\Scripts\\python.exe scripts\\ver_mapas.py      # para verlo con el fondo de OpenStreetMap

Contenido: título, cuatro cifras clave y cuatro mapas de folium, uno debajo de otro:
  1. Puntos de compromisos (con las mismas correcciones de coordenadas que mapa1_puntos.py).
  2. Mapa de calor de esos puntos.
  3. Coropleta de compromisos por departamento, con el dato al pasar el cursor.
  4. Pasco: grilla de población WorldPop 2020 y cambio 2000-2020 por distrito, como capas.
Cada mapa va dentro de un <iframe srcdoc>, así todo queda en un solo archivo.
"""

import html
import sys
from pathlib import Path

import folium
import geopandas as gpd
import mapclassify
import numpy as np
import pandas as pd
import rasterio
from folium.plugins import HeatMap, MarkerCluster
from matplotlib.colors import to_rgba

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapa1_puntos import a_numero  # noqa: E402
from mapa2_coropleta import AZULES, GRIS_SIN_DATOS, clave  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
CSV = DATOS / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
SALIDA = RAIZ / "index.html"
CENTRO_PERU = [-9.3, -75.0]

NOMBRES_DEP = {  # GADM escribe algunos nombres sin espacios
    "LaLibertad": "La Libertad", "MadredeDios": "Madre de Dios", "SanMartín": "San Martín",
    "Lima": "Lima Metropolitana", "LimaProvince": "Lima (región)",
}

# Cambio de población: rojo = pierde, azul = gana (mismos cortes que mapa3_raster.py)
CORTES_CAMBIO = [-100, -20, -10, 0, 10, 20, 40, 500]
COLORES_CAMBIO = ["#b2182b", "#e3707a", "#f4b9be", "#b7d3f6", "#6da7ec", "#2a78d6", "#0d366b"]
# Grilla de población: un solo tono (morado), cortes casi logarítmicos
CORTES_GRILLA = [0, 2, 5, 10, 50, 500, 7000]
COLORES_GRILLA = ["#efedf5", "#cbc9e2", "#9e9ac8", "#756bb1", "#54278f", "#3f007d"]


def mapa_base(location, zoom) -> folium.Map:
    return folium.Map(location=location, zoom_start=zoom, tiles="OpenStreetMap", control_scale=True)


def leyenda(m: folium.Map, titulo: str, items: list[tuple[str, str]], lado: str = "left") -> None:
    """Leyenda con casillas de color, fija en una esquina inferior del mapa."""
    filas = "".join(
        f'<div><span style="display:inline-block;width:14px;height:14px;background:{c};'
        f'margin-right:6px;vertical-align:-2px;border-radius:2px"></span>{html.escape(t)}</div>'
        for c, t in items)
    caja = (f'<div style="position:absolute;bottom:48px;{lado}:10px;z-index:1000;background:rgba(255,255,255,.92);'
            f'padding:8px 10px;border-radius:6px;font:12px/1.5 system-ui,sans-serif;color:#222;'
            f'box-shadow:0 1px 4px rgba(0,0,0,.25)"><b>{html.escape(titulo)}</b>{filas}</div>')
    m.get_root().html.add_child(folium.Element(caja))


def leer_compromisos() -> pd.DataFrame:
    df = pd.read_csv(CSV, sep=";", encoding="latin-1", dtype=str)
    df["lon"] = a_numero(df["LONGITUD"])
    df["lat"] = a_numero(df["LATITUD"])
    positivas = df["lat"] > 0
    df.loc[positivas, "lat"] = -df.loc[positivas, "lat"]
    return df


def mapa_puntos(df: pd.DataFrame) -> folium.Map:
    m = mapa_base(CENTRO_PERU, 5)
    grupo = MarkerCluster().add_to(m)
    for _, f in df.dropna(subset=["lat", "lon"]).iterrows():
        popup = (f"<b>Caso:</b> {html.escape(f['NOMBRE DEL CASO'])}<br>"
                 f"<b>Región:</b> {html.escape(f['REGIÓN'])}<br>"
                 f"<b>Tipo de compromiso:</b> {html.escape(f['TIPO DE COMPROMISO'])}")
        folium.CircleMarker([f["lat"], f["lon"]], radius=6, color="#b2182b", fill=True,
                            fill_opacity=0.7, popup=folium.Popup(popup, max_width=350)).add_to(grupo)
    return m


def mapa_calor(df: pd.DataFrame) -> folium.Map:
    m = mapa_base(CENTRO_PERU, 5)
    # Un peso por ubicación = número de compromisos en ese punto
    pesos = df.dropna(subset=["lat", "lon"]).groupby(["lat", "lon"]).size().reset_index(name="n")
    HeatMap(pesos[["lat", "lon", "n"]].values.tolist(), radius=25, blur=20, min_opacity=0.3,
            max_zoom=8).add_to(m)
    return m


def mapa_coropleta(df: pd.DataFrame) -> tuple[folium.Map, pd.Series]:
    conteo = df.groupby(df["REGIÓN"].map(clave)).size().rename("compromisos")
    deps = gpd.read_file(DATOS / "gadm41_PER_1.json")[["NAME_1", "geometry"]]
    deps["clave"] = deps["NAME_1"].map(clave)
    deps = deps.merge(conteo, left_on="clave", right_index=True, how="left")
    deps["nombre"] = deps["NAME_1"].map(lambda n: NOMBRES_DEP.get(n, n))
    deps["texto"] = deps["compromisos"].map(lambda v: "Sin compromisos" if pd.isna(v) else f"{int(v)}")
    deps["geometry"] = deps.geometry.simplify(0.005)

    con = deps["compromisos"].notna()
    clases = mapclassify.NaturalBreaks(deps.loc[con, "compromisos"], k=len(AZULES))
    deps["color"] = GRIS_SIN_DATOS
    deps.loc[con, "color"] = [AZULES[c] for c in clases.yb]

    m = mapa_base(CENTRO_PERU, 5)
    folium.GeoJson(
        deps[["nombre", "texto", "color", "geometry"]],
        style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "white",
                                  "weight": 1, "fillOpacity": 0.8},
        highlight_function=lambda f: {"weight": 3, "color": "#222222"},
        tooltip=folium.GeoJsonTooltip(fields=["nombre", "texto"],
                                      aliases=["Departamento:", "Compromisos:"]),
    ).add_to(m)
    lim = [int(deps.loc[con, "compromisos"].min()) - 1] + [int(b) for b in clases.bins]
    items = [(AZULES[i], f"{lim[i] + 1} – {lim[i + 1]}") for i in range(len(AZULES))]
    leyenda(m, "N.° de compromisos", items + [(GRIS_SIN_DATOS, "Sin compromisos")])
    return m, conteo


def imagen_grilla(ruta: Path) -> tuple[np.ndarray, list]:
    with rasterio.open(ruta) as r:
        a = r.read(1)
        b = r.bounds
        nodata = r.nodata
    rgba = np.zeros(a.shape + (4,), dtype=np.uint8)
    clase = np.digitize(a, CORTES_GRILLA[1:-1])
    for i, color in enumerate(COLORES_GRILLA):
        rgba[clase == i] = [int(c * 255) for c in to_rgba(color)]
    rgba[(a == nodata) | (a <= 0)] = 0  # transparente fuera de Pasco y donde no hay gente
    return rgba, [[b.bottom, b.left], [b.top, b.right]]


def mapa_pasco() -> tuple[folium.Map, pd.DataFrame]:
    ind = pd.read_csv(RAIZ / "mapas" / "indicadores.csv")
    dist = gpd.read_file(DATOS / "gadm41_PER_3.json")[["GID_3", "geometry"]]
    dist = dist.merge(ind, on="GID_3")
    dist["color"] = [COLORES_CAMBIO[i] for i in
                     np.clip(np.digitize(dist["cambio_pct"], CORTES_CAMBIO[1:-1]), 0, len(COLORES_CAMBIO) - 1)]
    for col, fmt in [("pob_2000", "{:,.0f}"), ("pob_2020", "{:,.0f}"),
                     ("cambio_pct", "{:+.1f} %"), ("densidad_2020", "{:,.1f}")]:
        dist[col + "_t"] = dist[col].map(fmt.format).str.replace(",", " ")

    centro = dist.union_all().centroid
    m = mapa_base([centro.y, centro.x], 8)  # zoom fijo: fit_bounds falla dentro del iframe

    imagen, limites = imagen_grilla(DATOS / "pasco_pob_2020.tif")
    folium.raster_layers.ImageOverlay(imagen, bounds=limites, mercator_project=True, opacity=0.8,
                                      name="Grilla de población 2020 (WorldPop, 1 km)").add_to(m)
    folium.GeoJson(
        dist[["distrito", "provincia", "pob_2000_t", "pob_2020_t", "cambio_pct_t",
              "densidad_2020_t", "color", "geometry"]],
        name="Cambio de población 2000–2020 por distrito",
        show=False,  # apagada al inicio para que se vea la grilla; se prende en el control
        style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "white",
                                  "weight": 1, "fillOpacity": 0.75},
        highlight_function=lambda f: {"weight": 3, "color": "#222222"},
        tooltip=folium.GeoJsonTooltip(
            fields=["distrito", "provincia", "pob_2000_t", "pob_2020_t", "cambio_pct_t", "densidad_2020_t"],
            aliases=["Distrito:", "Provincia:", "Población 2000:", "Población 2020:",
                     "Cambio:", "Densidad 2020 (hab/km²):"]),
    ).add_to(m)
    g = CORTES_GRILLA
    leyenda(m, "Personas por celda (2020)",
            [(COLORES_GRILLA[i], f"{g[i]} – {g[i + 1]}" if i < len(g) - 2 else f"Más de {g[i]}")
             for i in range(len(COLORES_GRILLA))], lado="left")
    textos_cambio = ["Menos de -20 %", "-20 % a -10 %", "-10 % a 0 %", "0 % a 10 %",
                     "10 % a 20 %", "20 % a 40 %", "Más de 40 %"]
    leyenda(m, "Cambio 2000–2020", list(zip(COLORES_CAMBIO, textos_cambio)), lado="right")
    folium.LayerControl(collapsed=False).add_to(m)
    return m, ind


def incrustar(m: folium.Map, alto: int = 520) -> str:
    doc = html.escape(m.get_root().render(), quote=True)
    return f'<iframe class="mapa" style="height:{alto}px" srcdoc="{doc}"></iframe>'


def main() -> None:
    for requerido in [CSV, DATOS / "pasco_pob_2020.tif", RAIZ / "mapas" / "indicadores.csv"]:
        if not requerido.exists():
            sys.exit(f"Falta {requerido.name}: ejecuta antes descargar_datos.py y mapa3_raster.py")

    df = leer_compromisos()
    m1 = mapa_puntos(df)
    m2 = mapa_calor(df)
    m3, conteo = mapa_coropleta(df)
    m4, ind = mapa_pasco()

    top = conteo.idxmax()
    top_nombre = df.loc[df["REGIÓN"].map(clave) == top, "REGIÓN"].iloc[0].title()
    perdieron = int((ind["cambio_pct"] < 0).sum())
    cifras = [
        (f"{len(df)}", "compromisos registrados en espacios de diálogo"),
        (f"{len(conteo)} de 25", "departamentos con al menos un compromiso"),
        (f"{conteo.max()} ({conteo.max() / len(df):.0%})".replace("%", " %"),
         f"compromisos en {top_nombre}, el departamento con más"),
        (f"{perdieron} de {len(ind)}", "distritos de Pasco perdieron población entre 2000 y 2020"),
    ]
    tarjetas = "\n".join(f'<div class="cifra"><div class="valor">{v}</div><div class="texto">{t}</div></div>'
                         for v, t in cifras)

    secciones = [
        ("1. Compromisos, uno por punto",
         "Los puntos que comparten ubicación se agrupan; acércate o haz clic en un grupo para separarlos "
         "y clic en un punto para ver el caso, la región y el tipo de compromiso.", m1),
        ("2. Dónde se concentran",
         "Mapa de calor de los mismos puntos, ponderado por el número de compromisos en cada ubicación.", m2),
        ("3. Compromisos por departamento",
         "Pasa el cursor sobre un departamento para ver su número de compromisos. "
         "Conteo por la columna REGIÓN del CSV.", m3),
        ("4. Pasco: población 2020 y cambio 2000–2020",
         "Al abrir se ve la grilla de población de 2020. Prende la capa de distritos en el control de "
         "arriba a la derecha y pasa el cursor sobre un distrito para ver su población, cambio y densidad.", m4),
    ]
    bloques = "\n".join(f"<section><h2>{t}</h2><p class='nota'>{d}</p>{incrustar(m)}</section>"
                        for t, d, m in secciones)

    pagina = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compromisos y población</title>
<style>
  :root {{ --tinta: #1f1f1f; --tenue: #5a5a5a; --borde: #e2e2de; --fondo: #fafaf8; --tarjeta: #ffffff; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
         color: var(--tinta); background: var(--fondo); line-height: 1.45; }}
  main {{ max-width: 1100px; margin: 0 auto; padding: 32px 16px 48px; }}
  h1 {{ font-size: 1.8rem; margin: 0 0 4px; }}
  .bajada {{ color: var(--tenue); margin: 0 0 24px; }}
  .cifras {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px;
             margin-bottom: 32px; }}
  .cifra {{ background: var(--tarjeta); border: 1px solid var(--borde); border-radius: 8px; padding: 16px; }}
  .valor {{ font-size: 1.9rem; font-weight: 700; font-variant-numeric: tabular-nums; }}
  .texto {{ color: var(--tenue); font-size: .9rem; }}
  section {{ margin-bottom: 36px; }}
  h2 {{ font-size: 1.2rem; margin: 0 0 4px; }}
  .nota {{ color: var(--tenue); font-size: .92rem; margin: 0 0 10px; }}
  .mapa {{ width: 100%; border: 1px solid var(--borde); border-radius: 8px; background: #fff; display: block; }}
  footer {{ border-top: 1px solid var(--borde); padding-top: 16px; color: var(--tenue); font-size: .85rem; }}
  footer li {{ margin-bottom: 4px; }}
</style>
</head>
<body>
<main>
  <h1>Compromisos en espacios de diálogo y población</h1>
  <p class="bajada">Perú, compromisos registrados a junio de 2026, y una mirada a la población de Pasco.</p>
  <div class="cifras">
{tarjetas}
  </div>
{bloques}
  <footer>
    <strong>Fuentes</strong>
    <ul>
      <li>Compromisos: PCM, «Compromisos Abiertos en Espacios de Diálogo» (junio de 2026), Plataforma Nacional de Datos Abiertos.
          Se corrigieron las coordenadas de 29 filas con un «?» en la latitud y de 13 filas con la latitud en positivo.</li>
      <li>Límites de departamentos y distritos: GADM 4.1.</li>
      <li>Población: WorldPop, Global 2000–2020, personas por celda de 1 km (sin ajuste ONU). Para Pasco suma unos
          370 mil habitantes en 2020, por encima de lo que registra el censo de 2017: úsese para comparar zonas, no como cifra exacta.</li>
      <li>Mapas: folium y Leaflet. Fondo: © colaboradores de OpenStreetMap.</li>
    </ul>
  </footer>
</main>
</body>
</html>
"""
    SALIDA.write_text(pagina, encoding="utf-8")
    print(f"Tablero guardado en: {SALIDA} ({SALIDA.stat().st_size / 1e6:.1f} MB)")
    for v, t in cifras:
        print(f"   {v:>12}  {t}")


if __name__ == "__main__":
    main()
