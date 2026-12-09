# -*- coding: utf-8 -*-
"""
Celebración de «Aprender frases»: tarjeta flotante de felicitación.

Cuando el usuario completa una frase, en lugar del messagebox.showinfo
estándar de la versión anterior aparece esta tarjeta festiva:

  * Encabezado con degradado azul → violeta → rosa y estrellas dibujadas.
  * Confeti animado (relleno inicial + lluvia continua) dibujado en un
    Canvas: rectángulos, círculos y triángulos de colores que caen con
    balanceo. Sin imágenes ni librerías nuevas: es Tkinter puro.
  * La frase completada, fichas con el tiempo, los errores y el nivel,
    y un mensaje de ánimo elegido al azar.
  * Banda dorada «¡NUEVO RÉCORD!» cuando se supera la mejor marca del
    nivel (antes era un segundo messagebox).
  * Botón «¡Seguir aprendiendo!», cierre con Esc o con un clic en
    cualquier punto de la tarjeta, y autocierre a los 12 segundos con
    cuenta regresiva visible.

Es PURAMENTE ESTÉTICA: no toca la base de datos, no cambia las reglas de
la partida ni el ranking, y no bloquea la aplicación (no usa grab_set).
Al cerrarse cancela sus propios after() para no dejar temporizadores sueltos.

Nota de compatibilidad: no se usan emojis a propósito (pueden verse como
cuadros en sistemas sin fuente de emojis); la decoración se dibuja en el
Canvas y se emplean símbolos universales como «★», presentes tanto en la
fuente Segoe UI (Windows) como en las fuentes habituales de GNU/Linux.
"""

import math
import random
import tkinter as tk

from utilidades.constantes import COLORES

# Colores festivos del confeti
PALETA_CONFETI = [
    "#F25C54", "#F4A259", "#F7C548", "#5CB270", "#4C9F70",
    "#5B8DEF", "#7B3FE4", "#E24AA2", "#00C2A8", "#FF8C42",
]

# Degradado del encabezado (azul primario → violeta → rosa festivo)
DEGRADADO_CABECERA = ["#2457C5", "#7B3FE4", "#E24AA2"]

# Degradado dorado de la banda de nuevo récord
DEGRADADO_RECORD = ["#F7C548", "#E8A020"]

# Cantidad total de partículas de confeti
CANTIDAD_CONFETI = 90

MENSAJES_ANIMO = [
    "¡Excelente trabajo! Tus manos ya hablan LSV.",
    "¡Lo lograste! Cada frase te acerca más a la fluidez.",
    "¡Muy bien! Se nota la práctica letra por letra.",
    "¡Fantástico! Sigues deletreando cada vez mejor.",
    "¡Bravo! Un paso más y esa frase será pan comido.",
    "¡Increíble! Así se aprende la Lengua de Señas Venezolana.",
    "¡Perfecto! Sigue así y pronto deletrearás sin pensar.",
    "¡Eres imparable! La constancia es tu mejor seña.",
]


