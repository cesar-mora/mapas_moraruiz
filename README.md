# Compromisos en espacios de diálogo y población: mapas del Perú

Mapas hechos con Python a partir de los compromisos que el Estado asumió en espacios de diálogo
(PCM, junio de 2026), los límites administrativos de GADM y la población estimada de WorldPop.
Incluye una mirada al departamento de Pasco.

**Tablero en línea:** https://cesar-mora.github.io/mapas_moraruiz/

## Qué hay en el repositorio

### El tablero: [`index.html`](index.html)

Una sola página con cuatro cifras clave y cuatro mapas interactivos (folium, fondo de OpenStreetMap):

| Cifra | Valor |
|---|---|
| Compromisos registrados | 506 |
| Departamentos con al menos un compromiso | 16 de 25 |
| Departamento con más compromisos | Apurímac, 141 (28 %) |
| Distritos de Pasco que perdieron población, 2000–2020 | 7 de 28 |

1. **Compromisos, uno por punto.** Los puntos que comparten ubicación se agrupan; clic en un punto para ver el caso, la región y el tipo de compromiso.
2. **Mapa de calor** de los mismos puntos, ponderado por el número de compromisos en cada ubicación.
3. **Coropleta por departamento.** Al pasar el cursor muestra el número de compromisos.
4. **Pasco.** Grilla de población 2020 (WorldPop, 1 km) y, como capa que se prende y se apaga, el cambio de población 2000–2020 por distrito.

### Los tres mapas

| Archivo | Qué muestra | Script |
|---|---|---|
| [`mapas/mapa1_puntos.html`](mapas/mapa1_puntos.html) | Mapa interactivo: un punto por compromiso (506 puntos) con popup | [`scripts/mapa1_puntos.py`](scripts/mapa1_puntos.py) |
| [`mapas/mapa2_coropleta.png`](mapas/mapa2_coropleta.png) | Compromisos por departamento, con leyenda, título y fuente (200 ppp) | [`scripts/mapa2_coropleta.py`](scripts/mapa2_coropleta.py) |
| [`mapas/mapa3_raster.png`](mapas/mapa3_raster.png) | Pasco: cambio de población 2000–2020 por distrito (200 ppp) | [`scripts/mapa3_raster.py`](scripts/mapa3_raster.py) |

`mapas/indicadores.csv` tiene, para los 28 distritos de Pasco, la población de 2000 y 2020, el cambio
porcentual, el área y la densidad de 2020.

### Estructura

```
mapas_moraruiz/
├── index.html            tablero (lo genera scripts/tablero.py)
├── datos/                datos descargados (no se suben a Git)
├── mapas/                mapas e indicadores generados
├── scripts/              código
└── requirements.txt      librerías de Python con sus versiones
```

## Fuentes

Todas se descargaron el **2 de diciembre de 2026** con [`scripts/descargar_datos.py`](scripts/descargar_datos.py).

| Datos | Fuente | Dirección |
|---|---|---|
| Compromisos en espacios de diálogo (jun. 2026) | Presidencia del Consejo de Ministros (PCM), Plataforma Nacional de Datos Abiertos | https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv |
| Límites de departamentos (nivel 1) | GADM 4.1 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip |
| Límites de distritos (nivel 3) | GADM 4.1 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip |
| Población 2000, celdas de 1 km | WorldPop, Global 2000–2020 (sin ajuste ONU) | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif |
| Población 2020, celdas de 1 km | WorldPop, Global 2000–2020 (sin ajuste ONU) | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif |
| Fondo de los mapas interactivos | © colaboradores de OpenStreetMap | https://www.openstreetmap.org/copyright |

## Errores y advertencias encontrados al verificar

### En el CSV de compromisos

- **Codificación y separador.** El archivo no está en UTF-8: se lee con `encoding="latin-1"` y `sep=";"`.
- **29 latitudes que no son número.** Las filas del caso de Melgar (Puno) tienen la latitud escrita como
  `?-14.8818` (IDs 374, 376, 377, 381, 384, 385, 388, 402 y 411 a 431). *Corrección aplicada en los mapas:* se quita el `?`.
- **13 puntos fuera del Perú.** Las filas de Tigre (Loreto) tienen la latitud en positivo, `3.48972`, lo
  que las pone en Colombia, a unos 393 km del borde (IDs 13, 20, 24 a 33 y 47). *Corrección aplicada:* se
  cambia a `-3.48972`, que cae en el distrito de Tigre.
- **Un punto en la región equivocada.** El ID 387 dice Puno, Azángaro, pero sus coordenadas caen en Áncash.
  *No se corrigió*: no hay una corrección evidente.
- **Dos puntos en el límite.** El ID 60 (Ucayali, Atalaya) cae en Junín y el ID 149 (Cusco, Espinar) en
  Arequipa; son provincias vecinas de esas regiones y probablemente están justo al otro lado del borde.
- El conteo por departamento (mapa 2 y tablero) usa la columna `REGIÓN`, no las coordenadas, así que estos
  errores no lo afectan.

### En GADM

- **Nombres sin espacios.** GADM escribe `LaLibertad`, `MadredeDios`, `PuertoBermudez`, etc. Para unir con
  el CSV se comparan los nombres sin tildes ni espacios y en mayúsculas; los 16 departamentos del CSV encontraron pareja.
- **Lima en dos polígonos.** GADM separa `Lima` (Lima Metropolitana) y `LimaProvince` (Lima región), y el
  Callao aparte: son 26 polígonos para 24 departamentos.
- **Falta un distrito en Pasco.** GADM trae 28 distritos; hoy son 29. Falta Constitución (Oxapampa), creado en 2014.

### En WorldPop

- **Sobrestima la población.** El total nacional da unos 35.9 millones en 2020 (el INEI estima unos 33
  millones), y Pasco suma unos 370 mil, frente a unos 254 mil del censo de 2017.
- **Cambios poco creíbles en distritos pequeños.** Ticlacayan (+477 %) y Goyllarisquizga (+310 %)
  probablemente reflejan cómo el modelo reparte la población entre celdas. Chaupimarca y Goyllarisquizga se
  calculan con menos de 20 celdas.
- Úsese para comparar zonas, no como cifra exacta. La suma por distritos difiere del total del recorte en
  menos de 0.1 % por las celdas de los bordes.

### Al ver los mapas

- **El fondo de OpenStreetMap sale bloqueado (“403 Access blocked”)** si abres un `.html` con doble clic
  (`file://`): OpenStreetMap exige saber desde qué sitio viene la petición. Ábrelos en el enlace de GitHub
  Pages o con `scripts/ver_mapas.py`, que los sirve desde `http://localhost`.

## Cómo reproducirlo

Con Python 3.14 en Windows (en PowerShell, desde la carpeta del repositorio):

```powershell
py -V:3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\descargar_datos.py
.venv\Scripts\python.exe scripts\mapa1_puntos.py
.venv\Scripts\python.exe scripts\mapa2_coropleta.py
.venv\Scripts\python.exe scripts\mapa3_raster.py
.venv\Scripts\python.exe scripts\tablero.py
.venv\Scripts\python.exe scripts\ver_mapas.py
```

`tablero.py` necesita que antes se haya ejecutado `mapa3_raster.py`, que crea los recortes de Pasco y la tabla de indicadores.
