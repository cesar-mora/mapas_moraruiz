"""Abre los mapas HTML de la carpeta mapas/ en el navegador, servidos desde localhost.

Uso (desde la carpeta mapas_moraruiz):
    .venv\\Scripts\\python.exe scripts\\ver_mapas.py                 # abre la lista de mapas
    .venv\\Scripts\\python.exe scripts\\ver_mapas.py mapa1_puntos.html

Por qué hace falta: si abres el .html con doble clic (file://), el navegador no
envía de qué sitio viene la petición y los servidores de OpenStreetMap bloquean
el fondo ("403 Access blocked"). Servido desde http://localhost sí carga.

Para detener el servidor, presiona Ctrl+C en la terminal.
"""

import functools
import http.server
import sys
import threading
import webbrowser
from pathlib import Path

CARPETA_MAPAS = Path(__file__).resolve().parent.parent / "mapas"
PUERTO = 8765


def main() -> None:
    archivo = sys.argv[1] if len(sys.argv) > 1 else ""
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(CARPETA_MAPAS))
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", PUERTO), manejador)
    url = f"http://localhost:{PUERTO}/{archivo}"
    print(f"Sirviendo {CARPETA_MAPAS} en {url}")
    print("Presiona Ctrl+C para detener.")
    threading.Timer(1.0, webbrowser.open, args=[url]).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
