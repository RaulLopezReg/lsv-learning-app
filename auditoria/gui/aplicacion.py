# -*- coding: utf-8 -*-
"""
Aplicación principal "Aprendo LSV": ventana Tkinter con navegación por pantallas.

Correcciones respecto a la versión anterior:
  1) El área de contenido se crea ANTES de mostrar la primera pantalla.
     Antes valía None durante el arranque; ttk.Frame(None) toma en silencio
     la ventana raíz como padre, así que el login inicial quedaba colgado de
     la raíz y _destruir_pantalla_actual() (que solo limpia los hijos del área
     de contenido) jamás lo eliminaba: de ahí las pantallas duplicadas.
  2) mostrar_pantalla() ya no deja la interfaz "a medias" si una pantalla
     falla: se destruye el marco parcial y se muestra un aviso en pantalla.
  3) cerrar_sesion() pasa por mostrar_pantalla(), como el resto de la
     navegación (antes construía el login fuera de ese ciclo de vida).
  4) mostrar_pantalla() guarda en marco._screen_ref la INSTANCIA de la
     pantalla. Antes se asignaba el valor de retorno del constructor
     (None), así que _destruir_pantalla_actual() jamás encontraba un
     cleanup() que ejecutar y la cámara/el teclado quedaban activos tras
     salir de una pantalla de práctica. Ahora el cleanup() sí corre al
     navegar entre pantallas.
"""

import os
import threading
import tkinter as tk
from tkinter import ttk

from utilidades.constantes import COLORES, USUARIO_ADMIN
from utilidades.camara import Camara
from base_datos.gestor_bd import GestorBD
from chatbot.bot_lsv import BotLSV

from gui.pantallas.pantalla_inicio import PantallaInicio
from gui.pantallas.pantalla_tutorial import PantallaTutorial
from gui.pantallas.pantalla_letras import PantallaLetras
from gui.pantallas.pantalla_juego import PantallaJuego
from gui.pantallas.pantalla_ranking import PantallaRanking
from gui.pantallas.pantalla_admin import PantallaAdmin
from gui.pantallas.pantalla_chatbot import PantallaChatbot

PANTALLAS = {
    "inicio": PantallaInicio,
    "tutorial": PantallaTutorial,
    "letras": PantallaLetras,
    "juego": PantallaJuego,
    "ranking": PantallaRanking,
    "admin": PantallaAdmin,
    "chatbot": PantallaChatbot,
}


