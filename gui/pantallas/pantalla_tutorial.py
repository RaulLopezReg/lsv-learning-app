# -*- coding: utf-8 -*-
"""
Pantalla de tutorial del alfabeto dactilológico de la LSV.

Para cada letra muestra, si existe datos/gifs/<LETRA>.gif, una animación
de referencia (generada con scripts/generar_gifs_lsv.py); en caso
contrario dibuja el esquema clásico de la mano a partir de las poses.
Los GIF son solo ayuda visual: su ausencia no afecta al programa.

Corrección de disposición (pantallas cortadas):
  Los consejos se movieron a la columna izquierda, justo debajo de la
  rejilla de letras. Antes eran una banda inferior de ancho completo:
  el contenido vertical total (~800 px) excedía el área visible de la
  ventana (1150x720 menos barra lateral y márgenes, ~680 px) y la banda
  quedaba desplazada por debajo del borde inferior, invisible a medias.
  Bajo la rejilla hay ~350 px sin usar, de modo que ahora TODO cabe sin
  recortes y sin sacrificar ningún consejo. Además el detalle se
  compactó ligeramente y la descripción ajusta su ajuste de línea al
  ancho real de la columna (evita recortes horizontales en ventanas
  estrechas).
"""

import tkinter as tk
import numpy as np

from utilidades.constantes import COLORES, ALFABETO_LSV, DIGRAFOS_LSV
from utilidades.reproductor_gif import ReproductorGif, ruta_gif_letra
from reconocimiento.poses_lsv import (
    obtener_puntos_letra, DESCRIPCIONES_LETRAS, DESCRIPCIONES_DIGRAFOS,
    CONEXIONES_MANO, PUNTAS_DEDOS,
)

ANCHO_LIENZO = 300
ALTO_LIENZO = 330

CONSEJOS = [
    "Deletrea con la mano dominante, a la altura del hombro y sin taparte la cara.",
    "Mantén la mano quieta en un punto: no la muevas de un lado a otro entre letras.",
    "Haz una pausa breve entre palabras, no entre letras.",
    "La Ñ se hace como la N, agregando un pequeño vaivén de la mano.",
    "Practica frente a un espejo o con la cámara de «Aprender letras» y de «Aprender frases» para revisar tu forma.",
    "Las señas pueden variar según la región: comparte y valida con la comunidad sorda.",
]


