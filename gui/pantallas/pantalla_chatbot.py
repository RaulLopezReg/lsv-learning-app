# -*- coding: utf-8 -*-
"""
Pantalla del asistente conversacional sobre la LSV.
"""

import tkinter as tk

from utilidades.constantes import COLORES
from chatbot.bot_lsv import PREGUNTAS_RAPIDAS


class PantallaChatbot:
    """Chat educativo sobre la Lengua de Señas Venezolana."""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self._construir_ui()
        self._agregar_mensaje("asistente", self.app.bot.get_respuesta("hola"))

    def _construir_ui(self):
        tk.Label(self.parent, text="Asistente LSV",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 26, "bold"), anchor="w").pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.parent,
            text="Pregúntame sobre la LSV, la dactilología, la comunidad sorda "
                 "venezolana o el uso de la aplicación.",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 12), anchor="w").pack(fill=tk.X, pady=(0, 15))

        # Conversación
        marco_chat = tk.Frame(self.parent, bg=COLORES["blanco"],
                              highlightbackground=COLORES["borde"], highlightthickness=1)
        marco_chat.pack(fill=tk.BOTH, expand=True)

        self.conversacion = tk.Text(marco_chat, wrap=tk.WORD, bd=0,
            bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 11), padx=15, pady=15, state="disabled")
        barra = tk.Scrollbar(marco_chat, command=self.conversacion.yview)
        self.conversacion.configure(yscrollcommand=barra.set)
        barra.pack(side=tk.RIGHT, fill=tk.Y)
        self.conversacion.pack(fill=tk.BOTH, expand=True)

        self.conversacion.tag_configure("usuario", foreground=COLORES["primario"],
                                        font=("Segoe UI", 11, "bold"))
        self.conversacion.tag_configure("asistente", foreground=COLORES["texto_oscuro"],
                                        font=("Segoe UI", 11))

        # Entrada
        marco_entrada = tk.Frame(self.parent, bg=COLORES["claro"])
        marco_entrada.pack(fill=tk.X, pady=(12, 6))
        self.entrada = tk.Entry(marco_entrada, font=("Segoe UI", 11),
            bg=COLORES["blanco"], fg=COLORES["texto_oscuro"], bd=1,
            relief="solid")
        self.entrada.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8,
                          padx=(0, 8))
        self.entrada.bind("<Return>", self._enviar)
        self.entrada.focus_set()
        tk.Button(marco_entrada, text="Enviar", bg=COLORES["primario"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=20, pady=10, cursor="hand2", command=self._enviar
                  ).pack(side=tk.RIGHT)

        # Preguntas rápidas
        tk.Label(self.parent, text="Preguntas rápidas:", bg=COLORES["claro"],
                 fg=COLORES["texto_claro"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill=tk.X)
        rejilla = tk.Frame(self.parent, bg=COLORES["claro"])
        rejilla.pack(fill=tk.X)
        for i, pregunta in enumerate(PREGUNTAS_RAPIDAS):
            fila, col = divmod(i, 3)
            tk.Button(rejilla, text=pregunta, bg=COLORES["blanco"],
                fg=COLORES["primario"], font=("Segoe UI", 9), bd=1,
                relief="solid", padx=8, pady=6, cursor="hand2",
                command=lambda p=pregunta: self._enviar_rapida(p)
                ).grid(row=fila, column=col, sticky="ew", padx=(0, 8), pady=4)
            rejilla.columnconfigure(col, weight=1)

    def _agregar_mensaje(self, quien, texto):
        self.conversacion.config(state="normal")
        if quien == "usuario":
            self.conversacion.insert("end", "Tú: ", "usuario")
            self.conversacion.insert("end", texto + "\n\n", "usuario")
        else:
            self.conversacion.insert("end", "Asistente LSV: ", "asistente")
            self.conversacion.insert("end", texto + "\n\n", "asistente")
        self.conversacion.config(state="disabled")
        self.conversacion.see("end")

    def _enviar(self, evento=None):
        mensaje = self.entrada.get().strip()
        if not mensaje:
            return
        self._agregar_mensaje("usuario", mensaje)
        respuesta = self.app.bot.get_respuesta(mensaje)
        self._agregar_mensaje("asistente", respuesta)
        self.entrada.delete(0, tk.END)

    def _enviar_rapida(self, pregunta):
        self.entrada.delete(0, tk.END)
        self._agregar_mensaje("usuario", pregunta)
        self._agregar_mensaje("asistente", self.app.bot.get_respuesta(pregunta))