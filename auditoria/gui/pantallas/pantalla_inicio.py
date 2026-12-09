# -*- coding: utf-8 -*-
"""
Pantalla de inicio: registro e inicio de sesión y panel principal.

Cuentas individuales:
  * Los estudiantes crean su propia cuenta con el botón «Registrarse»
    (nombre único + contraseña). Tras el registro se inicia la sesión
    automáticamente con esa identidad, que es la que aparece en el ranking.
  * El administrador conserva su acceso estático (admin / admin123) con
    todos sus privilegios.

Corrección respecto a la versión anterior:
  El panel principal mezclaba los gestores de geometría pack y grid dentro
  del MISMO contenedor (etiquetas con pack, tarjetas con grid), lo que
  provocaba el error:
      TclError: cannot use geometry manager grid inside <marco>
      which already has slaves managed by pack
  Ahora las tarjetas van dentro de un marco propio (zona_tarjetas) gestionado
  exclusivamente con grid, y el encabezado sigue usando pack. Nunca se
  mezclan gestores en un mismo contenedor.

Iconos de las tarjetas del panel principal (mejora visual):
  Cada tarjeta muestra junto a su título el mismo glifo Unicode con el que
  esa pantalla ya aparece en el menú lateral (✎ ⓐ ♚ ★ ♐ ⚙), en el color
  del módulo y con la primera familia tipográfica disponible que los
  cubre (en Windows, «Segoe UI Symbol»). La adición es estrictamente
  visual: no cambia destinos, rutas ni el comportamiento de la aplicación.
"""

import tkinter as tk
from tkinter import font as tkfont

from utilidades.constantes import (
    COLORES, MAX_CARACTERES_USUARIO, MIN_CARACTERES_CLAVE,
    MIN_CARACTERES_USUARIO,
)

# Familias tipográficas para los glifos de las tarjetas, en orden de
# preferencia. «Segoe UI Symbol» (presente en Windows) cubre los seis
# glifos (✎ ⓐ ♚ ★ ♐ ⚙); las demás son alternativas para otros sistemas.
# Si ninguna está instalada se usa «Segoe UI», la familia del resto de la
# interfaz: los glifos son opcionales y puramente visuales.
FAMILIAS_ICONOS = ("Segoe UI Symbol", "Segoe UI", "FreeSerif", "DejaVu Sans")


