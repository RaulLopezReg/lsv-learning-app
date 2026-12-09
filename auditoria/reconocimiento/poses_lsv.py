# -*- coding: utf-8 -*-
"""
Poses y descripciones del alfabeto dactilológico de la LSV.

Contiene la geometría aproximada de cada letra (posiciones de los 21 puntos
de la mano) y sus descripciones didácticas. Lo usan:
  - el reconocedor (para generar datos de entrenamiento sintéticos), y
  - el tutorial (para dibujar la mano en pantalla).

Nota: las poses son aproximaciones de referencia con fines educativos;
la LSV puede presentar variantes regionales.
"""

import numpy as np

# Conexiones entre los 21 puntos de la mano (formato MediaPipe)
CONEXIONES_MANO = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),          # índice
    (5, 9), (9, 10), (10, 11), (11, 12),     # medio
    (9, 13), (13, 14), (14, 15), (15, 16),   # anular
    (13, 17), (17, 18), (18, 19), (19, 20),  # meñique
    (0, 17)                                  # base de la palma
]

PUNTAS_DEDOS = [4, 8, 12, 16, 20]

DESCRIPCIONES_LETRAS = {
    "A": "Puño cerrado con el pulgar extendido hacia un costado.",
    "B": "Mano abierta con los dedos juntos hacia arriba; el pulgar se dobla sobre la palma.",
    "C": "Dedos curvados formando una 'C'; la mano simula sostener un vaso.",
    "D": "Índice extendido hacia arriba; el pulgar toca los demás dedos, que van cerrados.",
    "E": "Dedos curvados hacia abajo tocando la punta del pulgar.",
    "F": "Pulgar e índice forman un círculo; los demás dedos van extendidos.",
    "G": "Índice extendido señalando hacia un costado; el pulgar va paralelo a él.",
    "H": "Índice y medio juntos y extendidos, apuntando hacia un costado.",
    "I": "Solo el meñique extendido hacia arriba; los demás dedos van cerrados.",
    "J": "Se hace la 'I' y el meñique dibuja una 'J' en el aire.",
    "K": "Índice y medio extendidos hacia arriba y separados; el pulgar se apoya entre ellos.",
    "L": "Índice extendido hacia arriba y pulgar hacia un costado, formando una 'L'.",
    "M": "Índice, medio y anular doblados sobre el pulgar, que queda debajo.",
    "N": "Índice y medio doblados sobre el pulgar, que queda debajo.",
    "Ñ": "Se hace la 'N' y la mano oscila de lado a lado, como un pequeño vaivén.",
    "O": "Dedos y pulgar forman un círculo perfecto, como una 'O'.",
    "P": "Igual que la 'K', pero con los dedos apuntando hacia abajo.",
    "Q": "Igual que la 'G', pero con los dedos apuntando hacia abajo.",
    "R": "Índice y medio cruzados y extendidos hacia arriba.",
    "S": "Puño cerrado con el pulgar cruzado por delante de los dedos.",
    "T": "Puño cerrado con el pulgar metido entre el índice y el medio.",
    "U": "Índice y medio juntos y extendidos hacia arriba.",
    "V": "Índice y medio extendidos hacia arriba y separados.",
    "W": "Índice, medio y anular extendidos hacia arriba y separados.",
    "X": "Índice doblado en forma de gancho; los demás dedos van cerrados.",
    "Y": "Pulgar y meñique extendidos; los demás dedos van cerrados.",
    "Z": "El índice extendido dibuja una 'Z' en el aire.",
}

DESCRIPCIONES_DIGRAFOS = {
    "CH": "Se hace la forma de la 'C' y la mano vibra con un movimiento corto y repetido hacia adelante.",
    "LL": "Se hace la 'L' y la mano realiza un pequeño movimiento de vaivén hacia abajo.",
}


