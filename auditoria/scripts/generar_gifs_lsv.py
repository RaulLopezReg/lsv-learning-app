# -*- coding: utf-8 -*-
"""
Genera los GIF animados de referencia del alfabeto dactilológico LSV
usados por el tutorial y por «Aprender letras».

Cada GIF muestra:
  1. una transición breve de la mano abierta hacia la pose de la letra, y
  2. el movimiento propio de la letra (vaivén de la Ñ, trazo de la J/Z,
     vibración de la CH, rebote de la LL) o un pulso suave en las puntas
     de los dedos para las letras estáticas.

Las poses provienen de reconocimiento/poses_lsv.py (los mismos 21 puntos
que usa el reconocedor), de modo que la animación es 100 % coherente con
lo que la aplicación detecta. Los GIF son solo ayuda visual: el programa
funciona igual sin ellos.

Uso (desde la raíz del proyecto):
    python scripts/generar_gifs_lsv.py

Salida:
    datos/gifs/A.gif ... Z.gif, Ñ.gif, CH.gif, LL.gif   (29 archivos)
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from PIL import Image, ImageDraw

from utilidades.constantes import COLORES, ALFABETO_LSV, DIGRAFOS_LSV, DIR_GIFS
from reconocimiento.poses_lsv import (
    obtener_puntos_letra, mano_base, CONEXIONES_MANO, PUNTAS_DEDOS,
)

# Lienzo final (mismo tamaño que el del tutorial) y escalado de suavizado
ANCHO, ALTO = 300, 330
ESCALA = 2                 # se renderiza al doble y se reduce con LANCZOS
MARGEN = 30                # margen en coordenadas finales

FRAMES_MORFADO = 10        # mano abierta -> pose de la letra
RETRASO_MORFADO = 100      # ms por fotograma de la transición

R_PUNTA = 14               # radio de las puntas (escala de render = 2x)
R_ARTICULACION = 8
GROSOR_LINEA = 8
PULSO_R = [14, 12, 10, 12, 14, 14]   # "respiración" de las letras estáticas


# ======================================================================
# Fases de animación por letra
# ======================================================================
def _trayecto(pose, waypoints, frames_por_tramo=2, retraso=110):
    """Desplaza la mano a lo largo de una trayectoria de waypoints."""
    secuencias = []
    for i in range(len(waypoints) - 1):
        a = np.asarray(waypoints[i], dtype=float)
        b = np.asarray(waypoints[i + 1], dtype=float)
        for t in np.linspace(0.0, 1.0, frames_por_tramo, endpoint=False):
            p = pose.copy()
            p[:, :2] += a + (b - a) * t
            secuencias.append((p, retraso))
    p = pose.copy()
    p[:, :2] += np.asarray(waypoints[-1], dtype=float)
    secuencias.append((p, retraso))
    return secuencias


def fases_movimiento(letra, pose):
    """Devuelve [(puntos(21,2), retraso_ms, r_puntas, trazo|None), ...].

    'trazo' es la trayectoria (en coordenadas de pose) que se dibuja
    punteada para letras que trazan una figura en el aire (J y Z).
    """
    if letra == "Ñ":                          # vaivén lateral de la N
        fases = []
        for k in range(12):
            p = pose.copy()
            p[:, 0] += 0.035 * math.sin(2 * math.pi * k / 12)
            fases.append((p, 90, R_PUNTA, None))
        return fases

    if letra == "J":                          # la I dibuja una J en el aire
        wp = [(0, 0), (0, 0.05), (0, 0.10), (0, 0.13),
              (-0.03, 0.155), (-0.06, 0.165), (-0.085, 0.155)]
        punta = pose[20, :2].copy()
        trazo = [punta + np.asarray(w) for w in wp]
        fases = _trayecto(pose, wp, 2, 110)
        return [(p, d, R_PUNTA, trazo) for p, d in fases] + \
               [(fases[-1][0], 200, R_PUNTA, trazo)] * 2

    if letra == "Z":                          # el índice dibuja una Z
        wp = [(-0.05, -0.04), (0.05, -0.04), (0.05, -0.04),
              (-0.05, 0.05), (-0.05, 0.05), (0.05, 0.05)]
        punta = pose[8, :2].copy()
        trazo = [punta + np.asarray(w) for w in wp]
        fases = _trayecto(pose, wp, 2, 100)
        return [(p, d, R_PUNTA, trazo) for p, d in fases] + \
               [(fases[-1][0], 200, R_PUNTA, trazo)] * 2

    if letra == "CH":                         # vibración corta hacia adelante
        centro = pose[:, :2].mean(axis=0)
        fases = []
        for k in range(10):
            s = 1.0 + 0.028 * math.sin(2 * math.pi * k / 10)
            p = pose.copy()
            p[:, :2] = centro + (p[:, :2] - centro) * s
            fases.append((p, 90, R_PUNTA, None))
        return fases

    if letra == "LL":                         # rebote suave hacia abajo
        fases = []
        for k in range(12):
            p = pose.copy()
            p[:, 1] += 0.032 * (0.5 - 0.5 * math.cos(2 * math.pi * k / 12))
            fases.append((p, 90, R_PUNTA, None))
        return fases

    # Letra estática: pulso suave en las puntas de los dedos
    return [(pose, 200, r, None) for r in PULSO_R]


# ======================================================================
# Dibujo
# ======================================================================
def _crear_mapa(caja):
    """Mapeo lineal de coordenadas de pose a píxeles del lienzo final."""
    minx, miny, maxx, maxy = caja
    lapso_x = max(maxx - minx, 1e-6)
    lapso_y = max(maxy - miny, 1e-6)
    ancho_px, alto_px = ANCHO * ESCALA, ALTO * ESCALA
    margen_px = MARGEN * ESCALA
    escala = min((ancho_px - 2 * margen_px) / lapso_x,
                 (alto_px - 2 * margen_px) / lapso_y)
    dx = margen_px + ((ancho_px - 2 * margen_px) - lapso_x * escala) / 2
    dy = margen_px + ((alto_px - 2 * margen_px) - lapso_y * escala) / 2

    def mapa(pt):
        return (dx + (pt[0] - minx) * escala,
                dy + (pt[1] - miny) * escala)
    return mapa


def _dibujar_trazo(d, trazo, mapa):
    """Dibuja la trayectoria punteada (letras J y Z)."""
    color = COLORES["peligro"]
    for i in range(len(trazo) - 1):
        a = np.asarray(mapa(trazo[i]))
        b = np.asarray(mapa(trazo[i + 1]))
        dist = np.linalg.norm(b - a)
        pasos = max(int(dist / 14), 1)
        for t in np.linspace(0, 1, pasos, endpoint=False):
            x, y = a + (b - a) * t
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=color)


def renderizar(puntos, caja, r_puntas, trazo=None):
    """Dibuja un fotograma y lo devuelve a tamaño final (LANCZOS)."""
    img = Image.new("RGB", (ANCHO * ESCALA, ALTO * ESCALA), COLORES["claro"])
    d = ImageDraw.Draw(img)
    mapa = _crear_mapa(caja)

    if trazo is not None:
        _dibujar_trazo(d, trazo, mapa)

    for a, b in CONEXIONES_MANO:
        d.line([mapa(puntos[a]), mapa(puntos[b])],
               fill=COLORES["primario"], width=GROSOR_LINEA, joint="curve")

    for i in range(21):
        x, y = mapa(puntos[i])
        if i in PUNTAS_DEDOS:
            r, color = r_puntas, COLORES["acento"]
        else:
            r, color = R_ARTICULACION, COLORES["oscuro"]
        d.ellipse([x - r, y - r, x + r, y + r],
                  fill=color, outline=COLORES["blanco"], width=2)

    return img.resize((ANCHO, ALTO), Image.LANCZOS)


# ======================================================================
# Generación por letra
# ======================================================================
def generar_gif(letra, destino):
    pose = obtener_puntos_letra(
        "C" if letra == "CH" else "L" if letra == "LL" else letra)
    pose2d = np.asarray(pose, dtype=float)[:, :2]
    base2d = np.asarray(mano_base(), dtype=float)[:, :2]

    # 1) Transición mano abierta -> pose (con suavizado smoothstep)
    fases = []
    for t in np.linspace(0.0, 1.0, FRAMES_MORFADO):
        s = t * t * (3 - 2 * t)
        fases.append((base2d + (pose2d - base2d) * s, RETRASO_MORFADO, R_PUNTA, None))

    # 2) Movimiento propio de la letra (o pulso si es estática)
    fases += fases_movimiento(letra, pose2d.copy())

    # Caja estable para TODOS los fotogramas (evita saltos de escala)
    todos = np.vstack([f[0] for f in fases])
    caja = (todos[:, 0].min(), todos[:, 1].min(),
            todos[:, 0].max(), todos[:, 1].max())

    cuadros = [renderizar(p, caja, r, trazo) for p, _, r, trazo in fases]
    retrasos = [d for _, d, _, _ in fases]

    cuadros[0].save(destino, save_all=True, append_images=cuadros[1:],
                    duration=retrasos, loop=0, optimize=True)


def main():
    os.makedirs(DIR_GIFS, exist_ok=True)
    letras = ALFABETO_LSV + DIGRAFOS_LSV
    print(f"Generando {len(letras)} GIF en {DIR_GIFS} ...")
    total_bytes = 0
    for letra in letras:
        destino = os.path.join(DIR_GIFS, f"{letra}.gif")
        generar_gif(letra, destino)
        peso = os.path.getsize(destino)
        total_bytes += peso
        with Image.open(destino) as verificacion:
            n = verificacion.n_frames
        print(f"  {letra:>2}.gif  frames={n:>2}  {peso / 1024:6.1f} KB")
    print(f"Listo: {len(letras)} GIF, {total_bytes / 1024:.0f} KB en total.")


if __name__ == "__main__":
    main()