# -*- coding: utf-8 -*-
"""
Reproductor de GIF animado para Tkinter.

Tkinter NO reproduce GIF animados por sí solo: tk.PhotoImage solo muestra
el primer fotograma. Esta clase carga los fotogramas con Pillow y los
interpola con after() siguiendo la duración original de cada fotograma.

Uso pensado en "Aprendo LSV":
  - ReproductorGif(lienzo).cargar(ruta)  -> dibuja y anima sobre un Canvas.
  - detener()                            -> cancela el temporizador y limpia.
  - ruta_gif_letra(letra)                -> ruta del GIF de una letra o None.

El reproductor es puramente visual: si el archivo no existe o Pillow no
está disponible, simplemente no muestra nada (las pantallas usan su
respaldo esquemático). Nunca afecta a la lógica del programa.
"""

import os
import tkinter as tk

from utilidades.constantes import DIR_GIFS

# Letras del tutorial cuyo archivo GIF tiene nombre de dos caracteres
DIGRAFOS = ("CH", "LL")

# Duración (ms) usada cuando el GIF no declina una por fotograma
RETRASO_DEFECTO_MS = 90


def ruta_gif_letra(letra):
    """Devuelve la ruta del GIF de una letra (o None si no existe).

    Los archivos se buscan en datos/gifs/ con el nombre exacto de la
    letra: A.gif ... Z.gif, Ñ.gif, CH.gif, LL.gif.
    """
    if not letra:
        return None
    nombre = letra if letra in DIGRAFOS else letra.upper()
    ruta = os.path.join(DIR_GIFS, f"{nombre}.gif")
    return ruta if os.path.isfile(ruta) else None


class ReproductorGif:
    """Dibuja y anima un GIF sobre un Canvas de Tkinter."""

    def __init__(self, lienzo, tamano=None):
        self.lienzo = lienzo
        self.tamano = tamano           # (ancho, alto) o None (tamaño nativo)
        self._id_after = None
        self._fotos = []               # referencias (evita el borrado por GC)
        self._delays = []
        self._item = None
        self._indice = 0
        self.cargando = False          # True si hay una animación activa

    # ------------------------------------------------------------------
    # Carga
    # ------------------------------------------------------------------
    def cargar(self, ruta):
        """Carga un GIF y comienza la animación. Devuelve True si logró cargarlo."""
        self.detener()
        if not ruta or not os.path.isfile(ruta):
            return False
        try:
            from PIL import Image, ImageTk, ImageSequence
        except Exception:
            return False   # sin Pillow: respaldo del llamador

        try:
            with Image.open(ruta) as gif:
                ancho, alto = self.tamano or gif.size
                # Solo reescala si hace falta (LANCZOS como el resto de la app)
                fotos, delays = [], []
                for fotograma in ImageSequence.Iterator(gif):
                    cuadro = fotograma.convert("RGBA")
                    if cuadro.size != (ancho, alto):
                        cuadro = cuadro.resize((ancho, alto), Image.LANCZOS)
                    fotos.append(ImageTk.PhotoImage(cuadro))
                    delays.append(
                        int(fotograma.info.get("duration") or RETRASO_DEFECTO_MS))
        except Exception:
            return False

        if not fotos:
            return False

        self._fotos = fotos
        self._delays = delays
        self._indice = 0
        self.cargando = True

        self.lienzo.delete("all")
        # winfo_width() devuelve 1 si el widget aún no fue mapeado
        ancho_lienzo = int(self.lienzo.winfo_width())
        alto_lienzo = int(self.lienzo.winfo_height())
        centro_x = ancho_lienzo // 2 if ancho_lienzo > 1 else ancho // 2
        centro_y = alto_lienzo // 2 if alto_lienzo > 1 else alto // 2
        self._item = self.lienzo.create_image(
            centro_x, centro_y, image=fotos[0], anchor="center")

        self._id_after = self.lienzo.after(delays[0], self._siguiente_fotograma)
        return True

    # ------------------------------------------------------------------
    # Animación
    # ------------------------------------------------------------------
    def _siguiente_fotograma(self):
        """Avanza al siguiente fotograma (siempre en el hilo de la interfaz)."""
        self._id_after = None
        try:
            if not self._fotos:
                return
            self._indice = (self._indice + 1) % len(self._fotos)
            if self._item is not None:
                self.lienzo.itemconfig(self._item, image=self._fotos[self._indice])
            if self.cargando:
                self._id_after = self.lienzo.after(
                    self._delays[self._indice], self._siguiente_fotograma)
        except tk.TclError:
            # El widget fue destruido (cambio de pantalla): no hace nada más
            self._id_after = None
            self.cargando = False

    # ------------------------------------------------------------------
    # Limpieza
    # ------------------------------------------------------------------
    def detener(self):
        """Cancela la animación y libera los fotogramas."""
        self.cargando = False
        if self._id_after is not None:
            try:
                self.lienzo.after_cancel(self._id_after)
            except Exception:
                pass
            self._id_after = None
        if self._item is not None:
            try:
                self.lienzo.delete(self._item)
            except Exception:
                pass
            self._item = None
        self._fotos = []
        self._delays = []