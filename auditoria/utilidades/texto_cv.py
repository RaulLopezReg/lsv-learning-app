# -*- coding: utf-8 -*-
"""Texto sobre fotogramas OpenCV con soporte de Ñ y acentos.

La fuente HERSHEY de cv2.putText solo dibuja caracteres ASCII: la Ñ (y
cualquier vocal acentuada) aparece como '?'. Esta utilidad dibuja la Ñ
como una N con una virgulilla encima y sustituye las vocales acentuadas
por su letra base (á → a), sin dependencias externas.

Se usa en las superposiciones «Meta:» y «Detectado:» de los módulos de
práctica: el alfabeto LSV incluye la Ñ y antes se mostraba un carácter
roto cuando el objetivo o la predicción eran esa letra.
"""

import unicodedata

import cv2

_FUENTE = cv2.FONT_HERSHEY_SIMPLEX


def _preparar(texto):
    """Sustituye acentos por su letra base y preserva la Ñ/ñ.

    La descomposición Unicode (NFD + quitar marcas combinantes) convierte
    á→a, é→e... pero también desharía la Ñ; por eso se protege primero
    con marcadores internos y se restaura al final.
    """
    protegido = texto.replace("Ñ", "\x01").replace("ñ", "\x02")
    descompuesto = unicodedata.normalize("NFD", protegido)
    sin_marcas = "".join(
        c for c in descompuesto if not unicodedata.combining(c))
    return sin_marcas.replace("\x01", "Ñ").replace("\x02", "ñ")


def poner_texto(fotograma, texto, origen, escala=0.8,
                color=(255, 255, 255), grosor=2):
    """Equivalente a cv2.putText que además dibuja la Ñ (N + virgulilla).

    Si el texto no contiene Ñ/ñ (el caso común), se delega directamente
    en cv2.putText sin coste adicional.
    """
    texto = _preparar(texto)
    if "Ñ" not in texto and "ñ" not in texto:
        cv2.putText(fotograma, texto, tuple(origen), _FUENTE, escala,
                    color, grosor)
        return

    x, y = int(origen[0]), int(origen[1])
    i = 0
    while i < len(texto):
        if texto[i] in "Ññ":
            base = "N" if texto[i] == "Ñ" else "n"
            (ancho_base, alto_base), _ = cv2.getTextSize(
                base, _FUENTE, escala, grosor)
            cv2.putText(fotograma, base, (x, y), _FUENTE, escala,
                        color, grosor)
            # Virgulilla: tilde pequeña centrada sobre la letra base
            escala_tilde = escala * 0.55
            (ancho_tilde, _), _ = cv2.getTextSize(
                "~", _FUENTE, escala_tilde, max(1, grosor - 1))
            cv2.putText(fotograma, "~",
                        (x + (ancho_base - ancho_tilde) // 2,
                         y - int(alto_base * 1.05)),
                        _FUENTE, escala_tilde, color, max(1, grosor - 1))
            x += ancho_base
            i += 1
        else:
            j = i
            while j < len(texto) and texto[j] not in "Ññ":
                j += 1
            segmento = texto[i:j]
            cv2.putText(fotograma, segmento, (x, y), _FUENTE, escala,
                        color, grosor)
            (ancho_segmento, _), _ = cv2.getTextSize(
                segmento, _FUENTE, escala, grosor)
            x += ancho_segmento
            i = j