def _rotar_pose(lm, angulo):
    """Rota una pose completa alrededor de la muñeca (devuelve una copia).

    Se usa para construir P y Q a partir de K y G: esas letras se definen
    en dactilología como «la misma seña pero con los dedos apuntando hacia
    abajo», de modo que la rotación es exactamente la transformación física
    que hace la mano.
    """
    r = np.array(lm, dtype=float)
    c, s = np.cos(angulo), np.sin(angulo)
    r[:, :2] = (np.array([[c, -s], [s, c]]) @ r[:, :2].T).T
    return r


def mano_base():
    """Mano abierta de referencia (palma hacia la cámara, dedos hacia arriba)."""
    lm = np.zeros((21, 3))
    lm[0] = [0.00, 0.00, 0.00]    # muñeca
    # Pulgar
    lm[1] = [0.05, -0.05, 0.00]
    lm[2] = [0.10, -0.10, 0.00]
    lm[3] = [0.12, -0.17, 0.00]
    lm[4] = [0.14, -0.24, 0.00]
    # Índice
    lm[5] = [0.03, -0.15, 0.00]; lm[6] = [0.03, -0.22, 0.00]
    lm[7] = [0.03, -0.29, 0.00]; lm[8] = [0.03, -0.35, 0.00]
    # Medio
    lm[9] = [0.00, -0.16, 0.00]; lm[10] = [0.00, -0.24, 0.00]
    lm[11] = [0.00, -0.31, 0.00]; lm[12] = [0.00, -0.38, 0.00]
    # Anular
    lm[13] = [-0.03, -0.15, 0.00]; lm[14] = [-0.03, -0.22, 0.00]
    lm[15] = [-0.03, -0.29, 0.00]; lm[16] = [-0.03, -0.35, 0.00]
    # Meñique
    lm[17] = [-0.06, -0.12, 0.00]; lm[18] = [-0.07, -0.18, 0.00]
    lm[19] = [-0.08, -0.24, 0.00]; lm[20] = [-0.09, -0.29, 0.00]
    return lm


def _doblar_dedos(lm, mcps):
    """Dobla los dedos indicados (por su articulación MF) hacia la palma."""
    for mcp in mcps:
        lm[mcp + 1] = lm[mcp] * 1.10 + np.array([0.015, -0.02, 0.05])
        lm[mcp + 2] = lm[mcp] * 1.05 + np.array([0.015, 0.00, 0.09])
        lm[mcp + 3] = lm[mcp] * 1.01 + np.array([0.010, 0.05, 0.11])