class PantallaTutorial:
    """Tutorial interactivo del alfabeto dactilológico venezolano."""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.letras = ALFABETO_LSV + DIGRAFOS_LSV
        self.indice = 0
        self.botones = {}
        self._construir_ui()
        self.reproductor = ReproductorGif(self.lienzo)
        self._seleccionar(self.letras[0])

    def _construir_ui(self):
        tk.Label(self.parent, text="Tutorial: alfabeto dactilológico de la LSV",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 26, "bold"), anchor="w").pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.parent,
            text="27 letras, de la A a la Z, incluida la Ñ. Pulsa una letra para ver su seña.",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 12), anchor="w").pack(fill=tk.X, pady=(0, 15))

        contenido = tk.Frame(self.parent, bg=COLORES["claro"])
        contenido.pack(fill=tk.BOTH, expand=True)

        # Izquierda: rejilla de letras
        panel_letras = tk.Frame(contenido, bg=COLORES["blanco"],
                                highlightbackground=COLORES["borde"], highlightthickness=1)
        panel_letras.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 15))

        tk.Label(panel_letras, text="Letras", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 14, "bold")
                 ).pack(pady=(12, 8))
        rejilla = tk.Frame(panel_letras, bg=COLORES["blanco"])
        rejilla.pack(padx=12, pady=(0, 6))

        for i, letra in enumerate(self.letras):
            boton = tk.Button(rejilla, text=letra, width=3,
                font=("Segoe UI", 11, "bold"), bg=COLORES["claro"],
                fg=COLORES["texto_oscuro"], bd=0, pady=6, cursor="hand2",
                activebackground=COLORES["primario"], activeforeground=COLORES["blanco"],
                command=lambda l=letra: self._seleccionar(l))
            boton.grid(row=i // 9, column=i % 9, padx=2, pady=2)
            self.botones[letra] = boton

        # Consejos: bajo la rejilla, dentro de la misma columna. La rejilla
        # solo ocupa ~175 px de altura, así que debajo sobra espacio de sobra
        # para los seis consejos (antes eran una banda inferior de ancho
        # completo que quedaba desplazada fuera del área visible).
        tk.Frame(panel_letras, bg=COLORES["borde"], height=1
                 ).pack(fill=tk.X, padx=12, pady=(6, 2))
        tk.Label(panel_letras, text="Consejos de dactilología",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 11, "bold"), anchor="w"
                 ).pack(fill=tk.X, padx=14, pady=(6, 2))
        for consejo in CONSEJOS:
            tk.Label(panel_letras, text=f"•  {consejo}", bg=COLORES["blanco"],
                     fg=COLORES["texto_claro"], font=("Segoe UI", 9),
                     anchor="w", justify="left", wraplength=300
                     ).pack(anchor="w", padx=16, pady=(1, 0))
        tk.Frame(panel_letras, bg=COLORES["blanco"], height=10
                 ).pack()

        # Derecha: detalle de la letra
        detalle = tk.Frame(contenido, bg=COLORES["blanco"],
                           highlightbackground=COLORES["borde"], highlightthickness=1)
        detalle.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.etiqueta_letra = tk.Label(detalle, text="A", bg=COLORES["blanco"],
            fg=COLORES["primario"], font=("Segoe UI", 36, "bold"))
        self.etiqueta_letra.pack(pady=(10, 0))

        marco_lienzo = tk.Frame(detalle, bg=COLORES["claro"],
                                highlightbackground=COLORES["borde"], highlightthickness=1)
        marco_lienzo.pack(pady=6)
        self.lienzo = tk.Canvas(marco_lienzo, width=ANCHO_LIENZO, height=ALTO_LIENZO,
                                bg=COLORES["claro"], highlightthickness=0)
        self.lienzo.pack(padx=8, pady=8)

        self.etiqueta_descripcion = tk.Label(detalle, text="", bg=COLORES["blanco"],
            fg=COLORES["texto_oscuro"], font=("Segoe UI", 12),
            wraplength=430, justify="center")
        self.etiqueta_descripcion.pack(fill=tk.X, padx=20)
        # El ajuste de línea sigue al ancho real de la columna: sin recortes
        # horizontales cuando la ventana es más estrecha que el texto.
        detalle.bind("<Configure>", self._al_redimensionar_detalle)

        self.etiqueta_nota = tk.Label(detalle, text="", bg=COLORES["blanco"],
            fg=COLORES["texto_claro"], font=("Segoe UI", 9, "italic"))
        self.etiqueta_nota.pack(pady=(3, 5))

        navegacion = tk.Frame(detalle, bg=COLORES["blanco"])
        navegacion.pack(pady=(5, 10))
        tk.Button(navegacion, text="« Anterior", bg=COLORES["claro"],
                  fg=COLORES["texto_oscuro"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=15, pady=7, cursor="hand2", command=self._anterior
                  ).pack(side=tk.LEFT, padx=6)
        tk.Button(navegacion, text="Siguiente »", bg=COLORES["primario"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=15, pady=7, cursor="hand2", command=self._siguiente
                  ).pack(side=tk.LEFT, padx=6)

    # ------------------------------------------------------------------
    # Navegación y dibujo
    # ------------------------------------------------------------------
    def _seleccionar(self, letra):
        self.indice = self.letras.index(letra)
        for l, boton in self.botones.items():
            if l == letra:
                boton.config(bg=COLORES["primario"], fg=COLORES["blanco"])
            else:
                boton.config(bg=COLORES["claro"], fg=COLORES["texto_oscuro"])
        self.etiqueta_letra.config(text=letra)
        if letra in DESCRIPCIONES_DIGRAFOS:
            self.etiqueta_descripcion.config(text=DESCRIPCIONES_DIGRAFOS[letra])
        else:
            self.etiqueta_descripcion.config(text=DESCRIPCIONES_LETRAS[letra])
        self._mostrar_sena(letra)

    def _mostrar_sena(self, letra):
        """Muestra la seña: GIF animado si existe, esquema si no."""
        ruta = ruta_gif_letra(letra)
        if ruta and self.reproductor.cargar(ruta):
            self.etiqueta_nota.config(
                text="Animación de referencia generada a partir de las poses del "
                     "reconocedor. La LSV puede variar según la región.")
            return
        self._dibujar_mano(letra)
        self.etiqueta_nota.config(
            text="Representación esquemática de referencia. La LSV puede variar "
                 "según la región.")

    def _anterior(self):
        self._seleccionar(self.letras[(self.indice - 1) % len(self.letras)])

    def _siguiente(self):
        self._seleccionar(self.letras[(self.indice + 1) % len(self.letras)])

    def _al_redimensionar_detalle(self, evento):
        """Ajusta el wraplength de la descripción al ancho de la columna."""
        ancho = max(220, min(430, evento.width - 56))
        try:
            actual = int(self.etiqueta_descripcion.cget("wraplength"))
            if abs(ancho - actual) > 12:
                self.etiqueta_descripcion.config(wraplength=ancho)
        except tk.TclError:
            pass   # la pantalla se está destruyendo

    def _dibujar_mano(self, letra):
        """Dibuja el esqueleto de la mano a partir de la pose de la letra."""
        self.reproductor.detener()   # por si había una animación pendiente
        self.lienzo.delete("all")

        if letra in DESCRIPCIONES_DIGRAFOS:
            base = "C" if letra == "CH" else "L"
            puntos = obtener_puntos_letra(base)
        else:
            puntos = obtener_puntos_letra(letra)

        pts = np.asarray(puntos, dtype=float)[:, :2]
        minx, miny = pts.min(axis=0)
        maxx, maxy = pts.max(axis=0)
        margen = 30
        lapso_x = max(maxx - minx, 1e-6)
        lapso_y = max(maxy - miny, 1e-6)
        escala = min((ANCHO_LIENZO - 2 * margen) / lapso_x,
                     (ALTO_LIENZO - 2 * margen) / lapso_y)
        dx = margen + ((ANCHO_LIENZO - 2 * margen) - lapso_x * escala) / 2
        dy = margen + ((ALTO_LIENZO - 2 * margen) - lapso_y * escala) / 2

        coords = {i: (dx + (pts[i][0] - minx) * escala,
                      dy + (pts[i][1] - miny) * escala) for i in range(21)}

        for a, b in CONEXIONES_MANO:
            x1, y1 = coords[a]
            x2, y2 = coords[b]
            self.lienzo.create_line(x1, y1, x2, y2, fill=COLORES["primario"],
                                    width=4, capstyle="round")

        for i in range(21):
            x, y = coords[i]
            r = 7 if i in PUNTAS_DEDOS else 4
            color = COLORES["acento"] if i in PUNTAS_DEDOS else COLORES["oscuro"]
            self.lienzo.create_oval(x - r, y - r, x + r, y + r,
                                    fill=color, outline="white", width=1)

        # En los dígrafos se indica el movimiento con una flecha
        if letra in DESCRIPCIONES_DIGRAFOS:
            self.lienzo.create_line(60, ALTO_LIENZO - 22, ANCHO_LIENZO - 60,
                                    ALTO_LIENZO - 22, arrow=tk.LAST,
                                    fill=COLORES["peligro"], width=3)
            self.lienzo.create_text(ANCHO_LIENZO // 2, ALTO_LIENZO - 34,
                text="con movimiento", fill=COLORES["peligro"],
                font=("Segoe UI", 9, "italic"))

    def cleanup(self):
        """Se llama al salir de la pantalla: detiene la animación GIF."""
        try:
            self.reproductor.detener()
        except Exception:
            pass