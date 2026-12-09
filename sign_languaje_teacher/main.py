#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Aprendo LSV — Punto de entrada principal.

Aplicación de escritorio para aprender la Lengua de Señas Venezolana (LSV)
mediante reconocimiento de gestos, práctica de letras y frases, tutoriales
y un asistente conversacional.

Uso:
    python main.py

Requisitos:
    - Python 3.8 o superior
    - Cámara web (para el reconocimiento de señas)
    - Ver requirements.txt
"""

import sys
import os

# Añade la raíz del proyecto al path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.aplicacion import AplicacionLSV


def main():
    """Función principal de la aplicación."""
    print("=" * 60)
    print("  Aprendo LSV — Lengua de Señas Venezolana")
    print("=" * 60)
    print("\nIniciando la aplicación...")
    print("Presiona Ctrl+C para salir\n")

    app = None
    try:
        app = AplicacionLSV()
        app.ejecutar()
    except KeyboardInterrupt:
        print("\n\nAplicación detenida por el usuario.")
        # Cierre ordenado también por Ctrl+C: sin esto el reconocedor y la
        # cámara quedaban vivos y el proceso podía colgarse al final en el
        # apagado de los hilos internos de MediaPipe.
        if app is not None:
            try:
                app.al_cerrar()
            except BaseException:
                pass
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        input("\nPresiona Enter para salir...")
    finally:
        # SALIDA DE EMERGENCIA (solo si hace falta): si el close() interno de
        # MediaPipe quedó atascado (defecto conocido de su API de tareas),
        # sus hilos no terminan nunca y el proceso se cuelga al apagarse
        # («Exception ignored on threading shutdown»). Se termina entonces
        # de inmediato: es seguro, la base de datos abre y cierra su
        # conexión en cada operación y no queda nada pendiente que guardar.
        if app is not None and getattr(app, "cierre_atascado", False):
            print("Terminando (el cierre de MediaPipe quedó en segundo plano)…")
            try:
                sys.stdout.flush()
                sys.stderr.flush()
            except Exception:
                pass
            os._exit(0)


if __name__ == "__main__":
    main()