def obtener_puntos_letra(letra):
    """Devuelve una matriz (21, 3) con la pose aproximada de una letra LSV."""
    lm = mano_base()

    if letra == "A":      # Puño con el pulgar al costado
        _doblar_dedos(lm, [5, 9, 13, 17])
        lm[4] = [0.13, -0.07, 0.02]

    elif letra == "B":    # Mano plana, pulgar sobre la palma
        lm[4] = [0.01, -0.14, 0.04]

    elif letra == "C":    # Mano curvada en C
        lm[6] = [0.08, -0.20, 0.05]; lm[7] = [0.11, -0.24, 0.06]; lm[8] = [0.13, -0.27, 0.06]
        lm[10] = [0.06, -0.22, 0.05]; lm[11] = [0.09, -0.26, 0.06]; lm[12] = [0.11, -0.29, 0.06]
        lm[14] = [0.04, -0.21, 0.05]; lm[15] = [0.07, -0.25, 0.06]; lm[16] = [0.09, -0.27, 0.06]
        lm[18] = [0.01, -0.19, 0.05]; lm[19] = [0.04, -0.22, 0.06]; lm[20] = [0.06, -0.24, 0.06]
        lm[3] = [0.12, -0.18, 0.05]; lm[4] = [0.14, -0.24, 0.06]

    elif letra == "D":    # Índice arriba, resto cerrado
        _doblar_dedos(lm, [9, 13, 17])
        lm[4] = [0.03, -0.16, 0.03]
        lm[3] = [0.06, -0.15, 0.02]

    elif letra == "E":    # Dedos curvados tocando el pulgar
        # Pellizco alto y hacia el lado del índice (justo bajo los
        # nudillos): lo separa del cúmulo de la M/N (pellizco más bajo y
        # centrado) y de la O (círculo más abajo).
        lm[4] = [0.07, -0.15, 0.05]
        lm[3] = [0.09, -0.13, 0.03]
        lm[8] = [0.08, -0.16, 0.05]
        lm[12] = [0.05, -0.16, 0.05]
        lm[16] = [0.02, -0.15, 0.05]
        lm[20] = [-0.01, -0.14, 0.05]

    elif letra == "F":    # Círculo pulgar-índice
        lm[4] = [0.05, -0.27, 0.02]
        lm[7] = [0.045, -0.23, 0.01]
        lm[8] = [0.06, -0.28, 0.02]

    elif letra == "G":    # Índice al costado, pulgar paralelo
        lm[6] = [0.11, -0.16, 0.00]; lm[7] = [0.15, -0.14, 0.00]; lm[8] = [0.18, -0.12, 0.00]
        lm[3] = [0.11, -0.12, 0.00]; lm[4] = [0.15, -0.09, 0.00]
        _doblar_dedos(lm, [9, 13, 17])

    elif letra == "H":    # Índice y medio juntos al costado
        lm[6] = [0.10, -0.19, 0.00]; lm[7] = [0.15, -0.16, 0.00]; lm[8] = [0.19, -0.13, 0.00]
        lm[10] = [0.10, -0.23, 0.00]; lm[11] = [0.15, -0.20, 0.00]; lm[12] = [0.19, -0.17, 0.00]
        lm[3] = [0.11, -0.13, 0.00]; lm[4] = [0.14, -0.10, 0.00]
        _doblar_dedos(lm, [13, 17])

    elif letra == "I":    # Meñique arriba
        _doblar_dedos(lm, [5, 9, 13])
        lm[4] = [0.06, -0.13, 0.03]
        lm[18] = [-0.06, -0.20, 0.00]; lm[19] = [-0.07, -0.26, 0.00]; lm[20] = [-0.08, -0.32, 0.00]

    elif letra == "J":    # Como la I, con el meñique enganchado (dibuja una J)
        _doblar_dedos(lm, [5, 9, 13])
        lm[4] = [0.06, -0.13, 0.03]
        lm[18] = [-0.06, -0.20, 0.01]
        lm[19] = [-0.04, -0.24, 0.02]
        lm[20] = [0.07, -0.25, 0.03]

    elif letra == "K":    # V con el pulgar extendido entre los dedos
        # El pulgar sube claramente ENTRE índice y medio (hasta la altura de
        # las falanges medias): es lo que distingue a la K de la V.
        lm[4] = [0.02, -0.26, 0.04]
        lm[7] = [-0.02, -0.29, 0.00]; lm[8] = [-0.03, -0.35, 0.00]
        lm[11] = [0.06, -0.30, 0.00]; lm[12] = [0.08, -0.36, 0.00]
        _doblar_dedos(lm, [13, 17])

    elif letra == "L":    # Índice arriba, pulgar al costado
        lm[4] = [0.18, -0.11, 0.00]
        _doblar_dedos(lm, [9, 13, 17])

    elif letra == "M":    # Tres dedos sobre el pulgar
        # Índice, medio y ANULAR doblados sobre el pulgar: el anular queda
        # PEGADO a la punta del pulgar (la M son tres nudillos sobre el
        # pulgar; el meñique se pliega al costado).
        lm[3] = [0.03, -0.13, 0.02]; lm[4] = [0.02, -0.10, 0.04]
        lm[6] = [0.04, -0.18, 0.03]; lm[7] = [0.03, -0.14, 0.06]; lm[8] = [0.02, -0.11, 0.08]
        lm[10] = [0.01, -0.19, 0.03]; lm[11] = [0.00, -0.15, 0.06]; lm[12] = [-0.01, -0.12, 0.08]
        lm[14] = [-0.01, -0.18, 0.03]; lm[15] = [0.01, -0.14, 0.07]; lm[16] = [0.02, -0.10, 0.09]
        _doblar_dedos(lm, [17])

    elif letra == "N":    # Dos dedos sobre el pulgar
        # Solo índice y medio van sobre el pulgar; el anular se pliega
        # hacia abajo JUNTO AL MEÑIQUE (la M son tres dedos sobre el
        # pulgar; la N son dos). El anular de la N queda lejos del pulgar.
        lm[3] = [0.03, -0.13, 0.02]; lm[4] = [0.02, -0.10, 0.04]
        lm[6] = [0.04, -0.18, 0.03]; lm[7] = [0.03, -0.14, 0.06]; lm[8] = [0.02, -0.11, 0.08]
        lm[10] = [0.01, -0.19, 0.03]; lm[11] = [0.00, -0.15, 0.06]; lm[12] = [-0.01, -0.12, 0.08]
        lm[14] = [-0.03, -0.18, 0.02]; lm[15] = [-0.05, -0.14, 0.04]; lm[16] = [-0.06, -0.09, 0.06]
        _doblar_dedos(lm, [17])

    elif letra == "Ñ":    # Como la N, con vaivén (fotograma del vaivén)
        # Igual que la N, pero capturada a mitad del vaivén: el índice y el
        # medio se deslizan en sentidos opuestos sobre el pulgar. Ese
        # abanico lateral es lo que la distingue estáticamente de la N.
        lm[3] = [0.04, -0.13, 0.02]; lm[4] = [0.03, -0.11, 0.05]
        lm[6] = [0.06, -0.18, 0.03]; lm[7] = [0.08, -0.14, 0.06]; lm[8] = [0.11, -0.12, 0.08]
        lm[10] = [-0.02, -0.19, 0.03]; lm[11] = [-0.03, -0.15, 0.06]; lm[12] = [-0.06, -0.13, 0.08]
        lm[14] = [-0.03, -0.18, 0.02]; lm[15] = [-0.05, -0.14, 0.04]; lm[16] = [-0.06, -0.09, 0.06]
        _doblar_dedos(lm, [17])

    elif letra == "O":    # Círculo
        lm[4] = [0.04, -0.20, 0.04]
        lm[3] = [0.06, -0.16, 0.03]; lm[7] = [0.06, -0.17, 0.03]; lm[8] = [0.05, -0.20, 0.04]
        lm[11] = [0.02, -0.19, 0.03]; lm[12] = [0.02, -0.23, 0.05]
        lm[15] = [-0.02, -0.18, 0.03]; lm[16] = [-0.02, -0.21, 0.05]
        lm[19] = [-0.05, -0.16, 0.03]; lm[20] = [-0.05, -0.18, 0.05]

    elif letra == "P":    # K apuntando hacia abajo
        # Se construye rotando la K completa (~150 grados): es literalmente
        # «la K con los dedos apuntando hacia abajo», tal como la describe
        # el tutorial. La pose anterior apenas inclinaba los dedos y resultaba
        # casi indistinguible de la G y la Q.
        lm = _rotar_pose(obtener_puntos_letra("K"), 2.62)
        return lm

    elif letra == "Q":    # G apuntando hacia abajo
        # Se construye rotando la G completa: índice y pulgar paralelos,
        # apuntando hacia abajo (la pose anterior apuntaba casi igual que
        # la G y el reconocedor las confundía constantemente).
        lm = _rotar_pose(obtener_puntos_letra("G"), 1.11)
        return lm

    elif letra == "R":    # Dedos cruzados
        # Cruce profundo y marcado: la punta del índice pasa claramente
        # por delante del medio (el cruce se lee en el ángulo entre
        # falanges y puntas: cercano a 180 grados).
        lm[4] = [0.03, -0.15, 0.02]
        lm[7] = [0.07, -0.29, 0.00]; lm[8] = [-0.06, -0.35, 0.00]
        lm[11] = [-0.02, -0.30, 0.00]; lm[12] = [0.11, -0.36, 0.00]
        _doblar_dedos(lm, [13, 17])

    elif letra == "S":    # Puño con el pulgar cruzado por delante de los dedos
        # El pulgar cruza POR DELANTE del puño, plano sobre la fila de
        # nudillos del medio y el anular (ni al costado como la A, ni
        # pegado a las puntas como la M/N, ni asomando alto como la T).
        _doblar_dedos(lm, [5, 9, 13, 17])
        lm[4] = [0.00, -0.17, 0.09]

    elif letra == "T":    # Pulgar entre índice y medio
        # Puño cerrado: el índice y el medio se separan en la fila de
        # falanges medias y el pulgar ASOMA BIEN ARRIBA entre ellos (en
        # la S el pulgar va plano por delante de todos; en la K los dedos
        # van extendidos hacia arriba).
        _doblar_dedos(lm, [5, 9, 13, 17])
        lm[7] = [0.11, -0.16, 0.02]
        lm[11] = [-0.05, -0.17, 0.02]
        lm[8] = [0.08, -0.11, 0.10]
        lm[12] = [-0.04, -0.12, 0.10]
        lm[3] = [0.06, -0.21, 0.05]
        lm[4] = [0.02, -0.30, 0.08]

    elif letra == "U":    # Índice y medio unidos arriba
        # Las dos puntas SE TOCAN (en la V van claramente separadas):
        # esa distancia es el rasgo que separa U de V.
        lm[4] = [0.05, -0.16, 0.02]
        lm[7] = [0.02, -0.29, 0.00]; lm[8] = [0.03, -0.35, 0.00]
        lm[11] = [0.04, -0.30, 0.00]; lm[12] = [0.03, -0.36, 0.00]
        _doblar_dedos(lm, [13, 17])

    elif letra == "V":    # Índice y medio separados arriba
        # Separación amplia (en la U las puntas se tocan; en la K el
        # pulgar sube entre los dos dedos).
        lm[4] = [0.05, -0.16, 0.02]
        lm[7] = [-0.03, -0.29, 0.00]; lm[8] = [-0.06, -0.35, 0.00]
        lm[11] = [0.07, -0.30, 0.00]; lm[12] = [0.10, -0.36, 0.00]
        _doblar_dedos(lm, [13, 17])

    elif letra == "W":    # Tres dedos separados arriba
        lm[4] = [0.04, -0.14, 0.03]
        lm[7] = [0.05, -0.29, 0.00]; lm[8] = [0.06, -0.35, 0.00]
        lm[11] = [0.00, -0.31, 0.00]; lm[12] = [0.00, -0.37, 0.00]
        lm[15] = [-0.05, -0.29, 0.00]; lm[16] = [-0.08, -0.34, 0.00]
        _doblar_dedos(lm, [17])

    elif letra == "X":    # Índice en gancho
        lm[4] = [0.05, -0.15, 0.02]
        lm[6] = [0.03, -0.19, 0.00]; lm[7] = [0.02, -0.24, 0.02]; lm[8] = [0.04, -0.21, 0.06]
        _doblar_dedos(lm, [9, 13, 17])

    elif letra == "Y":    # Pulgar y meñique extendidos
        _doblar_dedos(lm, [5, 9, 13])
        lm[4] = [0.18, -0.13, 0.00]
        lm[18] = [-0.07, -0.20, 0.00]; lm[19] = [-0.10, -0.27, 0.00]; lm[20] = [-0.12, -0.33, 0.00]

    elif letra == "Z":    # Índice en diagonal (dibuja una Z)
        # Fotograma del trazado: el índice casi recto apunta en diagonal
        # baja (claramente más tendido que la D y menos doblado que la X).
        lm[4] = [0.05, -0.16, 0.02]
        lm[6] = [0.06, -0.21, 0.00]
        lm[7] = [0.11, -0.22, 0.01]
        lm[8] = [0.17, -0.23, 0.02]
        _doblar_dedos(lm, [9, 13, 17])

    return lm