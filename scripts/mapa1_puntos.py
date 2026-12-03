"""Mapa interactivo de compromisos en espacios de diálogo: un punto por compromiso.

Uso (desde la carpeta mapas_moraruiz):
    .venv\\Scripts\\python.exe scripts\\mapa1_puntos.py

Lee datos/Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv y guarda
mapas/mapa1_puntos.html.

Correcciones de coordenadas que hace el script:
  - Quita caracteres que no son números (p. ej. "?-14.8818" -> -14.8818).
  - Si la latitud es positiva la cambia a negativa: casi todo el Perú está al sur
    del ecuador y esos puntos caían en Colombia.
Muchos compromisos comparten coordenadas; los puntos se agrupan (MarkerCluster)
y al acercarse se separan para poder abrir cada uno.
"""

import html
from pathlib import Path

import folium
import pandas as pd
from folium.plugins import MarkerCluster

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"


def a_numero(serie: pd.Series) -> pd.Series:
    limpia = serie.str.strip().str.replace(",", ".", regex=False).str.replace(r"[^0-9.\-]", "", regex=True)
    return pd.to_numeric(limpia, errors="coerce")


def main() -> None:
    df = pd.read_csv(CSV, sep=";", encoding="latin-1", dtype=str)
    print(f"Filas en el CSV: {len(df)}")

    df["lon"] = a_numero(df["LONGITUD"])
    df["lat"] = a_numero(df["LATITUD"])

    raras = r"[^0-9.,\-\s]"
    limpiadas = df["LATITUD"].str.contains(raras) | df["LONGITUD"].str.contains(raras)
    positivas = df["lat"] > 0
    df.loc[positivas, "lat"] = -df.loc[positivas, "lat"]
    print(f"Latitudes con caracteres extraños corregidas: {limpiadas.sum()}")
    print(f"Latitudes positivas cambiadas a negativas: {positivas.sum()}")

    validos = df.dropna(subset=["lon", "lat"])
    if len(validos) < len(df):
        print(f"Filas sin coordenadas, no se ponen en el mapa: {len(df) - len(validos)}")

    mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    grupo = MarkerCluster(name="Compromisos").add_to(mapa)

    for _, fila in validos.iterrows():
        popup = (
            f"<b>Caso:</b> {html.escape(fila['NOMBRE DEL CASO'])}<br>"
            f"<b>Región:</b> {html.escape(fila['REGIÓN'])}<br>"
            f"<b>Tipo de compromiso:</b> {html.escape(fila['TIPO DE COMPROMISO'])}"
        )
        folium.CircleMarker(
            location=[fila["lat"], fila["lon"]],
            radius=6,
            color="#b2182b",
            fill=True,
            fill_opacity=0.7,
            popup=folium.Popup(popup, max_width=350),
        ).add_to(grupo)

    SALIDA.parent.mkdir(exist_ok=True)
    mapa.save(SALIDA)
    print(f"Puntos en el mapa: {len(validos)}")
    print(f"Guardado en: {SALIDA}")


if __name__ == "__main__":
    main()
