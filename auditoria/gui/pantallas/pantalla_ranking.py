# -*- coding: utf-8 -*-
"""
Pantalla «Ranking»: Top 10 del módulo «Aprender frases».

Reglas (acordadas con el usuario):
  * Solo cuentan las frases COMPLETADAS (rendirse no genera entrada).
  * Orden: menor TIEMPO primero; desempate por MENOR nº de errores.
  * Se muestran las 10 mejores marcas de cada nivel de dificultad
    (Fácil, Normal, Difícil), con las tres primeras resaltadas en colores
    de podio (oro, plata, bronce).
  * El nombre mostrado es el de la cuenta de usuario registrada; los
    registros anteriores al sistema de ranking aparecen como «Anónimo».
"""

import tkinter as tk
from tkinter import ttk

from utilidades.constantes import COLORES, NIVELES_DIFICULTAD
from base_datos.gestor_bd import GestorBD

# Colores de podio para las tres primeras posiciones
COLORES_PODIO = {
    1: "#FFF3C4",   # oro suave
    2: "#EAEEF3",   # plata suave
    3: "#FBE8D8",   # bronce suave
}
TEXTO_PODIO = {1: "#8A6D00", 2: "#3E4A57", 3: "#8A4B1F"}


class PantallaRanking:
    """Ranking competitivo del módulo «Aprender frases»."""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self._construir_ui()
        self._cargar_ranking()

    # ==================================================================
    # Interfaz
    # ==================================================================
    def _construir_ui(self):
        tk.Label(self.parent, text="Ranking — Aprender frases",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 26, "bold"), anchor="w").pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.parent,
            text="Las 10 mejores marcas de cada nivel. Gana el menor tiempo; "
                 "en caso de empate, gana quien cometió menos errores.",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 12), anchor="w").pack(fill=tk.X, pady=(0, 15))

        # --- Filtro por dificultad ---------------------------------------
        marco_filtro = tk.Frame(self.parent, bg=COLORES["blanco"],
            highlightbackground=COLORES["borde"], highlightthickness=1)
        marco_filtro.pack(fill=tk.X)

        tk.Label(marco_filtro, text="Nivel:", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 12, "bold")
                 ).pack(side=tk.LEFT, padx=(15, 5), pady=10)

        self.var_dificultad = tk.StringVar(value=NIVELES_DIFICULTAD[0])
        colores_nivel = {"Fácil": COLORES["exito"],
                         "Normal": COLORES["acento"],
                         "Difícil": COLORES["peligro"]}
        for nivel in NIVELES_DIFICULTAD:
            tk.Radiobutton(marco_filtro, text=nivel, variable=self.var_dificultad,
                value=nivel, bg=COLORES["blanco"], fg=colores_nivel[nivel],
                font=("Segoe UI", 11, "bold"), selectcolor=COLORES["claro"],
                activebackground=COLORES["blanco"], cursor="hand2",
                command=self._cargar_ranking).pack(side=tk.LEFT, padx=8)

        tk.Button(marco_filtro, text="⟳ Actualizar", bg=COLORES["primario"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=12, pady=6, cursor="hand2",
                  command=self._cargar_ranking).pack(side=tk.RIGHT,
                                                     padx=15, pady=10)

        # --- Resumen del nivel -------------------------------------------
        self.etiqueta_resumen = tk.Label(self.parent, text="", bg=COLORES["claro"],
            fg=COLORES["texto_claro"], font=("Segoe UI", 10), anchor="w")
        self.etiqueta_resumen.pack(fill=tk.X, pady=(12, 4))

        # --- Tabla del ranking -------------------------------------------
        marco_tabla = tk.Frame(self.parent, bg=COLORES["blanco"],
            highlightbackground=COLORES["borde"], highlightthickness=1)
        marco_tabla.pack(fill=tk.BOTH, expand=True)

        barra_y = ttk.Scrollbar(marco_tabla, orient=tk.VERTICAL)
        barra_y.pack(side=tk.RIGHT, fill=tk.Y)

        columnas = ("pos", "jugador", "frase", "errores", "tiempo", "fecha")
        self.arbol = ttk.Treeview(marco_tabla, columns=columnas,
                                  show="headings", yscrollcommand=barra_y.set)
        self.arbol.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(2, 0),
                        pady=2)
        barra_y.config(command=self.arbol.yview)

        encabezados = [
            ("pos", "Pos.", 45, "center"),
            ("jugador", "Jugador", 130, "w"),
            ("frase", "Frase", 280, "w"),
            ("errores", "Errores", 70, "center"),
            ("tiempo", "Tiempo", 80, "center"),
            ("fecha", "Fecha", 130, "center"),
        ]
        for clave, texto, ancho, anclaje in encabezados:
            self.arbol.heading(clave, text=texto)
            self.arbol.column(clave, width=ancho, anchor=anclaje)

        # Colores de podio para las tres primeras posiciones
        for posicion, fondo in COLORES_PODIO.items():
            self.arbol.tag_configure(f"podio{posicion}", background=fondo,
                                     foreground=TEXTO_PODIO[posicion])
        self.arbol.tag_configure("normal", background=COLORES["blanco"],
                                 foreground=COLORES["texto_oscuro"])

        # --- Estado vacío / pie de tabla ----------------------------------
        self.etiqueta_vacia = tk.Label(self.parent, text="", bg=COLORES["claro"],
            fg=COLORES["acento"], font=("Segoe UI", 11, "bold"), anchor="center")
        self.etiqueta_vacia.pack(fill=tk.X, pady=(8, 0))

        tk.Label(self.parent,
            text="El ranking se llena jugando en «Aprender frases»: cada frase "
                 "completada registra tu tiempo y tus errores con el nombre "
                 "de tu cuenta. ¡Rendirse no puntúa!",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 9), anchor="w", justify=tk.LEFT,
            wraplength=860
            ).pack(fill=tk.X, pady=(8, 0))

    # ==================================================================
    # Datos
    # ==================================================================
    def _cargar_ranking(self):
        """Recarga la tabla con el Top 10 del nivel seleccionado."""
        # Limpiar filas anteriores
        for item in self.arbol.get_children():
            self.arbol.delete(item)

        dificultad = self.var_dificultad.get()
        try:
            marcas = self.app.db.obtener_ranking(dificultad)
            validas = self.app.db.contar_partidas_validas(dificultad)
        except Exception as e:
            marcas, validas = [], 0
            print(f"Error al leer el ranking: {e}")

        for i, marca in enumerate(marcas, start=1):
            jugador = marca.get("jugador") or "Anónimo"
            etiqueta = f"podio{i}" if i in COLORES_PODIO else "normal"
            texto_pos = f"{i}.º" if i <= 3 else str(i)
            self.arbol.insert("", "end", values=(
                texto_pos,
                jugador,
                marca.get("texto") or "",
                marca.get("errores", 0),
                GestorBD.formatear_tiempo(marca.get("tiempo", 0)),
                marca.get("fecha") or ""),
                tags=(etiqueta,))

        total = len(marcas)
        if total == 0:
            self.etiqueta_vacia.config(
                text=f"Aún no hay frases completadas en el nivel «{dificultad}». "
                     "¡Sé el primero en aparecer aquí!")
        else:
            self.etiqueta_vacia.config(text="")
        self.etiqueta_resumen.config(
            text=f"Marcas registradas en «{dificultad}»: {total} "
                 f"(frases completadas: {validas})")

    # ==================================================================
    # Ciclo de vida
    # ==================================================================
    def cleanup(self):
        """Se llama al salir de la pantalla.

        Esta pantalla no retiene recursos (cámara, hilos ni temporizadores),
        pero el método se define por consistencia con el ciclo de vida del
        resto de las pantallas de la aplicación.
        """
        pass