# -*- coding: utf-8 -*-
"""
Pantalla «Aprender frases» (antes llamada «Juego»): forma frases deletreando
con la LSV frente a la cámara. El renombrado del módulo es únicamente
cosmético: la funcionalidad no cambió.

Selección de frase concreta:
  Además del sorteo aleatorio, el selector «Elegir frase concreta» permite
  practicar una frase ESPECÍFICA del nivel vigente (por ejemplo, una que
  contenga letras aún no practicadas). La elección se aplica al pulsar
  «Nueva frase» y, con la partida activa, cambia el objetivo al instante
  reiniciando la ronda (progreso y errores de la ronda anterior se
  descartan; no se registra nada en la base de datos, así que el ranking
  no se distorsiona). Al cambiar la dificultad, el selector se repuebla
  con las frases de ese nivel y vuelve a «Aleatoria».

Ayuda visual de la seña (botón «Ayuda»):
  El antiguo botón «Saltar letra (+1 error)» desapareció: saltar una letra
  sin formarla contradecía el propósito didáctico del módulo. En su lugar,
  el botón «Ayuda» abre una pequeña ventana flotante y NO bloqueante
  (gui/ayuda_sena.py) con el GIF animado de la seña que debe formarse
  ahora (datos/gifs/<LETRA>.gif) y su descripción didáctica. La ventana
  no roba el foco —el modo teclado sigue funcionando—, se posiciona sobre
  el panel de controles para no tapar la cámara y se cierra sola, con Esc
  o con su botón.
  Además, si el usuario acumula MÁS DE 5 ERRORES formando la MISMA letra
  (seña que no logra), el módulo le sugiere la ayuda automáticamente
  abriendo esa misma ventana una única vez por letra, para asistirlo sin
  interrumpir la partida. El botón «Ayuda» sigue disponible siempre.

Celebración al completar una frase:
  Al deletrear la última letra ya no aparece un messagebox.showinfo
  estándar: se muestra una tarjeta de felicitación flotante y animada
  (gui/celebracion.py) con confeti, estadísticas de la ronda, un mensaje
  de ánimo y una banda dorada de «¡Nuevo récord!» cuando corresponde.
  Es un cambio puramente estético: la evaluación del récord, el registro
  del puntaje en la base de datos y el reinicio de la interfaz funcionan
  exactamente igual que antes. La tarjeta no bloquea la aplicación y se
  cierra sola a los 12 segundos (o antes, con el botón, Esc o un clic).

Correcciones respecto a la versión anterior:
  1) El panel de cámara NUNCA mostraba el video: _mostrar_video() consultaba
     'winfo_ismapped()' con la condición invertida, de modo que el marcador
     "Cámara apagada" jamás se ocultaba y la imagen se pintaba en una
     etiqueta que permanecía oculta. Ahora el intercambio marcador/video se
     hace con winfo_manager(), que es determinista.
  2) Si el reconocedor o el detector de manos falla de forma permanente, se
     desactiva el modo cámara con un mensaje claro en la barra de estado
     (antes solo se dibujaba un aviso sobre un video que nunca se veía).
  3) Se informa en pantalla de que la cámara está activa y de cuándo no se
     detecta ninguna mano (antes el estado quedaba congelado en
     "Activando la cámara…").
  4) El panel derecho desbordaba el área visible (~680 px de contenido en
     ~600 px disponibles): «Nueva frase» y los demás botones quedaban
     desplazados bajo el borde inferior y no podían pulsarse. Ahora la
     barra de acciones se empaqueta PRIMERO y desde abajo (side=BOTTOM),
     de modo que no puede ser empujada fuera de la pantalla por el
     crecimiento del resto del contenido; «Ayuda» y «Rendirse»
     comparten una fila de dos columnas y el bloque se compactó: todo
     cabe con margen incluso con frases largas y la pista visible.
"""

import time
import tkinter as tk
from tkinter import messagebox, ttk

import cv2
from PIL import Image, ImageTk

from gui.ayuda_sena import VentanaAyudaSena
from gui.celebracion import VentanaCelebracion
from utilidades.constantes import COLORES, NIVELES_DIFICULTAD, CARACTERES_VALIDOS
from utilidades.texto_cv import poner_texto

ANCHO_VIDEO = 480
ALTO_VIDEO = 360
TIEMPO_CONFIRMACION = 1.0   # segundos que debe mantenerse la seña
UMBRAL_CONFIANZA = 0.45
# Errores con la MISMA letra a partir de los cuales se sugiere la ayuda:
# el aviso aparece al superarlo (con el 6º error), una sola vez por letra.
ERRORES_PARA_AYUDA = 5