class VentanaCelebracion:
    """Tarjeta flotante de felicitación por frase completada.

    Uso:
        VentanaCelebracion(app.root, {
            "frase": "HOLA",
            "tiempo": 75,            # segundos transcurridos
            "errores": 2,
            "dificultad": "Fácil",
            "jugador": "Ana",
            "nuevo_record": True,
        })

    La instancia se cierra sola a los SEGUNDOS_AUTOCIERRE (o tras el valor
    indicado en ``duracion_autocierre``, útil para las pruebas) y expone
    ``cerrar()`` y el atributo ``cerrada`` para quien quiera controlarla.
    """

    SEGUNDOS_AUTOCIERRE = 12
    MS_CONFETI = 33            # ~30 fotogramas por segundo
    MARGEN = 30                # franja oscura de confeti alrededor de la tarjeta

    def __init__(self, ventana_principal, datos, duracion_autocierre=None):
        self.datos = dict(datos)
        self.cerrada = False
        self.hay_record = bool(self.datos.get("nuevo_record"))
        self._ids_after = []
        self.particulas = []
        self._segundos_restantes = (
            self.SEGUNDOS_AUTOCIERRE if duracion_autocierre is None
            else max(1, int(duracion_autocierre)))

        self.ventana = tk.Toplevel(ventana_principal)
        self.ventana.title("¡Frase completada!")
        self.ventana.configure(bg=COLORES["oscuro"])
        self.ventana.resizable(False, False)
        # Tarjeta sin bordes de ventana: no es un messagebox, es una
        # celebración. Si el gestor de ventanas lo rechaza, se muestra
        # decorada y nada se rompe.
        try:
            self.ventana.overrideredirect(True)
        except tk.TclError:
            pass
        try:
            self.ventana.attributes("-topmost", True)
        except tk.TclError:
            pass

        self._construir_ui()
        self._posicionar(ventana_principal)
        self._llenar_confeti_inicial()
        self._ids_after.append(
            self.ventana.after(self.MS_CONFETI, self._animar_confeti))
        self._ids_after.append(
            self.ventana.after(1000, self._tic_cuenta_regresiva))
        self._aparecer()
        try:
            self.ventana.lift()
            self.ventana.focus_set()
        except tk.TclError:
            pass

    # ==================================================================
    # Interfaz
    # ==================================================================
    def _construir_ui(self):
        # Lienzo de fondo que ocupa toda la ventana: sobre él cae el
        # confeti y en el centro flota la tarjeta blanca.
        self.lienzo = tk.Canvas(self.ventana, bg=COLORES["oscuro"],
                                highlightthickness=0, bd=0)
        self.lienzo.place(x=0, y=0, relwidth=1, relheight=1)

        self.tarjeta = tk.Frame(self.lienzo, bg=COLORES["blanco"])
        self.tarjeta.place(relx=0.5, rely=0.5, anchor="center")

        # --- Encabezado con degradado y estrellas --------------------
        ancho = 480
        self.cabecera = tk.Canvas(self.tarjeta, width=ancho, height=108,
                                  highlightthickness=0, bd=0)
        self.cabecera.pack(fill=tk.X)
        self._pintar_degradado(self.cabecera, 0, 0, ancho, 108,
                               DEGRADADO_CABECERA)
        self.cabecera.create_text(ancho // 2, 36,
                                  text="★ ¡Frase completada! ★",
                                  fill="#FFFFFF", font=("Segoe UI", 21, "bold"))
        self.cabecera.create_text(ancho // 2, 72,
                                  text="Deletreaste toda la frase con la LSV",
                                  fill="#F4EBFF", font=("Segoe UI", 11))
        for x, y, r in ((38, 28, 6), (54, 62, 4), (70, 40, 3),
                        (442, 30, 5), (426, 66, 3), (410, 44, 4),
                        (24, 84, 3), (456, 86, 4)):
            self._dibujar_estrella(self.cabecera, x, y, r, "#FFE08A")

        # --- Cuerpo de la tarjeta ------------------------------------
        cuerpo = tk.Frame(self.tarjeta, bg=COLORES["blanco"])
        cuerpo.pack(fill=tk.BOTH, expand=True, padx=26, pady=(16, 18))

        frase = self.datos.get("frase", "")
        tk.Label(cuerpo, text=f"«{frase}»",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 16, "bold"), wraplength=430,
                 justify="center").pack(pady=(0, 12))

        # Fichas de estadísticas de la ronda
        tiempo = int(self.datos.get("tiempo", 0))
        errores = int(self.datos.get("errores", 0))
        dificultad = self.datos.get("dificultad", "")
        fichas = tk.Frame(cuerpo, bg=COLORES["blanco"])
        fichas.pack(pady=(0, 12))
        self._crear_ficha(fichas, "Tiempo",
                          f"{tiempo // 60}:{tiempo % 60:02d}",
                          COLORES["primario"], 0)
        self._crear_ficha(fichas, "Errores", str(errores),
                          COLORES["exito"] if errores == 0
                          else COLORES["peligro"], 1)
        self._crear_ficha(fichas, "Nivel", dificultad, COLORES["acento"], 2)

        # Mensaje de ánimo (aleatorio en cada celebración)
        tk.Label(cuerpo, text=random.choice(MENSAJES_ANIMO),
                 bg=COLORES["blanco"], fg=COLORES["primario"],
                 font=("Segoe UI", 11, "italic"), wraplength=430,
                 justify="center").pack(pady=(0, 10))

        # Banda dorada de nuevo récord (solo si corresponde)
        if self.hay_record:
            self.banner_record = tk.Canvas(cuerpo, width=430, height=56,
                                           highlightthickness=0, bd=0)
            self.banner_record.pack(pady=(0, 10))
            self._pintar_degradado(self.banner_record, 0, 0, 430, 56,
                                   DEGRADADO_RECORD)
            self.banner_record.create_text(
                215, 21,
                text=f"★ ¡NUEVO RÉCORD DEL NIVEL «{dificultad}»! ★",
                fill="#5A3E00", font=("Segoe UI", 13, "bold"))
            self.banner_record.create_text(
                215, 42,
                text="Encabezas el ranking con este resultado",
                fill="#7A5800", font=("Segoe UI", 9))

        jugador = self.datos.get("jugador") or "Anónimo"
        tk.Label(cuerpo,
                 text=f"Tu resultado quedó registrado en el ranking del "
                      f"nivel «{dificultad}» como {jugador}.",
                 bg=COLORES["blanco"], fg=COLORES["texto_claro"],
                 font=("Segoe UI", 9), wraplength=430,
                 justify="center").pack(pady=(0, 14))

        self.boton_seguir = tk.Button(
            cuerpo, text="¡Seguir aprendiendo!",
            bg=COLORES["exito"], fg=COLORES["blanco"],
            font=("Segoe UI", 12, "bold"), bd=0, padx=22, pady=9,
            cursor="hand2", command=self.cerrar,
            activebackground=COLORES["primario_oscuro"],
            activeforeground=COLORES["blanco"])
        self.boton_seguir.pack()

        self.etiqueta_cuenta = tk.Label(
            cuerpo,
            text=f"Se cierra sola en {self._segundos_restantes} s · "
                 "Esc o clic para cerrar",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 8))
        self.etiqueta_cuenta.pack(pady=(8, 0))

        # Clic en cualquier parte de la tarjeta (excepto el botón, que ya
        # tiene su propio comando) también cierra la celebración.
        self._vincular_clic(self.tarjeta)
        self.ventana.bind("<Escape>", self._al_pulsar_escape)
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrar)

    def _crear_ficha(self, padre, titulo, valor, color, columna):
        """Una ficha pequeña de estadística dentro de la tarjeta."""
        ficha = tk.Frame(padre, bg=COLORES["claro"], padx=18, pady=8)
        ficha.grid(row=0, column=columna, padx=7)
        tk.Label(ficha, text=titulo, bg=COLORES["claro"],
                 fg=COLORES["texto_claro"],
                 font=("Segoe UI", 9, "bold")).pack()
        tk.Label(ficha, text=valor, bg=COLORES["claro"], fg=color,
                 font=("Segoe UI", 15, "bold")).pack()

    @staticmethod
    def _dibujar_estrella(lienzo, cx, cy, radio, color):
        """Dibuja una estrella de 5 puntas en el lienzo indicado."""
        puntos = []
        for i in range(10):
            angulo = math.pi / 2 + i * math.pi / 5
            r = radio if i % 2 == 0 else radio * 0.45
            puntos.extend([cx + r * math.cos(angulo),
                           cy - r * math.sin(angulo)])
        return lienzo.create_polygon(puntos, fill=color, outline="")

    @staticmethod
    def _pintar_degradado(lienzo, x0, y0, x1, y1, colores, pasos=120):
        """Degradado horizontal interpolando entre varios colores."""
        ancho = max(1, x1 - x0)
        tramos = len(colores) - 1
        franja = ancho / pasos
        for i in range(pasos):
            t = i / (pasos - 1) if pasos > 1 else 0.0
            indice = min(int(t * tramos), tramos - 1)
            t_local = t * tramos - indice
            color = VentanaCelebracion._color_intermedio(
                colores[indice], colores[indice + 1], t_local)
            x = x0 + int(ancho * t)
            lienzo.create_rectangle(x, y0, int(x + franja + 2), y1,
                                    fill=color, outline="")

    @staticmethod
    def _color_intermedio(c1, c2, t):
        """Color hex intermedio entre c1 y c2 según t (0..1)."""
        r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
        r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
        r = int(r1 + (r2 - r1) * t)
        g = int(g1 + (g2 - g1) * t)
        b = int(b1 + (b2 - b1) * t)
        return f"#{r:02X}{g:02X}{b:02X}"

    # ==================================================================
    # Posicionamiento y aparición
    # ==================================================================
    def _posicionar(self, ventana_principal):
        """Dimensiona la ventana y la centra sobre la ventana principal."""
        self.ventana.update_idletasks()
        ancho_tarjeta = max(self.tarjeta.winfo_reqwidth(), 480)
        alto_tarjeta = max(self.tarjeta.winfo_reqheight(), 420)
        self._ancho = ancho_tarjeta + self.MARGEN * 2
        self._alto = alto_tarjeta + self.MARGEN * 2
        self.ventana.geometry(f"{self._ancho}x{self._alto}")

        try:
            px = ventana_principal.winfo_rootx()
            py = ventana_principal.winfo_rooty()
            pw = ventana_principal.winfo_width()
            ph = ventana_principal.winfo_height()
        except Exception:
            px, py, pw, ph = 0, 0, 0, 0
        if pw < 50 or ph < 50:
            # Ventana principal aún sin mapa: centrar en la pantalla
            pw = self.ventana.winfo_screenwidth()
            ph = self.ventana.winfo_screenheight()
            px, py = 0, 0
        x = px + max(0, (pw - self._ancho) // 2)
        y = py + max(0, (ph - self._alto) // 3)   # un poco arriba del centro
        self.ventana.geometry(f"+{x}+{y}")

    def _aparecer(self):
        """Fundido de entrada con -alpha (si el sistema lo permite)."""
        pasos = 8

        def paso(i=0):
            if self.cerrada:
                return
            try:
                self.ventana.attributes("-alpha", (i + 1) / pasos)
            except tk.TclError:
                return          # sin soporte de transparencia: ya está visible
            if i + 1 < pasos:
                self._ids_after.append(
                    self.ventana.after(20, lambda: paso(i + 1)))

        try:
            self.ventana.attributes("-alpha", 0.0)
        except tk.TclError:
            return              # sin soporte: se muestra directamente
        self._ids_after.append(self.ventana.after(20, paso))

    # ==================================================================
    # Confeti
    # ==================================================================
    def _crear_particula(self, ancho, alto, inicial=False):
        """Una partícula de confeti dibujada en el lienzo de fondo."""
        forma = random.choice(("rect", "oval", "tri"))
        color = random.choice(PALETA_CONFETI)
        tam = random.randint(4, 9)
        x = random.uniform(0, max(ancho - tam, tam))
        if inicial:
            y = random.uniform(-20, alto * 0.6)
        else:
            y = random.uniform(-30, -8)
        if forma == "rect":
            id_item = self.lienzo.create_rectangle(
                x, y, x + tam, y + tam * 0.6, fill=color, outline="")
        elif forma == "oval":
            id_item = self.lienzo.create_oval(
                x, y, x + tam, y + tam, fill=color, outline="")
        else:
            id_item = self.lienzo.create_polygon(
                x, y, x + tam, y, x + tam / 2, y + tam,
                fill=color, outline="")
        return {"id": id_item, "vy": random.uniform(1.6, 4.2),
                "amp": random.uniform(0.6, 2.2),
                "fase": random.uniform(0, 2 * math.pi), "tic": 0}

    def _llenar_confeti_inicial(self):
        """Rellena media pantalla de confeti para que no empiece vacía."""
        for _ in range(CANTIDAD_CONFETI // 2):
            self.particulas.append(self._crear_particula(
                self._ancho, self._alto, inicial=True))

    def _animar_confeti(self):
        """Tic de la animación: caída con balanceo y reposición."""
        if self.cerrada or not self._ventana_viva():
            return
        ancho = max(self.lienzo.winfo_width(), self._ancho)
        alto = max(self.lienzo.winfo_height(), self._alto)
        if len(self.particulas) < CANTIDAD_CONFETI:
            for _ in range(3):      # reposición gradual: lluvia continua
                self.particulas.append(self._crear_particula(ancho, alto))
        for p in self.particulas:
            p["tic"] += 1
            dx = math.sin(p["fase"] + p["tic"] * 0.08) * p["amp"]
            self.lienzo.move(p["id"], dx, p["vy"])
            coords = self.lienzo.coords(p["id"])
            if coords and coords[1] > alto + 12:
                self.lienzo.move(p["id"], 0, -(alto + 40))
        self._ids_after.append(
            self.ventana.after(self.MS_CONFETI, self._animar_confeti))

    # ==================================================================
    # Cierre y cuenta regresiva
    # ==================================================================
    def _tic_cuenta_regresiva(self):
        """Actualiza la cuenta regresiva y cierra al llegar a cero."""
        if self.cerrada or not self._ventana_viva():
            return
        self._segundos_restantes -= 1
        if self._segundos_restantes <= 0:
            self.cerrar()
            return
        try:
            self.etiqueta_cuenta.config(
                text=f"Se cierra sola en {self._segundos_restantes} s · "
                     "Esc o clic para cerrar")
        except tk.TclError:
            return
        self._ids_after.append(
            self.ventana.after(1000, self._tic_cuenta_regresiva))

    def _ventana_viva(self):
        try:
            return bool(self.ventana.winfo_exists())
        except tk.TclError:
            return False

    def _al_pulsar_escape(self, evento=None):
        self.cerrar()

    def _vincular_clic(self, widget):
        """Clic en cualquier parte de la tarjeta cierra la celebración."""
        widget.bind("<Button-1>", lambda evento: self.cerrar())
        for hijo in widget.winfo_children():
            if hijo is not self.boton_seguir:   # el botón ya cierra por sí solo
                self._vincular_clic(hijo)

    def cerrar(self):
        """Cierra la tarjeta y cancela todas sus animaciones pendientes."""
        if self.cerrada:
            return
        self.cerrada = True
        for id_after in list(self._ids_after):
            try:
                self.ventana.after_cancel(id_after)
            except Exception:
                pass
        self._ids_after.clear()
        try:
            self.ventana.destroy()
        except tk.TclError:
            pass