# -*- coding: utf-8 -*-
"""
Ayuda visual de «Aprender frases»: ventana flotante con el GIF de la seña.

El botón «Ayuda» del módulo (y el aviso automático que aparece cuando el
usuario acumula más de 5 errores formando la MISMA letra) abren esta
pequeña ventana:

  * El GIF animado de la letra que debe formarse ahora
    (datos/gifs/<LETRA>.gif, reproducido con utilidades/reproductor_gif.py),
    si el archivo existe.
  * La descripción didáctica de la seña (reconocimiento/poses_lsv.py),
    visible siempre: si el GIF faltara, sirve de respaldo.
  * Un botón «¡Entendido, sigo!», cierre con Esc o con el botón de la
    ventana, y autocierre a los SEGUNDOS_AUTOCIERRE con cuenta regresiva
    visible.

Es PURAMENTE VISUAL: no toca la base de datos ni las reglas de la partida
y NO bloquea la aplicación (no usa grab_set). Además NO roba el foco:
tras mostrarse se lo devuelve a la ventana principal, de modo que el modo
teclado de «Aprender frases» (A–Z y Ñ) sigue funcionando con la ayuda
abierta (los eventos de teclado de una Toplevel no pasan por los bindtags
de la ventana raíz, así que perder el foco rompería ese modo). Se
posiciona sobre el panel de controles (derecha) para no tapar el video de
la cámara (izquierda), donde el usuario debe mirar su mano.

Al cerrarse cancela sus propios after() y detiene el reproductor para no
dejar temporizadores sueltos.

Nota de compatibilidad: no se usan emojis a propósito (pueden verse como
cuadros en sistemas sin fuente de emojis); se emplean símbolos como «★»,
presentes tanto en Segoe UI (Windows) como en las fuentes de GNU/Linux.
"""

import tkinter as tk

from reconocimiento.poses_lsv import DESCRIPCIONES_LETRAS
from utilidades.constantes import COLORES
from utilidades.reproductor_gif import ReproductorGif, ruta_gif_letra

# Tamaño del GIF (misma proporción 300x330 del tutorial y «Aprender letras»)
TAM_GIF = (180, 198)

# Segundos hasta el autocierre (el usuario puede cerrarla antes)
SEGUNDOS_AUTOCIERRE = 10


