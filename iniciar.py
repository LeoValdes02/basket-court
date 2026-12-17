"""Arranque local de Basket Court con el cliente Angular ya compilado."""
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SERVIDOR = RAIZ / "flask_02_admin_partidos"
ENTORNO = RAIZ / ".venv"
PYTHON = ENTORNO / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def iniciar():
    if sys.version_info < (3, 10):
        sys.exit("Necesitas Python 3.10 o posterior. Se recomienda Python 3.12.")
    if not PYTHON.is_file():
        print("Creando el entorno virtual...", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(ENTORNO)], check=True)
    dependencias = SERVIDOR / "requirements.txt"
    marca = ENTORNO / "dependencias.txt"
    if not marca.exists() or marca.read_bytes() != dependencias.read_bytes():
        print("Instalando los paquetes de Python. La primera vez hace falta Internet.", flush=True)
        subprocess.run([str(PYTHON), "-m", "pip", "install", "-r", str(dependencias)], check=True)
        marca.write_bytes(dependencias.read_bytes())
    print("Basket Court en http://127.0.0.1:" + os.environ.get("PORT", "5000"), flush=True)
    subprocess.run([str(PYTHON), str(SERVIDOR / "flask_app.py")], check=True)


if __name__ == "__main__":
    try:
        iniciar()
    except KeyboardInterrupt:
        print("Servidor detenido.")
    except subprocess.CalledProcessError:
        sys.exit("No se pudo iniciar Basket Court. Revisa el mensaje anterior y el README.md.")
