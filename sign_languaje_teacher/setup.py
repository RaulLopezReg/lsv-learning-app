#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de instalación de "Aprendo LSV".
Instala las dependencias y verifica la instalación.
"""

import os
import subprocess
import sys


def instalar_dependencias():
    print("=" * 60)
    print("  Aprendo LSV — Instalación")
    print("=" * 60)
    print()

    if sys.version_info < (3, 8):
        print("ERROR: Se requiere Python 3.8 o superior.")
        print(f"Estás usando Python {sys.version_info.major}.{sys.version_info.minor}")
        return False

    print(f"Versión de Python: "
          f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    print()

    archivo_req = os.path.join(os.path.dirname(__file__), "requirements.txt")
    if not os.path.exists(archivo_req):
        print("ERROR: No se encontró requirements.txt.")
        return False

    with open(archivo_req) as f:
        requisitos = [l.strip() for l in f if l.strip() and not l.startswith("#")]

    print("Instalando dependencias:")
    for req in requisitos:
        print(f"  - {req}")
    print()

    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", archivo_req])
        print("\n¡Todas las dependencias se instalaron correctamente!")
    except subprocess.CalledProcessError as e:
        print(f"ERROR: No se pudieron instalar las dependencias: {e}")
        return False

    print("\nVerificando la instalación...")
    paquetes = {
        "cv2": "OpenCV",
        "mediapipe": "MediaPipe",
        "numpy": "NumPy",
        "PIL": "Pillow",
        "sklearn": "scikit-learn",
    }
    todo_ok = True
    for modulo, nombre in paquetes.items():
        try:
            __import__(modulo)
            print(f"  [OK] {nombre}")
        except ImportError:
            print(f"  [FALLO] {nombre} — no se pudo importar")
            todo_ok = False

    print()
    if todo_ok:
        print("=" * 60)
        print("  Instalación completa. Ejecuta 'python main.py' para comenzar.")
        print("=" * 60)
    else:
        print("AVISO: Algunos paquetes no pudieron importarse.")
        print("La aplicación podrá usarse en modo teclado.")
    return True


if __name__ == "__main__":
    instalar_dependencias()