class PantallaJuego:
    """Juego de formación de frases con dactilología LSV."""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app

        self.frase_actual = None
        self.indice_letra = 0
        self.letras_detectadas = []
        self.juego_activo = False
        self.inicio_tiempo = None
        self.errores = 0
        self.errores_letra = 0        # errores con la letra objetivo actual
        self._ayuda_sugerida = False  # ¿ya se abrió la ayuda automática?

        self.usar_camara = True
        self.var_usar_camara = tk.BooleanVar(value=True)

        self.letra_sostenida = None
        self.inicio_sostenimiento = None
        self.letra_confirmada = False   # MED-1: bloquea re-confirmar la misma seña
        self.id_bucle = None
        self.id_temporizador = None
        self._error_reconocimiento_mostrado = False
        self._camara_anunciada = False
        self._frases_por_texto = {}   # texto -> fila de la BD (nivel vigente)
        self.celebracion_activa = None   # tarjeta de felicitación (estética)
        self.ventana_ayuda = None        # ventana del GIF de la seña (ayuda)

        self._construir_ui()
        self._mostrar_marcador("Cámara apagada",
                               "Pulsa «Nueva frase» para comenzar")
        # El teclado se escucha en la ventana principal (el foco no siempre
        # está en el marco de la pantalla)
        self.app.root.bind("<Key>", self._al_pulsar_tecla)

    # ==================================================================
    # Interfaz
    # ==================================================================
    def _construir_ui(self):
        tk.Label(self.parent, text="Aprender frases: ¡Forma la frase!",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 26, "bold"), anchor="w").pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.parent,
            text="Deletrea con la LSV cada letra de la frase. "
                 "Mantén la seña un segundo para confirmarla.",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 12), anchor="w").pack(fill=tk.X, pady=(0, 10))

        contenido = tk.Frame(self.parent, bg=COLORES["claro"])
        contenido.pack(fill=tk.BOTH, expand=True)

        self._construir_panel_camara(contenido)
        self._construir_panel_juego(contenido)

    def _construir_panel_camara(self, parent):
        marco = tk.Frame(parent, bg=COLORES["blanco"],
                         highlightbackground=COLORES["borde"], highlightthickness=1)
        marco.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 15))

        # Imagen de video (se empaqueta cuando hay fotogramas)
        self.etiqueta_camara = tk.Label(marco, bg=COLORES["oscuro"])

        # Marcador de "cámara apagada"
        self.marco_marcador = tk.Frame(marco, bg=COLORES["oscuro"])
        self.texto_marcador_1 = tk.Label(self.marco_marcador, text="Cámara apagada",
            bg=COLORES["oscuro"], fg="#8FA3C0", font=("Segoe UI", 16, "bold"))
        self.texto_marcador_1.pack(pady=(150, 5))
        self.texto_marcador_2 = tk.Label(self.marco_marcador, text="",
            bg=COLORES["oscuro"], fg="#8FA3C0", font=("Segoe UI", 10))
        self.texto_marcador_2.pack()
        self.marco_marcador.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        barra = tk.Frame(marco, bg=COLORES["blanco"])
        barra.pack(fill=tk.X, padx=10, pady=(0, 5))
        tk.Checkbutton(barra, text="Usar cámara", variable=self.var_usar_camara,
            bg=COLORES["blanco"], fg=COLORES["texto_oscuro"], font=("Segoe UI", 10),
            activebackground=COLORES["blanco"], cursor="hand2",
            command=self._alternar_camara).pack(side=tk.LEFT)
        tk.Label(barra, text="(o escribe con el teclado: A–Z y Ñ)",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 9)).pack(side=tk.RIGHT)

        # Estado de la cámara: SIEMPRE visible (retroalimentación)
        self.etiqueta_estado = tk.Label(marco,
            text="Cámara: apagada · Pulsa «Nueva frase» para comenzar",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 10))
        self.etiqueta_estado.pack(pady=(0, 10))

    def _construir_panel_juego(self, parent):
        panel = tk.Frame(parent, bg=COLORES["blanco"],
                         highlightbackground=COLORES["borde"], highlightthickness=1,
                         width=380)
        panel.pack(side=tk.RIGHT, fill=tk.Y)
        panel.pack_propagate(False)

        # ------------------------------------------------------------------
        # Barra de acciones, FIJADA al fondo del panel: se empaqueta antes
        # que el resto y desde abajo (side=BOTTOM), de modo que «Nueva
        # frase» y compañía nunca pueden quedar desplazadas fuera del área
        # visible aunque crezca el resto del contenido. Además «Ayuda»
        # y «Rendirse» comparten una fila de dos columnas.
        # ------------------------------------------------------------------
        botones = tk.Frame(panel, bg=COLORES["blanco"])
        botones.pack(side=tk.BOTTOM, fill=tk.X, padx=15, pady=(8, 12))
        self.boton_nueva = tk.Button(botones, text="Nueva frase",
            bg=COLORES["primario"], fg=COLORES["blanco"],
            font=("Segoe UI", 11, "bold"), bd=0, padx=20, pady=9, cursor="hand2",
            command=self._nueva_frase)
        self.boton_nueva.pack(fill=tk.X)
        fila_botones = tk.Frame(botones, bg=COLORES["blanco"])
        fila_botones.pack(fill=tk.X, pady=(5, 0))
        self.boton_ayuda = tk.Button(fila_botones, text="Ayuda (ver la seña)",
            bg=COLORES["acento"], fg=COLORES["blanco"], font=("Segoe UI", 10),
            bd=0, padx=6, pady=8, cursor="hand2", state="disabled",
            command=self._mostrar_ayuda)
        self.boton_ayuda.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.boton_rendirse = tk.Button(fila_botones, text="Rendirse",
            bg=COLORES["peligro"], fg=COLORES["blanco"], font=("Segoe UI", 10),
            bd=0, padx=6, pady=8, cursor="hand2", state="disabled",
            command=self._rendirse)
        self.boton_rendirse.pack(side=tk.RIGHT, fill=tk.X, expand=True)

        # Acceso directo al ranking del módulo (siempre disponible)
        tk.Frame(botones, bg=COLORES["borde"], height=1
                 ).pack(fill=tk.X, pady=(8, 8))
        self.boton_ranking = tk.Button(botones, text="Ver ranking",
            bg=COLORES["primario_oscuro"], fg=COLORES["blanco"],
            font=("Segoe UI", 10, "bold"), bd=0, padx=15, pady=8,
            cursor="hand2", command=self._ver_ranking)
        self.boton_ranking.pack(fill=tk.X)
        tk.Label(botones,
            text="Ordenado por mejor tiempo y menos errores.",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 8), anchor="center").pack(fill=tk.X, pady=(3, 0))

        # Dificultad
        marco_dif = tk.Frame(panel, bg=COLORES["blanco"])
        marco_dif.pack(fill=tk.X, padx=15, pady=(12, 4))
        tk.Label(marco_dif, text="Dificultad:", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 12, "bold")
                 ).pack(anchor="w", pady=(0, 5))

        self.var_dificultad = tk.StringVar(value=NIVELES_DIFICULTAD[0])
        colores_nivel = {"Fácil": COLORES["exito"],
                         "Normal": COLORES["acento"],
                         "Difícil": COLORES["peligro"]}
        fila = tk.Frame(marco_dif, bg=COLORES["blanco"])
        fila.pack(fill=tk.X)
        for nivel in NIVELES_DIFICULTAD:
            tk.Radiobutton(fila, text=nivel, variable=self.var_dificultad,
                value=nivel, bg=COLORES["blanco"], fg=colores_nivel[nivel],
                font=("Segoe UI", 10, "bold"), selectcolor=COLORES["claro"],
                activebackground=COLORES["blanco"], cursor="hand2",
                command=self._al_cambiar_dificultad
                ).pack(side=tk.LEFT, padx=5)

        # Selección de una frase concreta (opcional): por defecto el sorteo
        # es aleatorio; aquí el usuario puede exigir una frase específica
        # que aún no haya practicado.
        tk.Label(marco_dif, text="Elegir frase concreta (opcional):",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 9, "bold"), anchor="w"
                 ).pack(fill=tk.X, pady=(6, 0))
        self.combo_frase = ttk.Combobox(marco_dif, state="readonly",
                                        font=("Segoe UI", 10))
        self.combo_frase.pack(fill=tk.X, pady=(2, 0))
        self.combo_frase.bind("<<ComboboxSelected>>", self._al_elegir_frase)
        self._refrescar_frases_disponibles()

        tk.Frame(panel, bg=COLORES["borde"], height=1).pack(fill=tk.X, padx=15, pady=8)

        # Frase y progreso
        marco_frase = tk.Frame(panel, bg=COLORES["blanco"])
        marco_frase.pack(fill=tk.X, padx=15)
        tk.Label(marco_frase, text="Frase actual:", bg=COLORES["blanco"],
                 fg=COLORES["texto_claro"], font=("Segoe UI", 10)).pack(anchor="w")
        self.etiqueta_frase = tk.Label(marco_frase,
            text="Pulsa «Nueva frase» para comenzar",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 12, "bold"), wraplength=330,
            justify="center", padx=10, pady=8)
        self.etiqueta_frase.pack(fill=tk.X, pady=(5, 0))

        tk.Label(marco_frase, text="Tu progreso:", bg=COLORES["blanco"],
                 fg=COLORES["texto_claro"], font=("Segoe UI", 10)
                 ).pack(anchor="w", pady=(8, 4))
        self.etiqueta_progreso = tk.Label(marco_frase, text="— — —",
            bg=COLORES["claro"], fg=COLORES["primario"],
            font=("Segoe UI", 14, "bold"), padx=10, pady=8)
        self.etiqueta_progreso.pack(fill=tk.X)

        self.etiqueta_pista = tk.Label(marco_frase, text="", bg=COLORES["blanco"],
            fg=COLORES["acento"], font=("Segoe UI", 10, "italic"),
            wraplength=330, justify="left")
        self.etiqueta_pista.pack(anchor="w", pady=(5, 0))

        # Letra actual
        marco_letra = tk.Frame(panel, bg=COLORES["blanco"])
        marco_letra.pack(fill=tk.X, padx=15, pady=8)
        tk.Label(marco_letra, text="Deletrea esta letra:", bg=COLORES["blanco"],
                 fg=COLORES["texto_claro"], font=("Segoe UI", 10)).pack(anchor="w")
        self.etiqueta_letra = tk.Label(marco_letra, text="—", bg=COLORES["blanco"],
            fg=COLORES["primario"], font=("Segoe UI", 30, "bold"))
        self.etiqueta_letra.pack(pady=4)
        self.etiqueta_resultado = tk.Label(marco_letra,
            text="Sin detecciones todavía", bg=COLORES["blanco"],
            fg=COLORES["texto_claro"], font=("Segoe UI", 10))
        self.etiqueta_resultado.pack()

        tk.Frame(panel, bg=COLORES["borde"], height=1).pack(fill=tk.X, padx=15, pady=8)

        # Tiempo y errores
        estadisticas = tk.Frame(panel, bg=COLORES["blanco"])
        estadisticas.pack(fill=tk.X, padx=15, pady=4)
        self.etiqueta_tiempo = tk.Label(estadisticas, text="Tiempo: 00:00",
            bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 12, "bold"))
        self.etiqueta_tiempo.pack(side=tk.LEFT)
        self.etiqueta_errores = tk.Label(estadisticas, text="Errores: 0",
            bg=COLORES["blanco"], fg=COLORES["peligro"], font=("Segoe UI", 12))
        self.etiqueta_errores.pack(side=tk.RIGHT)

    # ==================================================================
    # Control de la partida
    # ==================================================================
    def _nueva_frase(self):
        """Toma la frase elegida en el selector (si la hay) o sortea una."""
        dificultad = self.var_dificultad.get()
        frase = self._frase_elegida()
        if frase is None:
            frase = self.app.db.obtener_frase_aleatoria(dificultad)
        if frase is None:
            messagebox.showinfo("Sin frases",
                f"No hay frases disponibles para el nivel «{dificultad}».\n"
                "Puedes agregar más desde el panel de administración.")
            return
        self._iniciar_ronda(frase)

    def _iniciar_ronda(self, frase):
        """Pone en marcha una ronda con la frase indicada.

        La usa «Nueva frase» (frase sorteada o elegida en el selector) y
        también el selector al cambiar de frase en plena partida: el
        progreso y los errores de la ronda anterior se descartan sin
        registrar nada en la base de datos.
        """
        self.frase_actual = frase
        self.indice_letra = 0
        self.letras_detectadas = []
        self.errores = 0
        self.errores_letra = 0        # contador de ayuda: nueva ronda
        self._ayuda_sugerida = False
        self.juego_activo = True
        self.inicio_tiempo = time.time()
        self.letra_sostenida = None
        self.inicio_sostenimiento = None
        self._camara_anunciada = False
        self._error_reconocimiento_mostrado = False

        self.etiqueta_frase.config(text=frase["texto"])
        self.etiqueta_pista.config(text=f"Pista: {frase.get('pista') or '—'}")
        self.etiqueta_errores.config(text="Errores: 0")
        self.etiqueta_resultado.config(text="Muestra tu mano ante la cámara",
                                       fg=COLORES["texto_claro"])
        self._actualizar_progreso()
        self._actualizar_letra()
        self._cerrar_ayuda()          # ayuda de la ronda anterior, fuera
        self.boton_ayuda.config(state="normal")
        self.boton_rendirse.config(state="normal")

        if self.usar_camara:
            self._iniciar_camara()
        else:
            self._actualizar_estado(
                "Modo teclado: escribe las letras (A–Z, Ñ)", COLORES["exito"])

        self._iniciar_temporizador()

    def _refrescar_frases_disponibles(self):
        """Puebla el selector con las frases del nivel vigente.

        Se llama al construir la pantalla y al cambiar la dificultad; en
        ambos casos la selección vuelve a «Aleatoria» porque la lista de
        frases disponibles cambió. Los textos repetidos se muestran una
        sola vez (gana la primera aparición).
        """
        try:
            frases = self.app.db.obtener_frases_por_dificultad(
                self.var_dificultad.get())
        except Exception:
            frases = []
        self._frases_por_texto = {}
        textos = []
        for frase in frases:
            if frase["texto"] not in self._frases_por_texto:
                self._frases_por_texto[frase["texto"]] = frase
                textos.append(frase["texto"])
        self.combo_frase["values"] = tuple(["Aleatoria"] + textos)
        self.combo_frase.set("Aleatoria")

    def _al_cambiar_dificultad(self):
        """La dificultad cambió: el selector se repuebla y se reinicia."""
        self._refrescar_frases_disponibles()

    def _frase_elegida(self):
        """Frase fijada en el selector (del nivel vigente) o None.

        Devuelve None con «Aleatoria» o si la elección ya no corresponde
        al nivel actual (doble seguridad: el selector también se repuebla
        al cambiar la dificultad).
        """
        frase = self._frases_por_texto.get(self.combo_frase.get())
        if frase is not None and frase["dificultad"] == self.var_dificultad.get():
            return frase
        return None

    def _al_elegir_frase(self, evento=None):
        """Responde a la elección del selector de frase concreta.

        En reposo, solo anuncia que la frase se usará al pulsar «Nueva
        frase»; con la partida activa y una frase distinta, cambia el
        objetivo al instante reiniciando la ronda (sin penalización en la
        base de datos: las rondas sin completar no generan registro).
        """
        frase = self._frase_elegida()
        if frase is None:
            return
        if self.juego_activo:
            if self.frase_actual is None or frase["id"] != self.frase_actual["id"]:
                self._iniciar_ronda(frase)
                self.etiqueta_resultado.config(
                    text=f"Frase elegida: {frase['texto']}",
                    fg=COLORES["texto_claro"])
        else:
            self.etiqueta_resultado.config(
                text=f"Se practicará «{frase['texto']}» al pulsar «Nueva frase»",
                fg=COLORES["texto_claro"])

    def _iniciar_camara(self):
        self.usar_camara = True
        self.var_usar_camara.set(True)
        self.app.camara.iniciar()
        self._camara_anunciada = False
        self._actualizar_estado("Activando la cámara…", COLORES["acento"])
        if self.id_bucle is None:
            self.id_bucle = self.parent.after(40, self._bucle_interfaz)

    # ==================================================================
    # Bucle principal (SIEMPRE en el hilo de la interfaz)
    # ==================================================================
    def _bucle_interfaz(self):
        self.id_bucle = None
        if not self.juego_activo or not self.usar_camara:
            return

        camara = self.app.camara
        if camara.abriendo:
            self._actualizar_estado("Activando la cámara, espera un momento…",
                                    COLORES["acento"])
        elif not camara.disponible:
            self._deshabilitar_camara(
                camara.error or "No se pudo acceder a la cámara.")
            return
        else:
            fotograma = camara.obtener_fotograma()
            if fotograma is None:
                if not self._camara_anunciada:
                    self._actualizar_estado("Recibiendo imagen de la cámara…",
                                            COLORES["texto_claro"])
            else:
                if not self._camara_anunciada:
                    self._camara_anunciada = True
                    self._actualizar_estado(
                        "Cámara: activa · Muestra tu mano y mantén la seña 1 segundo",
                        COLORES["exito"])
                self._procesar_fotograma(fotograma)

        if self.juego_activo and self.usar_camara:
            self.id_bucle = self.parent.after(40, self._bucle_interfaz)

    def _procesar_fotograma(self, fotograma):
        ahora = time.time()
        objetivo = self._letra_objetivo()
        reconocedor = self.app.reconocedor

        # --- Reconocedor ausente (cargando o con error permanente) ---
        if reconocedor is None:
            if self.app.cargando_reconocedor:
                fotograma = self._dibujar_aviso(fotograma,
                                                "Preparando el reconocedor...")
                self._mostrar_video(fotograma)
                return
            self._pasar_a_modo_teclado(
                "Reconocedor no disponible",
                "Sigue jugando con el teclado (A–Z, Ñ)",
                "El reconocedor no está disponible "
                f"({self.app.error_reconocedor or 'error desconocido'}). "
                "Puedes seguir jugando con el teclado.")
            return

        # --- Reconocimiento del fotograma ---
        letra, confianza = None, 0.0
        try:
            fotograma, letra, confianza, _ = reconocedor.predecir_fotograma(fotograma)
        except Exception as e:
            if not self._error_reconocimiento_mostrado:
                print(f"Error de reconocimiento: {e}")
                self._error_reconocimiento_mostrado = True
            self._pasar_a_modo_teclado(
                "Reconocedor no disponible",
                "Sigue jugando con el teclado (A–Z, Ñ)",
                f"Error del reconocedor: {e}  "
                "Puedes seguir jugando con el teclado.")
            return

        if objetivo is not None:
            # poner_texto: cv2.putText no dibuja la Ñ del alfabeto LSV
            poner_texto(fotograma, f"Meta: {objetivo}",
                        (fotograma.shape[1] - 150, 30),
                        escala=0.8, color=(255, 255, 255), grosor=2)

        # --- Sin mano detectada ---
        if letra is None:
            self.etiqueta_resultado.config(text="No se detecta ninguna mano",
                                           fg=COLORES["texto_claro"])
            self.letra_sostenida = None
            self.inicio_sostenimiento = None
            self.letra_confirmada = False
            self._mostrar_video(fotograma)
            return

        # --- Mano detectada pero con poca confianza ---
        if confianza < UMBRAL_CONFIANZA:
            self.etiqueta_resultado.config(
                text=f"Mano detectada, pero con poca confianza ({letra})",
                fg=COLORES["texto_claro"])
            self.letra_sostenida = None
            self.inicio_sostenimiento = None
            self.letra_confirmada = False
            self._mostrar_video(fotograma)
            return

        # --- Letra detectada con confianza suficiente ---
        color = (0, 200, 0) if letra == objetivo else (0, 165, 255)
        poner_texto(fotograma, f"Detectado: {letra} ({confianza:.0%})",
                    (10, 30), escala=0.8, color=color, grosor=2)

        if letra == self.letra_sostenida:
            if self.letra_confirmada:
                # MED-1: la seña ya se registró. Para repetir la misma letra
                # hay que bajar la mano o hacer otra seña; antes, mantener la
                # mano quieta re-disparaba _procesar_letra_detectada cada
                # TIEMPO_CONFIRMACION e inflaba los errores de la ronda.
                pass
            elif self.inicio_sostenimiento is None:
                self.inicio_sostenimiento = ahora
            else:
                transcurrido = ahora - self.inicio_sostenimiento
                if transcurrido >= TIEMPO_CONFIRMACION:
                    self.inicio_sostenimiento = None
                    self.letra_confirmada = True
                    self._procesar_letra_detectada(letra)
                else:
                    self._dibujar_barra(fotograma,
                                        transcurrido / TIEMPO_CONFIRMACION,
                                        color)
        else:
            # Letra nueva (o mano recuperada): se desbloquea la confirmación.
            self.letra_sostenida = letra
            self.letra_confirmada = False
            self.inicio_sostenimiento = ahora
            self._dibujar_barra(fotograma, 0.05, color)

        # La partida pudo terminar dentro de _procesar_letra_detectada
        # (no sobrescribir el marcador con un fotograma viejo)
        if not self.juego_activo:
            return

        self._mostrar_video(fotograma)

    # ==================================================================
    # Reglas del módulo
    # ==================================================================
    def _letra_objetivo(self):
        """Letra que debe deletrearse ahora (salta espacios automáticamente)."""
        if not self.frase_actual or not self.juego_activo:
            return None
        texto = self.frase_actual["texto"]
        while self.indice_letra < len(texto):
            car = texto[self.indice_letra]
            if car == " ":
                self.letras_detectadas.append(" ")
                self.indice_letra += 1
                self._actualizar_progreso()
                continue
            return car
        return None

    def _procesar_letra_detectada(self, letra):
        if not self.juego_activo:
            return
        objetivo = self._letra_objetivo()
        if objetivo is None:
            return

        if letra == objetivo:
            self.letras_detectadas.append(letra)
            self.indice_letra += 1
            self.errores_letra = 0        # letra nueva: contador de ayuda
            self._ayuda_sugerida = False  # …y el aviso vuelve a poder salir
            self._actualizar_progreso()
            if self.indice_letra >= len(self.frase_actual["texto"]):
                self._partida_ganada()
            else:
                self._actualizar_letra()
                self.etiqueta_resultado.config(text=f"¡Correcto! {letra}",
                                               fg=COLORES["exito"])
        else:
            self.errores += 1
            self.errores_letra += 1
            self.etiqueta_errores.config(text=f"Errores: {self.errores}")
            self.etiqueta_resultado.config(
                text=f"Esa era {letra}, necesitas {objetivo}",
                fg=COLORES["peligro"])
            # Aviso de ayuda: MÁS DE ERRORES_PARA_AYUDA errores formando
            # la MISMA letra. Se sugiere una sola vez por letra (el botón
            # «Ayuda» queda siempre disponible) para no interrumpir.
            if (self.errores_letra > ERRORES_PARA_AYUDA
                    and not self._ayuda_sugerida):
                self._ayuda_sugerida = True
                self._mostrar_ayuda(sugerida=True)
                self.etiqueta_resultado.config(
                    text=f"¿Atascado con la {objetivo}? "
                         "Mira la seña en la ventana de ayuda",
                    fg=COLORES["acento"])

    def _mostrar_ayuda(self, sugerida=False):
        """Abre la ventana flotante con el GIF de la seña de la letra actual.

        La usa el botón «Ayuda» (sugerida=False) y el aviso automático
        que aparece al acumular más de 5 errores con la misma letra
        (sugerida=True, con un título motivacional). La ventana no
        bloquea la aplicación ni roba el foco: la ronda sigue su curso y
        el modo teclado (A–Z, Ñ) sigue funcionando con la ayuda abierta.
        """
        objetivo = self._letra_objetivo()
        if not objetivo:
            return
        self._cerrar_ayuda()   # como máximo una ventana de ayuda a la vez
        self.ventana_ayuda = VentanaAyudaSena(self.app.root, objetivo,
                                              sugerida=sugerida)

    def _cerrar_ayuda(self):
        """Cierra la ventana de ayuda si estaba abierta."""
        if self.ventana_ayuda is not None:
            try:
                self.ventana_ayuda.cerrar()
            except Exception:
                pass
            self.ventana_ayuda = None

    def _ver_ranking(self):
        """Abre la pantalla «Ranking».

        El ciclo de vida de la aplicación ejecuta cleanup() de esta
        pantalla antes de cambiar, así que la cámara y los temporizadores
        quedan liberados aunque la partida esté en curso.
        """
        self.app.mostrar_pantalla("ranking")

    def _partida_ganada(self):
        self.juego_activo = False
        transcurrido = int(time.time() - self.inicio_tiempo)
        dificultad = self.frase_actual["dificultad"]
        jugador = getattr(self.app, "nombre_usuario", "") or "Anónimo"

        # El récord se evalúa ANTES de insertar el puntaje de esta partida
        try:
            nuevo_record = self.app.db.es_nuevo_record(
                dificultad, transcurrido, self.errores)
        except Exception:
            nuevo_record = False
        try:
            self.app.db.guardar_puntaje(self.frase_actual["id"],
                self.frase_actual["texto"], dificultad,
                True, transcurrido, self.errores, jugador)
        except Exception:
            pass

        self.etiqueta_resultado.config(text="✨ ¡Frase completada! ✨",
                                       fg=COLORES["exito"])

        # Celebración visual (puramente estética). Sustituye a los dos
        # messagebox.showinfo de la versión anterior: la evaluación del
        # récord, el registro del puntaje y el reinicio no cambiaron.
        self.celebracion_activa = VentanaCelebracion(self.app.root, {
            "frase": self.frase_actual["texto"],
            "tiempo": transcurrido,
            "errores": self.errores,
            "dificultad": dificultad,
            "jugador": jugador,
            "nuevo_record": nuevo_record,
        })
        self._reiniciar_interfaz()

    def _rendirse(self):
        if not self.juego_activo:
            return
        self.juego_activo = False
        try:
            transcurrido = int(time.time() - self.inicio_tiempo)
            jugador = getattr(self.app, "nombre_usuario", "") or "Anónimo"
            self.app.db.guardar_puntaje(self.frase_actual["id"],
                self.frase_actual["texto"], self.frase_actual["dificultad"],
                False, transcurrido, self.errores, jugador)
        except Exception:
            pass
        self._reiniciar_interfaz()

    def _reiniciar_interfaz(self):
        self.juego_activo = False
        self._detener_bucle()
        self._detener_temporizador()
        self.frase_actual = None
        self._camara_anunciada = False
        self._error_reconocimiento_mostrado = False
        self.etiqueta_frase.config(text="Pulsa «Nueva frase» para comenzar")
        self.etiqueta_progreso.config(text="— — —")
        self.etiqueta_letra.config(text="—")
        self.etiqueta_pista.config(text="")
        self.etiqueta_resultado.config(text="Sin detecciones todavía",
                                       fg=COLORES["texto_claro"])
        self.etiqueta_tiempo.config(text="Tiempo: 00:00")
        self.etiqueta_errores.config(text="Errores: 0")
        self.errores_letra = 0
        self._ayuda_sugerida = False
        self._cerrar_ayuda()
        self.boton_ayuda.config(state="disabled")
        self.boton_rendirse.config(state="disabled")
        self.app.camara.detener()
        self._mostrar_marcador("Cámara apagada",
                               "Pulsa «Nueva frase» para comenzar")
        self._actualizar_estado(
            "Cámara: apagada · Pulsa «Nueva frase» para comenzar",
            COLORES["texto_claro"])

    # ==================================================================
    # Cámara y modo teclado
    # ==================================================================
    def _pasar_a_modo_teclado(self, titulo, detalle, mensaje_estado):
        """La cámara o el reconocimiento no está disponible: modo teclado."""
        self.usar_camara = False
        self.var_usar_camara.set(False)
        self._detener_bucle()
        self.app.camara.detener()
        self._mostrar_marcador(titulo, detalle)
        self._actualizar_estado(mensaje_estado, COLORES["peligro"])
        self.etiqueta_resultado.config(
            text="Reconocimiento con cámara no disponible · modo teclado",
            fg=COLORES["peligro"])

    def _deshabilitar_camara(self, mensaje):
        """La cámara falló: se informa claramente y se pasa a modo teclado."""
        self._pasar_a_modo_teclado(
            "Cámara no disponible",
            "Sigue jugando con el teclado (A–Z, Ñ)",
            f"{mensaje} Puedes seguir jugando con el teclado.")

    def _alternar_camara(self):
        self.usar_camara = self.var_usar_camara.get()
        if self.usar_camara:
            if self.juego_activo:
                self._iniciar_camara()
        else:
            self._detener_bucle()
            self.app.camara.detener()
            self._mostrar_marcador("Cámara apagada",
                                   "Modo teclado: escribe las letras (A–Z, Ñ)")
            self._actualizar_estado(
                "Modo teclado: escribe las letras (A–Z, Ñ)", COLORES["exito"])

    def _al_pulsar_tecla(self, evento):
        if not self.juego_activo:
            return
        car = evento.char.upper()
        if len(car) == 1 and car != " " and car in CARACTERES_VALIDOS:
            self._procesar_letra_detectada(car)
            self.etiqueta_resultado.config(text=f"Tecla: {car}",
                                           fg=COLORES["exito"])

    # ==================================================================
    # Actualización de la interfaz
    # ==================================================================
    def _actualizar_estado(self, texto, color):
        self.etiqueta_estado.config(text=texto, fg=color)

    def _actualizar_progreso(self):
        if not self.frase_actual:
            return
        texto = self.frase_actual["texto"]
        progreso = ""
        for i, car in enumerate(texto):
            if i < len(self.letras_detectadas):
                progreso += self.letras_detectadas[i]
            elif car == " ":
                progreso += " "
            else:
                progreso += "_"
        self.etiqueta_progreso.config(text=progreso)

    def _actualizar_letra(self):
        objetivo = self._letra_objetivo()
        if objetivo:
            self.etiqueta_letra.config(text=objetivo)

    def _mostrar_video(self, fotograma):
        """Muestra el video, ocultando el marcador si aún está visible.

        El intercambio se hace con winfo_manager() (determinista), no con
        winfo_ismapped() (depende del momento del dibujado), que era la
        causa de que el marcador "Cámara apagada" nunca desapareciera.
        Nota: winfo_manager() devuelve "" (cadena vacía) cuando el widget
        no está gestionado, nunca None; comparar con None era siempre
        verdadero y el pack_forget() se ejecutaba en cada fotograma.
        """
        if self.marco_marcador.winfo_manager() != "":
            self.marco_marcador.pack_forget()
        if self.etiqueta_camara.winfo_manager() != "pack":
            self.etiqueta_camara.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        imagen = Image.fromarray(cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB))
        imagen = imagen.resize((ANCHO_VIDEO, ALTO_VIDEO), Image.LANCZOS)
        foto = ImageTk.PhotoImage(imagen)
        self.etiqueta_camara.config(image=foto)
        self.etiqueta_camara.image = foto  # evita que el recolector la borre

    def _mostrar_marcador(self, texto1, texto2=""):
        """Muestra el marcador, ocultando el video si estaba visible."""
        if self.etiqueta_camara.winfo_manager() != "":
            self.etiqueta_camara.pack_forget()
            self.etiqueta_camara.config(image="")
            self.etiqueta_camara.image = None
        self.texto_marcador_1.config(text=texto1)
        self.texto_marcador_2.config(text=texto2)
        if self.marco_marcador.winfo_manager() != "pack":
            self.marco_marcador.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

    @staticmethod
    def _dibujar_aviso(fotograma, texto):
        capa = fotograma.copy()
        h, w = fotograma.shape[:2]
        cv2.rectangle(capa, (0, h // 2 - 30), (w, h // 2 + 30), (30, 30, 30), -1)
        cv2.addWeighted(capa, 0.6, fotograma, 0.4, 0, fotograma)
        cv2.putText(fotograma, texto, (15, h // 2 + 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        return fotograma

    @staticmethod
    def _dibujar_barra(fotograma, fraccion, color):
        """Barra de progreso del tiempo de sostenimiento de la seña."""
        h, w = fotograma.shape[:2]
        x2 = 10 + int((w - 20) * max(0.0, min(1.0, fraccion)))
        cv2.rectangle(fotograma, (10, h - 22), (x2, h - 10), color, -1)
        cv2.rectangle(fotograma, (10, h - 22), (w - 10, h - 10), (255, 255, 255), 1)

    # ==================================================================
    # Temporizador
    # ==================================================================
    def _iniciar_temporizador(self):
        self._detener_temporizador()
        self._tic_temporizador()

    def _tic_temporizador(self):
        if self.juego_activo and self.inicio_tiempo:
            transcurrido = int(time.time() - self.inicio_tiempo)
            self.etiqueta_tiempo.config(
                text=f"Tiempo: {transcurrido // 60:02d}:{transcurrido % 60:02d}")
            self.id_temporizador = self.parent.after(1000, self._tic_temporizador)

    # ==================================================================
    # Limpieza
    # ==================================================================
    def _detener_bucle(self):
        if self.id_bucle is not None:
            try:
                self.parent.after_cancel(self.id_bucle)
            except Exception:
                pass
            self.id_bucle = None

    def _detener_temporizador(self):
        if self.id_temporizador is not None:
            try:
                self.parent.after_cancel(self.id_temporizador)
            except Exception:
                pass
            self.id_temporizador = None

    def cleanup(self):
        """Se llama al salir de la pantalla."""
        self.juego_activo = False
        self._detener_bucle()
        self._detener_temporizador()
        # Si la tarjeta de celebración sigue abierta, se cierra con la pantalla
        if self.celebracion_activa is not None:
            try:
                self.celebracion_activa.cerrar()
            except Exception:
                pass
            self.celebracion_activa = None
        # La ventana de ayuda también se cierra con la pantalla
        self._cerrar_ayuda()
        try:
            self.app.root.unbind("<Key>")
        except Exception:
            pass
        self.app.camara.detener()