class PantallaInicio:
    """Login y panel de bienvenida de la aplicación."""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        if app.sesion_iniciada:
            self._construir_panel()
        else:
            self._construir_login()

    # ------------------------------------------------------------------
    # Inicio de sesión
    # ------------------------------------------------------------------
    def _construir_login(self):
        exterior = tk.Frame(self.parent, bg=COLORES["claro"])
        exterior.pack(fill=tk.BOTH, expand=True)

        tarjeta = tk.Frame(exterior, bg=COLORES["blanco"],
                           highlightbackground=COLORES["borde"],
                           highlightthickness=1)
        tarjeta.place(relx=0.5, rely=0.5, anchor="center", width=440, height=480)

        # Franja con los colores de la bandera venezolana
        franja = tk.Frame(tarjeta, bg=COLORES["blanco"], height=6)
        franja.pack(fill=tk.X)
        franja.pack_propagate(False)
        for color in ("#FCD116", "#003893", "#CF2027"):
            tk.Frame(franja, bg=color).pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(tarjeta, text="Aprendo LSV", bg=COLORES["blanco"],
                 fg=COLORES["primario"], font=("Segoe UI", 30, "bold")
                 ).pack(pady=(35, 0))
        tk.Label(tarjeta,
                 text="Aplicación educativa de la Lengua de Señas Venezolana",
                 bg=COLORES["blanco"], fg=COLORES["texto_claro"],
                 font=("Segoe UI", 11)).pack(pady=(0, 25))

        campos = tk.Frame(tarjeta, bg=COLORES["blanco"])
        campos.pack(padx=45, fill=tk.X)

        tk.Label(campos, text="Usuario", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill=tk.X)
        self.entrada_usuario = tk.Entry(campos, font=("Segoe UI", 11),
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"], bd=1, relief="solid")
        self.entrada_usuario.pack(fill=tk.X, ipady=6, pady=(3, 12))

        tk.Label(campos, text="Contraseña", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill=tk.X)
        self.entrada_clave = tk.Entry(campos, font=("Segoe UI", 11), show="•",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"], bd=1, relief="solid")
        self.entrada_clave.pack(fill=tk.X, ipady=6, pady=(3, 5))
        self.entrada_clave.bind("<Return>", self._intentar_sesion)

        self.etiqueta_error = tk.Label(tarjeta, text="", bg=COLORES["blanco"],
                                       fg=COLORES["peligro"],
                                       font=("Segoe UI", 10))
        self.etiqueta_error.pack()

        botones = tk.Frame(tarjeta, bg=COLORES["blanco"])
        botones.pack(pady=(5, 12))
        tk.Button(botones, text="Iniciar sesión", bg=COLORES["primario"],
                  fg=COLORES["blanco"], font=("Segoe UI", 11, "bold"), bd=0,
                  padx=16, pady=9, cursor="hand2",
                  command=self._intentar_sesion).pack(side=tk.LEFT, padx=(0, 8))
        tk.Button(botones, text="Registrarse", bg=COLORES["exito"],
                  fg=COLORES["blanco"], font=("Segoe UI", 11, "bold"), bd=0,
                  padx=16, pady=9, cursor="hand2",
                  command=self._registrarse).pack(side=tk.LEFT)

        tk.Label(tarjeta,
            text="¿Primera vez? Crea tu cuenta con «Registrarse» y aparecerá\n"
                 "con tu nombre en el ranking.\n"
                 "Administrador: usuario «admin» (la contraseña se cambia en\n"
                 "el Panel de administración; la inicial viene en la guía).",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 9), justify="center").pack(pady=(0, 18))

    def _intentar_sesion(self, evento=None):
        usuario = self.entrada_usuario.get().strip()
        clave = self.entrada_clave.get().strip()
        if self.app.iniciar_sesion(usuario, clave):
            self.app.mostrar_aplicacion_principal()
        else:
            self.etiqueta_error.config(text="Usuario o contraseña incorrectos.")

    # ------------------------------------------------------------------
    # Registro de cuentas individuales
    # ------------------------------------------------------------------
    def _registrarse(self, evento=None):
        """Abre el diálogo para crear una cuenta individual de estudiante.

        Si el registro tiene éxito, la sesión se inicia automáticamente
        con la nueva identidad (el usuario no debe reescribir sus datos).
        """
        raiz = self.parent.winfo_toplevel()
        dialogo = tk.Toplevel(raiz)
        dialogo.title("Crear cuenta de estudiante")
        dialogo.configure(bg=COLORES["blanco"])
        dialogo.resizable(False, False)
        dialogo.transient(raiz)

        marco = tk.Frame(dialogo, bg=COLORES["blanco"])
        marco.pack(fill=tk.BOTH, expand=True, padx=25, pady=(20, 18))

        tk.Label(marco, text="Crea tu cuenta", bg=COLORES["blanco"],
                 fg=COLORES["primario"], font=("Segoe UI", 16, "bold")
                 ).pack(anchor="w")
        tk.Label(marco,
                 text="Tu nombre de usuario será tu identidad en el ranking "
                      "de «Aprender frases».",
                 bg=COLORES["blanco"], fg=COLORES["texto_claro"],
                 font=("Segoe UI", 9), wraplength=350, justify="left"
                 ).pack(anchor="w", pady=(0, 12))

        tk.Label(marco,
                 text=f"Nombre de usuario:* (de {MIN_CARACTERES_USUARIO} a "
                      f"{MAX_CARACTERES_USUARIO} caracteres)",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 10, "bold"), anchor="w").pack(fill=tk.X)
        entrada_nombre = tk.Entry(marco, font=("Segoe UI", 11),
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"], bd=1, relief="solid")
        entrada_nombre.pack(fill=tk.X, ipady=6, pady=(3, 10))

        tk.Label(marco,
                 text=f"Contraseña:* (mínimo {MIN_CARACTERES_CLAVE} caracteres)",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 10, "bold"), anchor="w").pack(fill=tk.X)
        entrada_clave = tk.Entry(marco, font=("Segoe UI", 11), show="•",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"], bd=1, relief="solid")
        entrada_clave.pack(fill=tk.X, ipady=6, pady=(3, 10))

        tk.Label(marco, text="Confirmar contraseña:*", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill=tk.X)
        entrada_confirmar = tk.Entry(marco, font=("Segoe UI", 11), show="•",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"], bd=1, relief="solid")
        entrada_confirmar.pack(fill=tk.X, ipady=6, pady=(3, 4))

        etiqueta_error = tk.Label(marco, text="", bg=COLORES["blanco"],
            fg=COLORES["peligro"], font=("Segoe UI", 9), wraplength=350,
            justify="left")
        etiqueta_error.pack(fill=tk.X, pady=(2, 0))

        botones = tk.Frame(marco, bg=COLORES["blanco"])
        botones.pack(fill=tk.X, pady=(12, 0))

        def cerrar(evento=None):
            dialogo.destroy()

        def crear(evento=None):
            nombre = entrada_nombre.get().strip()
            clave = entrada_clave.get().strip()
            confirmacion = entrada_confirmar.get().strip()
            if clave != confirmacion:
                etiqueta_error.config(text="Las contraseñas no coinciden.")
                return
            try:
                self.app.db.registrar_usuario(nombre, clave)
            except ValueError as error:
                etiqueta_error.config(text=str(error))
                return
            # Cuenta creada: entrada automática con la identidad propia
            self.app.iniciar_sesion(nombre, clave)
            dialogo.destroy()
            self.app.mostrar_aplicacion_principal()

        tk.Button(botones, text="Crear cuenta", bg=COLORES["exito"],
                  fg=COLORES["blanco"], font=("Segoe UI", 11, "bold"), bd=0,
                  padx=14, pady=9, cursor="hand2", command=crear
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        tk.Button(botones, text="Cancelar", bg=COLORES["texto_claro"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10), bd=0,
                  padx=14, pady=9, cursor="hand2", command=cerrar
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        entrada_nombre.bind("<Return>", lambda e: entrada_clave.focus_set())
        entrada_clave.bind("<Return>", lambda e: entrada_confirmar.focus_set())
        entrada_confirmar.bind("<Return>", crear)
        dialogo.bind("<Escape>", cerrar)
        dialogo.protocol("WM_DELETE_WINDOW", cerrar)

        # Modal: centrado sobre la ventana principal y con el foco capturado
        dialogo.update_idletasks()
        x = raiz.winfo_x() + (raiz.winfo_width() - dialogo.winfo_width()) // 2
        y = raiz.winfo_y() + (raiz.winfo_height() - dialogo.winfo_height()) // 2
        dialogo.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialogo.grab_set()
        entrada_nombre.focus_set()

    # ------------------------------------------------------------------
    # Panel principal
    # ------------------------------------------------------------------
    def _familia_iconos(self):
        """Primera familia disponible para dibujar los glifos de las tarjetas.

        En Windows basta «Segoe UI Symbol», que garantiza los seis glifos
        (✎ ⓐ ♚ ★ ♐ ⚙); en otros sistemas se prueban las familias habituales.
        Si ninguna está instalada se devuelve «Segoe UI», la familia del
        resto de la interfaz.
        """
        disponibles = set(
            tkfont.families(root=self.parent.winfo_toplevel()))
        for familia in FAMILIAS_ICONOS:
            if familia in disponibles:
                return familia
        return "Segoe UI"

    def _construir_panel(self):
        """Panel tras iniciar sesión.

        Nunca se mezclan pack y grid en el mismo contenedor: el encabezado
        usa pack sobre self.parent y las tarjetas usan grid dentro de
        'zona_tarjetas', un marco exclusivo para la rejilla.
        """
        # --- Encabezado e información (pack) ---
        tk.Label(self.parent, text=f"¡Hola, {self.app.nombre_usuario}!",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 26, "bold"), anchor="w").pack(fill=tk.X)
        tk.Label(self.parent, text="¿Qué quieres practicar hoy?",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 12), anchor="w").pack(fill=tk.X, pady=(0, 15))

        conteo = self.app.db.contar_por_dificultad()
        partidas = self.app.db.contar_partidas()
        tk.Label(self.parent,
            text=(f"Frases disponibles: {sum(conteo.values())}    "
                  f"(Fácil: {conteo.get('Fácil', 0)} · "
                  f"Normal: {conteo.get('Normal', 0)} · "
                  f"Difícil: {conteo.get('Difícil', 0)})    "
                  f"Partidas jugadas: {partidas}"),
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 10), anchor="w").pack(fill=tk.X, pady=(0, 15))

        # --- Rejilla de tarjetas (grid dentro de su propio marco) ---
        zona = tk.Frame(self.parent, bg=COLORES["claro"])
        zona.pack(fill=tk.BOTH, expand=True)
        zona.columnconfigure(0, weight=1)
        zona.columnconfigure(1, weight=1)

        # Cada tarjeta lleva el glifo Unicode de su pantalla: el MISMO con
        # el que esa pantalla aparece en el menú lateral (aplicacion.py),
        # para que la iconografía sea coherente en toda la aplicación.
        tarjetas = [
            ("\u270E", "Aprender el alfabeto",   # ✎ lápiz
             "Explora las 27 letras del alfabeto dactilológico de la LSV, "
             "incluida la Ñ.",
             "tutorial", COLORES["primario"]),
            ("\u24D0", "Aprender letras",        # ⓐ letra cercada
             "Practica la seña de cada letra del alfabeto, una por una, "
             "con la cámara o con el teclado. Sin límite de tiempo.",
             "letras", COLORES["exito"]),
            ("\u265A", "Aprender frases",        # ♚ rey
             "Deletrea frases completas con las señas frente a la cámara "
             "o con el teclado.",
             "juego", COLORES["primario_oscuro"]),
            ("\u2605", "Ranking",               # ★ estrella
             "Consulta el Top 10 de «Aprender frases»: los mejores tiempos y "
             "menos errores por nivel de dificultad. ¿Llegarás a la cima?",
             "ranking", COLORES["primario"]),
            ("\u2650", "Asistente LSV",          # ♐ flecha
             "Pregunta sobre la LSV, la dactilología y la comunidad sorda venezolana.",
             "chatbot", COLORES["acento"]),
        ]
        if self.app.es_admin:
            tarjetas.append(("\u2699", "Panel de administración",  # ⚙ engranaje
                             "Agrega, edita o elimina las frases de «Aprender frases».",
                             "admin", COLORES["peligro"]))

        # Familia tipográfica para los glifos: se resuelve UNA vez (las
        # familias instaladas no cambian entre tarjetas).
        familia_iconos = self._familia_iconos()

        for i, (icono, titulo, descripcion, destino, color) in enumerate(tarjetas):
            fila, columna = divmod(i, 2)
            zona.rowconfigure(fila, weight=1)

            tarjeta = tk.Frame(zona, bg=COLORES["blanco"],
                               highlightbackground=COLORES["borde"],
                               highlightthickness=1)
            tarjeta.grid(row=fila, column=columna, sticky="nsew",
                         padx=(0, 15) if columna == 0 else (0, 0),
                         pady=(0, 15))

            # Cabecera de la tarjeta: glifo representativo de la pantalla
            # (solo visual) seguido del título, en el color del módulo. El
            # glifo va primero y con cuerpo mayor para que lea como icono.
            # Sigue siendo pack dentro de un marco propio: no se mezclan
            # gestores de geometría.
            cabecera = tk.Frame(tarjeta, bg=COLORES["blanco"])
            cabecera.pack(fill=tk.X, padx=18, pady=(18, 6))
            tk.Label(cabecera, text=icono, bg=COLORES["blanco"], fg=color,
                     font=(familia_iconos, 24)
                     ).pack(side=tk.LEFT)
            tk.Label(cabecera, text=titulo, bg=COLORES["blanco"], fg=color,
                     font=("Segoe UI", 15, "bold"), anchor="w"
                     ).pack(side=tk.LEFT, padx=(10, 0), fill=tk.X, expand=True)
            tk.Label(tarjeta, text=descripcion, bg=COLORES["blanco"],
                     fg=COLORES["texto_claro"], font=("Segoe UI", 11),
                     wraplength=330, justify="left", anchor="w"
                     ).pack(fill=tk.X, padx=18)
            tk.Button(tarjeta, text="Abrir", bg=color, fg=COLORES["blanco"],
                      font=("Segoe UI", 10, "bold"), bd=0, padx=18, pady=8,
                      cursor="hand2",
                      command=lambda d=destino: self.app.mostrar_pantalla(d)
                      ).pack(anchor="e", padx=18, pady=18)