class VentanaAyudaSena:
    """Ventana flotante con el GIF de la seña de una letra.

    Uso:
        VentanaAyudaSena(app.root, "K")                 # botón «Ayuda»
        VentanaAyudaSena(app.root, "K", sugerida=True)  # aviso automático

    Con ``sugerida=True`` el título es motivacional («¿Te atascaste con
    la «K»? Mira la seña:»), porque la abre el módulo al detectar más de
    5 errores con esa letra; con ``sugerida=False`` («Así se forma la
    «K»:») la abrió el propio usuario con el botón «Ayuda».

    La instancia se cierra sola a los SEGUNDOS_AUTOCIERRE (o al valor
    indicado en ``duracion_autocierre``, útil para las pruebas) y expone
    ``cerrar()``, ``viva()`` y los atributos ``sugerida`` y
    ``reproductor`` para quien quiera controlarla o comprobarla.
    """

    def __init__(self, ventana_principal, letra, sugerida=False,
                 duracion_autocierre=None):
        self.letra = letra
        self.sugerida = bool(sugerida)
        self.cerrada = False
        self._ids_after = []
        self._segundos_restantes = (
            SEGUNDOS_AUTOCIERRE if duracion_autocierre is None
            else max(1, int(duracion_autocierre)))

        self.ventana = tk.Toplevel(ventana_principal)
        self.ventana.title(f"Ayuda: seña de la {letra}")
        self.ventana.configure(bg=COLORES["blanco"])
        self.ventana.resizable(False, False)
        # Ventana auxiliar de la principal: sin entrada propia en la
        # barra de tareas y mantenida encima por el gestor de ventanas.
        # Si algún gestor rechaza estas opciones, nada se rompe.
        try:
            self.ventana.transient(ventana_principal)
        except tk.TclError:
            pass
        try:
            self.ventana.attributes("-topmost", True)
        except tk.TclError:
            pass

        self._construir_ui()
        self._posicionar(ventana_principal)
        try:
            self.ventana.lift()
        except tk.TclError:
            pass
        # Sin robar el foco: la ventana principal lo conserva para que el
        # modo teclado (A–Z, Ñ) siga funcionando con la ayuda abierta.
        try:
            ventana_principal.focus_set()
        except tk.TclError:
            pass

    # ==================================================================
    # Interfaz
    # ==================================================================
    def _construir_ui(self):
        titulo = (f"¿Te atascaste con la «{self.letra}»? Mira la seña:"
                  if self.sugerida
                  else f"Así se forma la «{self.letra}»:")
        tk.Label(self.ventana, text=titulo, bg=COLORES["blanco"],
                 fg=COLORES["primario"], font=("Segoe UI", 12, "bold"),
                 wraplength=224, justify="center").pack(
                     padx=14, pady=(14, 2))

        # Lienzo del GIF animado (o del aviso si el archivo no existe)
        self.lienzo_gif = tk.Canvas(self.ventana, width=TAM_GIF[0],
                                    height=TAM_GIF[1], bg=COLORES["claro"],
                                    highlightthickness=0, bd=0)
        self.lienzo_gif.pack(pady=(6, 4))
        self.reproductor = ReproductorGif(self.lienzo_gif, tamano=TAM_GIF)

        # Descripción didáctica de la seña (siempre visible: respaldo
        # para el caso improbable de que falte el GIF)
        descripcion = DESCRIPCIONES_LETRAS.get(self.letra, "")
        if descripcion:
            tk.Label(self.ventana, text=descripcion,
                     bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                     font=("Segoe UI", 10), wraplength=224,
                     justify="center").pack(padx=14, pady=(0, 6))

        self.boton_seguir = tk.Button(
            self.ventana, text="¡Entendido, sigo!",
            bg=COLORES["exito"], fg=COLORES["blanco"],
            font=("Segoe UI", 11, "bold"), bd=0, padx=18, pady=7,
            cursor="hand2", command=self.cerrar,
            activebackground=COLORES["primario_oscuro"],
            activeforeground=COLORES["blanco"])
        self.boton_seguir.pack(pady=(2, 4))

        self.etiqueta_cuenta = tk.Label(
            self.ventana,
            text=f"Se cierra sola en {self._segundos_restantes} s · "
                 "Esc para cerrar",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 8))
        self.etiqueta_cuenta.pack(pady=(0, 10))

        self.ventana.bind("<Escape>", self._al_pulsar_escape)
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrar)

        # GIF de la seña, si existe (la descripción quedó como respaldo)
        self._gif_activo = self.reproductor.cargar(ruta_gif_letra(self.letra))
        if not self._gif_activo:
            self.lienzo_gif.create_text(
                TAM_GIF[0] // 2, TAM_GIF[1] // 2,
                text=f"(sin GIF de la {self.letra})",
                fill=COLORES["texto_claro"], font=("Segoe UI", 10, "italic"))

        self._ids_after.append(
            self.ventana.after(1000, self._tic_cuenta_regresiva))

    # ==================================================================
    # Posicionamiento
    # ==================================================================
    def _posicionar(self, ventana_principal):
        """Coloca la ventana sobre el panel de controles (derecha).

        Así no tapa el video de la cámara (izquierda), donde el usuario
        debe mirar su mano mientras consulta la ayuda.
        """
        self.ventana.update_idletasks()
        ancho = self.ventana.winfo_reqwidth()
        alto = self.ventana.winfo_reqheight()
        try:
            px = ventana_principal.winfo_rootx()
            py = ventana_principal.winfo_rooty()
            pw = ventana_principal.winfo_width()
            ph = ventana_principal.winfo_height()
        except Exception:
            px, py, pw, ph = 0, 0, 0, 0
        if pw < 50 or ph < 50:
            # Ventana principal aún sin mapa: esquina de la pantalla
            pw = self.ventana.winfo_screenwidth()
            ph = self.ventana.winfo_screenheight()
            px, py = 0, 0
        x = max(px, px + pw - ancho - 24)   # pegada al borde derecho…
        y = py + max(24, (ph - alto) // 4)  # …y hacia arriba, sin la cámara
        self.ventana.geometry(f"+{x}+{y}")

    # ==================================================================
    # Cierre y cuenta regresiva
    # ==================================================================
    def _tic_cuenta_regresiva(self):
        """Actualiza la cuenta regresiva y cierra al llegar a cero."""
        if self.cerrada or not self.viva():
            return
        self._segundos_restantes -= 1
        if self._segundos_restantes <= 0:
            self.cerrar()
            return
        try:
            self.etiqueta_cuenta.config(
                text=f"Se cierra sola en {self._segundos_restantes} s · "
                     "Esc para cerrar")
        except tk.TclError:
            return
        self._ids_after.append(
            self.ventana.after(1000, self._tic_cuenta_regresiva))

    def viva(self):
        """True si la ventana sigue abierta (útil para las pruebas)."""
        try:
            return bool(self.ventana.winfo_exists())
        except tk.TclError:
            return False

    def _al_pulsar_escape(self, evento=None):
        self.cerrar()

    def cerrar(self):
        """Cierra la ventana, detiene el GIF y cancela sus after()."""
        if self.cerrada:
            return
        self.cerrada = True
        try:
            self.reproductor.detener()
        except Exception:
            pass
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