class AplicacionLSV:
    """Aplicación principal del profesor de LSV."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Aprendo LSV — Lengua de Señas Venezolana")
        self.root.geometry("1150x720")
        self.root.minsize(960, 640)
        self.root.configure(bg=COLORES["claro"])

        try:
            self.root.iconbitmap(os.path.join(os.path.dirname(__file__),
                                              "..", "assets", "icono.ico"))
        except Exception:
            pass

        # Componentes centrales
        self.db = GestorBD()
        self.bot = BotLSV()
        self.camara = Camara()

        # Estado del reconocedor (carga en segundo plano)
        self.reconocedor = None
        self.error_reconocedor = None
        self.cargando_reconocedor = False
        self._hilo_carga = None       # hilo que carga/entrena el reconocedor
        self._cerrando = False        # al_cerrar() ya comenzó (idempotencia)
        self.cierre_atascado = False  # MediaPipe no llegó a cerrar limpio

        # Estado de la sesión
        self.pantalla_actual = None
        self.sesion_iniciada = False
        self.es_admin = False
        self.nombre_usuario = ""   # se fija al iniciar sesión

        self._configurar_estilos()

        self.contenedor = ttk.Frame(self.root, style="App.TFrame")
        self.contenedor.pack(fill=tk.BOTH, expand=True)

        # ------------------------------------------------------------------
        # CORRECCIÓN 1: crear el área de contenido ANTES de la primera
        # pantalla. Así el marco de cada pantalla siempre vive dentro del
        # área de contenido y puede ser destruido al navegar.
        # ------------------------------------------------------------------
        self.barra_lateral = None
        self.area_contenido = None
        self.botones_navegacion = {}
        self._construir_area_contenido()

        self._preparar_reconocedor()

        self.mostrar_pantalla("inicio")
        self.root.protocol("WM_DELETE_WINDOW", self.al_cerrar)

    # ------------------------------------------------------------------
    # Reconocedor en segundo plano
    # ------------------------------------------------------------------
    def _preparar_reconocedor(self):
        """Carga/entrena el reconocedor en segundo plano (no bloquea la interfaz)."""
        if self.cargando_reconocedor or self.reconocedor or self.error_reconocedor:
            return
        self.cargando_reconocedor = True

        def cargar():
            try:
                from reconocimiento.reconocedor_lsv import ReconocedorLSV
                self.reconocedor = ReconocedorLSV()
                # Si la ventana se cerró mientras cargaba/entrenaba, liberar
                # enseguida: no dejar un landmarker vivo tras el apagado.
                if self._cerrando:
                    self.reconocedor.liberar()
            except Exception as e:
                self.error_reconocedor = str(e)
                print(f"Reconocedor no disponible: {e}")
            finally:
                self.cargando_reconocedor = False

        self._hilo_carga = threading.Thread(target=cargar, daemon=True)
        self._hilo_carga.start()

    def obtener_reconocedor(self):
        """Devuelve el reconocedor LSV (o None si aún no está listo)."""
        return self.reconocedor

    # ------------------------------------------------------------------
    # Estilos
    # ------------------------------------------------------------------
    def _configurar_estilos(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("App.TFrame", background=COLORES["claro"])
        self.style.configure("Card.TFrame", background=COLORES["blanco"])
        self.style.configure("Sidebar.TFrame", background=COLORES["oscuro"])

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _construir_barra_lateral(self):
        if self.barra_lateral:
            self.barra_lateral.destroy()

        self.barra_lateral = ttk.Frame(self.contenedor, style="Sidebar.TFrame", width=230)
        self.barra_lateral.pack(side=tk.LEFT, fill=tk.Y)
        self.barra_lateral.pack_propagate(False)

        marco_titulo = tk.Frame(self.barra_lateral, bg=COLORES["oscuro"], height=70)
        marco_titulo.pack(fill=tk.X, pady=(0, 10))
        marco_titulo.pack_propagate(False)
        tk.Label(marco_titulo, text="Aprendo LSV", bg=COLORES["oscuro"],
                 fg=COLORES["blanco"], font=("Segoe UI", 15, "bold")
                 ).place(relx=0.5, rely=0.5, anchor="center")

        marco_usuario = tk.Frame(self.barra_lateral, bg=COLORES["oscuro"], height=40)
        marco_usuario.pack(fill=tk.X, padx=15, pady=(0, 15))
        marco_usuario.pack_propagate(False)
        rol = "Administrador" if self.es_admin else "Estudiante"
        color_rol = COLORES["acento"] if self.es_admin else COLORES["exito"]
        tk.Label(marco_usuario, text=f"{self.nombre_usuario}\n({rol})",
                 bg=COLORES["oscuro"], fg=color_rol, font=("Segoe UI", 9),
                 justify="center").place(relx=0.5, rely=0.5, anchor="center")

        items = [
            ("inicio", "Inicio", "\u2302"),
            ("tutorial", "Aprender el alfabeto", "\u270E"),
            ("letras", "Aprender letras", "\u24D0"),
            ("juego", "Aprender frases", "\u265A"),
            ("ranking", "Ranking", "\u2605"),
            ("chatbot", "Asistente LSV", "\u2650"),
        ]
        if self.es_admin:
            items.append(("admin", "Panel de administración", "\u2699"))

        for clave, etiqueta, icono in items:
            boton = tk.Button(self.barra_lateral,
                text=f"  {icono}  {etiqueta}",
                bg=COLORES["oscuro"], fg=COLORES["blanco"],
                font=("Segoe UI", 11), bd=0, padx=20, pady=12, anchor="w",
                cursor="hand2",
                command=lambda k=clave: self.mostrar_pantalla(k))
            boton.pack(fill=tk.X, padx=5, pady=2)
            self.botones_navegacion[clave] = boton
            boton.bind("<Enter>", lambda e, b=boton: b.config(bg=COLORES["primario"]))
            boton.bind("<Leave>", lambda e, b=boton, k=clave: b.config(
                bg=COLORES["primario"] if self.pantalla_actual == k else COLORES["oscuro"]))

        marco_salida = tk.Frame(self.barra_lateral, bg=COLORES["oscuro"])
        marco_salida.pack(side=tk.BOTTOM, fill=tk.X, padx=15, pady=15)
        tk.Button(marco_salida, text="«  Cerrar sesión", bg=COLORES["peligro"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=15, pady=8, cursor="hand2",
                  command=self.cerrar_sesion).pack(fill=tk.X)

    def _construir_area_contenido(self):
        """Crea (o vuelve a crear) el área de contenido.

        Si ya existía, primero ejecuta el cleanup() de la pantalla vigente
        para liberar recursos (cámara, temporizadores, etc.).
        """
        if self.area_contenido is not None:
            self._destruir_pantalla_actual()
            self.area_contenido.destroy()
        self.area_contenido = ttk.Frame(self.contenedor, style="App.TFrame")
        self.area_contenido.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                                 padx=20, pady=20)

    def _destruir_pantalla_actual(self):
        """Ejecuta cleanup() de la pantalla vigente y destruye sus widgets."""
        if self.area_contenido is None:
            return
        for widget in self.area_contenido.winfo_children():
            ref = getattr(widget, "_screen_ref", None)
            if ref is not None and hasattr(ref, "cleanup"):
                try:
                    ref.cleanup()
                except Exception:
                    pass
            widget.destroy()

    def mostrar_pantalla(self, nombre):
        """Cambia a la pantalla indicada.

        CORRECCIÓN 2: si la construcción de una pantalla falla, ya no queda
        una interfaz a medias ni la excepción se propaga hasta el callback
        de Tkinter: se destruye el marco parcial y se muestra un aviso.
        """
        if nombre == "admin" and not self.es_admin:
            nombre = "inicio"

        # Sin área de contenido no hay dónde poner la pantalla
        if self.area_contenido is None:
            self._construir_area_contenido()

        for clave, boton in self.botones_navegacion.items():
            boton.config(bg=COLORES["primario"] if clave == nombre
                         else COLORES["oscuro"])

        self._destruir_pantalla_actual()
        self.pantalla_actual = nombre

        marco = ttk.Frame(self.area_contenido, style="App.TFrame")
        marco.pack(fill=tk.BOTH, expand=True)

        try:
            # CORRECCIÓN 4: guardar la instancia (el constructor devuelve
            # None); así cleanup() se ejecuta de verdad al navegar.
            pantalla = PANTALLAS[nombre](marco, self)
            marco._screen_ref = pantalla
        except Exception as e:
            import traceback
            traceback.print_exc()
            try:
                marco.destroy()
            except Exception:
                pass
            tk.Label(self.area_contenido,
                     text=(f"No se pudo cargar la pantalla «{nombre}».\n"
                           f"Detalle: {e}"),
                     bg=COLORES["claro"], fg=COLORES["peligro"],
                     font=("Segoe UI", 12), justify="center"
                     ).pack(expand=True)

    # ------------------------------------------------------------------
    # Sesión
    # ------------------------------------------------------------------
    def iniciar_sesion(self, usuario, clave):
        """Autentica las credenciales.

        El administrador se autentica contra su registro de la base de
        datos (hash PBKDF2, igual que los estudiantes): la contraseña ya
        no se compara en texto plano contra constantes.py (LEV-5). Los
        estudiantes inician sesión con la cuenta que registraron: el
        nombre de la cuenta se usa como su identidad en la aplicación y
        en el ranking.
        """
        usuario = (usuario or "").strip()
        if usuario == USUARIO_ADMIN and self.db.autenticar_admin(clave or ""):
            self.es_admin = True
            self.nombre_usuario = "Administrador"
            self.sesion_iniciada = True
            return True
        datos = self.db.autenticar_usuario(usuario, clave)
        if datos is not None:
            self.es_admin = False
            self.nombre_usuario = datos["nombre"]
            self.sesion_iniciada = True
            return True
        return False

    def mostrar_aplicacion_principal(self):
        self._construir_barra_lateral()
        self._construir_area_contenido()   # destruye el login y crea una limpia
        self.mostrar_pantalla("inicio")

    def cerrar_sesion(self):
        self.es_admin = False
        self.sesion_iniciada = False
        self.nombre_usuario = ""
        self.camara.detener()

        if self.barra_lateral is not None:
            self.barra_lateral.destroy()
            self.barra_lateral = None
        self.botones_navegacion = {}
        self.pantalla_actual = None

        # CORRECCIÓN 3: ahora se pasa por mostrar_pantalla(), con el mismo
        # ciclo de vida (cleanup incluido) que el resto de pantallas.
        self.mostrar_pantalla("inicio")

    # ------------------------------------------------------------------
    # Cierre de la aplicación
    # ------------------------------------------------------------------
    def al_cerrar(self):
        """Cierre ordenado y a prueba de bloqueos (idempotente).

        CORRECCIÓN del cuelgue «No responde» al cerrar la ventana durante
        una práctica: este método llamaba en cadena
        reconocedor.liberar() → MediaPipe HandLandmarker.close(), que
        espera a un ejecutor interno SIN límite de tiempo
        (executor.submit(...).result() en el traceback del reporte). Esa
        espera se quedó colgada (defecto conocido de la API de tareas de
        MediaPipe: el landmarker se crea en un hilo de carga en segundo
        plano y se cierra desde el hilo de la interfaz; Python 3.13+/3.14
        aún no está soportado por MediaPipe) y la ventana quedaba
        congelada hasta matar el proceso con Ctrl+C.

        Ahora:
          1) se detiene la cámara (su hilo ya tiene su propio tope);
          2) si el reconocedor aún se está cargando/entrenando en segundo
             plano, se le espera un margen breve y se libera en cuanto esté
             listo (no queda nada vivo tras el apagado);
          3) liberar() ya nunca bloquea indefinidamente (hilo vigilante
             con tope: ver DetectorManos.liberar);
          4) si el cierre interno quedó atascado, se marca
             self.cierre_atascado para que main() termine el proceso de
             inmediato (os._exit) y no se cuelgue después en el apagado
             de los hilos internos de MediaPipe («Exception ignored on
             threading shutdown»).
        """
        if self._cerrando:
            return
        self._cerrando = True
        try:
            self.camara.detener()
        except Exception:
            pass

        # Margen breve para el hilo de carga (primer arranque: entrenamiento
        # o descarga del modelo). Si no termina, no hay garantía de cierre
        # limpio: se preferirá la salida inmediata en main().
        hilo = self._hilo_carga
        if self.reconocedor is None and hilo is not None and hilo.is_alive():
            hilo.join(timeout=5.0)
            if hilo.is_alive():
                self.cierre_atascado = True

        if self.reconocedor is not None:
            try:
                self.cierre_atascado = not self.reconocedor.liberar()
            except Exception:
                self.cierre_atascado = True

        try:
            self.root.destroy()
        except Exception:
            pass   # la ventana ya pudo quedar destruida (p. ej., tras Ctrl+C)

    def ejecutar(self):
        self.root.mainloop()