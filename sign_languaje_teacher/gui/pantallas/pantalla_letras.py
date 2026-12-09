# -*- coding: utf-8 -*-
"""
Pantalla «Aprender letras»: práctica de la formación correcta de cada letra
del alfabeto dactilológico de la LSV, una por una.

Funciona de forma similar a «Aprender frases» (pantalla_juego.py), pero:
  - en lugar de frases, se muestra UNA letra del alfabeto (27, incluida la Ñ),
    sorteada al azar, con su descripción didáctica como pista;
  - como ayuda visual adicional se anima el GIF de la letra
    (datos/gifs/<LETRA>.gif), si el archivo existe;
  - la práctica no tiene límite de tiempo ni niveles de dificultad;
  - se cuentan en pantalla los aciertos y los errores de la sesión;
  - el usuario puede detener la práctica en cualquier momento con
    «Terminar práctica», que presenta un resumen de la sesión.

Selección de letra concreta:
  Además del sorteo aleatorio, el selector «Elegir letra concreta» permite
  practicar una letra ESPECÍFICA (por ejemplo, una que aún no haya salido
  en el azar). La elección se respeta al comenzar la práctica, al pulsar
  «Nueva letra» y al cambiarla durante la sesión; el avance automático tras
  un acierto sigue siendo aleatorio para no encasillarse en una sola seña.
"""

import random
import time
import tkinter as tk
from tkinter import messagebox, ttk

import cv2
from PIL import Image, ImageTk

from utilidades.constantes import ALFABETO_LSV, COLORES
from utilidades.reproductor_gif import ReproductorGif, ruta_gif_letra
from utilidades.texto_cv import poner_texto
from reconocimiento.poses_lsv import DESCRIPCIONES_LETRAS

ANCHO_VIDEO = 480
ALTO_VIDEO = 360
TIEMPO_CONFIRMACION = 1.0   # segundos que debe mantenerse la seña
UMBRAL_CONFIANZA = 0.45

# Tamaño del GIF de referencia (misma proporción 300x330 del tutorial)
TAM_GIF = (140, 154)


class PantallaLetras:
    """Práctica de letras individuales del alfabeto dactilológico LSV."""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app

        self.letra_actual = None
        self.practica_activa = False
        self.inicio_tiempo = None
        self.aciertos = 0
        self.errores = 0

        self.usar_camara = True
        self.var_usar_camara = tk.BooleanVar(value=True)

        self.letra_sostenida = None
        self.inicio_sostenimiento = None
        self.letra_confirmada = False   # MED-1: bloquea re-confirmar la misma seña
        self.id_bucle = None
        self.id_temporizador = None
        self._error_reconocimiento_mostrado = False
        self._camara_anunciada = False

        self._construir_ui()
        self._mostrar_marcador("Cámara apagada",
                               "Pulsa «Comenzar práctica» para comenzar")
        # El teclado se escucha en la ventana principal (el foco no siempre
        # está en el marco de la pantalla)
        self.app.root.bind("<Key>", self._al_pulsar_tecla)

    # ==================================================================
    # Interfaz
    # ==================================================================
    def _construir_ui(self):
        tk.Label(self.parent, text="Aprender letras: ¡Forma la seña!",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 26, "bold"), anchor="w").pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.parent,
            text="Practica la seña de cada letra del alfabeto de la LSV. "
                 "Mantén la seña un segundo para confirmarla. "
                 "No hay límite de tiempo: termina cuando quieras.",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 12), anchor="w").pack(fill=tk.X, pady=(0, 15))

        contenido = tk.Frame(self.parent, bg=COLORES["claro"])
        contenido.pack(fill=tk.BOTH, expand=True)

        self._construir_panel_camara(contenido)
        self._construir_panel_practica(contenido)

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
            text="Cámara: apagada · Pulsa «Comenzar práctica» para comenzar",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 10))
        self.etiqueta_estado.pack(pady=(0, 10))

    def _construir_panel_practica(self, parent):
        panel = tk.Frame(parent, bg=COLORES["blanco"],
                         highlightbackground=COLORES["borde"], highlightthickness=1,
                         width=380)
        panel.pack(side=tk.RIGHT, fill=tk.Y)
        panel.pack_propagate(False)

        # Letra a formar, su descripción didáctica y el GIF de referencia
        marco_letra = tk.Frame(panel, bg=COLORES["blanco"])
        marco_letra.pack(fill=tk.X, padx=15, pady=(15, 5))
        tk.Label(marco_letra, text="Letra a formar:", bg=COLORES["blanco"],
                 fg=COLORES["texto_claro"], font=("Segoe UI", 10)).pack(anchor="w")

        fila_letra = tk.Frame(marco_letra, bg=COLORES["blanco"])
        fila_letra.pack(fill=tk.X)
        col_texto = tk.Frame(fila_letra, bg=COLORES["blanco"])
        col_texto.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        col_gif = tk.Frame(fila_letra, bg=COLORES["blanco"])
        col_gif.pack(side=tk.RIGHT, padx=(8, 0))

        self.etiqueta_letra = tk.Label(col_texto, text="—", bg=COLORES["blanco"],
            fg=COLORES["primario"], font=("Segoe UI", 52, "bold"))
        self.etiqueta_letra.pack(pady=5)
        self.etiqueta_descripcion = tk.Label(col_texto,
            text="La descripción de la seña aparecerá aquí.",
            bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 11), wraplength=180, justify="left")
        self.etiqueta_descripcion.pack(fill=tk.X, pady=(2, 0))

        # Pista visual: GIF animado de la seña (solo si existe el archivo)
        self.lienzo_gif = tk.Canvas(col_gif, width=TAM_GIF[0], height=TAM_GIF[1],
                                    bg=COLORES["claro"], highlightthickness=1,
                                    highlightbackground=COLORES["borde"])
        self.lienzo_gif.pack()
        self.reproductor_gif = ReproductorGif(self.lienzo_gif, tamano=TAM_GIF)
        tk.Label(col_gif, text="Seña de referencia", bg=COLORES["blanco"],
                 fg=COLORES["texto_claro"],
                 font=("Segoe UI", 8, "italic")).pack()

        tk.Frame(panel, bg=COLORES["borde"], height=1).pack(fill=tk.X, padx=15, pady=10)

        # Resultado de la detección
        self.etiqueta_resultado = tk.Label(panel,
            text="Sin detecciones todavía", bg=COLORES["blanco"],
            fg=COLORES["texto_claro"], font=("Segoe UI", 12))
        self.etiqueta_resultado.pack(padx=15, fill=tk.X)

        tk.Frame(panel, bg=COLORES["borde"], height=1).pack(fill=tk.X, padx=15, pady=10)

        # Estadísticas de la sesión: aciertos, errores y tiempo (sin límite)
        fila_1 = tk.Frame(panel, bg=COLORES["blanco"])
        fila_1.pack(fill=tk.X, padx=15, pady=5)
        self.etiqueta_aciertos = tk.Label(fila_1, text="Aciertos: 0",
            bg=COLORES["blanco"], fg=COLORES["exito"], font=("Segoe UI", 12, "bold"))
        self.etiqueta_aciertos.pack(side=tk.LEFT)
        self.etiqueta_errores = tk.Label(fila_1, text="Errores: 0",
            bg=COLORES["blanco"], fg=COLORES["peligro"], font=("Segoe UI", 12))
        self.etiqueta_errores.pack(side=tk.RIGHT)

        fila_2 = tk.Frame(panel, bg=COLORES["blanco"])
        fila_2.pack(fill=tk.X, padx=15, pady=5)
        self.etiqueta_tiempo = tk.Label(fila_2, text="Tiempo: 00:00",
            bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 12, "bold"))
        self.etiqueta_tiempo.pack(side=tk.LEFT)
        tk.Label(fila_2, text="Sin límite de tiempo", bg=COLORES["blanco"],
                 fg=COLORES["texto_claro"], font=("Segoe UI", 9, "italic")
                 ).pack(side=tk.RIGHT)

        # Selección de una letra concreta (opcional): por defecto el sorteo
        # es aleatorio; aquí el usuario puede exigir una letra específica
        # que aún no haya practicado.
        marco_elegir = tk.Frame(panel, bg=COLORES["blanco"])
        marco_elegir.pack(fill=tk.X, padx=15, pady=(0, 5))
        tk.Label(marco_elegir, text="Elegir letra concreta (opcional):",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 10, "bold"), anchor="w").pack(fill=tk.X)
        self.combo_letra = ttk.Combobox(
            marco_elegir, state="readonly",
            values=("Aleatoria",) + tuple(ALFABETO_LSV), font=("Segoe UI", 11))
        self.combo_letra.current(0)
        self.combo_letra.pack(fill=tk.X, pady=(3, 0))
        self.combo_letra.bind("<<ComboboxSelected>>", self._al_elegir_letra)

        # Botones
        botones = tk.Frame(panel, bg=COLORES["blanco"])
        botones.pack(fill=tk.X, padx=15, pady=(10, 15))
        self.boton_comenzar = tk.Button(botones, text="Comenzar práctica",
            bg=COLORES["primario"], fg=COLORES["blanco"],
            font=("Segoe UI", 11, "bold"), bd=0, padx=20, pady=10, cursor="hand2",
            command=self._comenzar_practica)
        self.boton_comenzar.pack(fill=tk.X, pady=(0, 5))
        self.boton_nueva = tk.Button(botones, text="Nueva letra",
            bg=COLORES["acento"], fg=COLORES["blanco"], font=("Segoe UI", 10),
            bd=0, padx=15, pady=8, cursor="hand2", state="disabled",
            command=self._nueva_letra)
        self.boton_nueva.pack(fill=tk.X, pady=(0, 5))
        self.boton_terminar = tk.Button(botones, text="Terminar práctica",
            bg=COLORES["peligro"], fg=COLORES["blanco"], font=("Segoe UI", 10),
            bd=0, padx=15, pady=8, cursor="hand2", state="disabled",
            command=self._terminar_practica)
        self.boton_terminar.pack(fill=tk.X)

    # ==================================================================
    # Control de la práctica
    # ==================================================================
    def _comenzar_practica(self):
        self.aciertos = 0
        self.errores = 0
        self.etiqueta_aciertos.config(text="Aciertos: 0")
        self.etiqueta_errores.config(text="Errores: 0")
        self.practica_activa = True
        self.inicio_tiempo = time.time()
        self.letra_sostenida = None
        self.inicio_sostenimiento = None
        self._camara_anunciada = False
        self._error_reconocimiento_mostrado = False

        self._elegir_letra(self._letra_elegida())
        self.etiqueta_resultado.config(
            text="Muestra tu mano ante la cámara" if self.usar_camara
                 else "Modo teclado: escribe la letra indicada (A–Z, Ñ)",
            fg=COLORES["texto_claro"])
        self.boton_comenzar.config(state="disabled")
        self.boton_nueva.config(state="normal")
        self.boton_terminar.config(state="normal")

        if self.usar_camara:
            self._iniciar_camara()
        else:
            self._actualizar_estado(
                "Modo teclado: escribe las letras (A–Z, Ñ)", COLORES["exito"])

        self._iniciar_temporizador()

    def _elegir_letra(self, letra=None):
        """Fija la siguiente letra a formar.

        Si «letra» es una elección explícita válida y distinta de la actual
        (selector «Elegir letra concreta»), se respeta; en cualquier otro
        caso se sortea al azar una letra distinta de la actual, como siempre.
        """
        if letra and letra in ALFABETO_LSV and letra != self.letra_actual:
            self.letra_actual = letra
        else:
            candidatas = [l for l in ALFABETO_LSV if l != self.letra_actual]
            self.letra_actual = random.choice(candidatas)
        self.letra_sostenida = None
        self.inicio_sostenimiento = None
        self.etiqueta_letra.config(text=self.letra_actual)
        self.etiqueta_descripcion.config(
            text=DESCRIPCIONES_LETRAS.get(self.letra_actual, ""))
        self._mostrar_pista_gif()

    def _letra_elegida(self):
        """Letra fijada en el selector, o None si está en «Aleatoria»."""
        valor = self.combo_letra.get()
        return valor if valor in ALFABETO_LSV else None

    def _al_elegir_letra(self, evento=None):
        """Responde a la elección del selector de letra concreta.

        Sin práctica activa, solo anuncia que la letra se usará al comenzar;
        con la práctica activa, cambia el objetivo de inmediato (sin
        penalización, igual que «Nueva letra»).
        """
        letra = self._letra_elegida()
        if letra is None:
            return
        if not self.practica_activa:
            self.etiqueta_resultado.config(
                text=f"Al comenzar se practicará la letra {letra}",
                fg=COLORES["texto_claro"])
            return
        if letra != self.letra_actual:
            self._elegir_letra(letra)
            self.etiqueta_resultado.config(
                text=f"Letra elegida: {letra}", fg=COLORES["texto_claro"])

    def _mostrar_pista_gif(self):
        """Anima el GIF de la letra actual como pista visual (si existe)."""
        self.reproductor_gif.detener()
        ruta = ruta_gif_letra(self.letra_actual)
        if ruta:
            self.reproductor_gif.cargar(ruta)

    def _nueva_letra(self):
        """Cambia la letra a formar durante la práctica (sin penalización).

        Respeta la letra fijada en el selector si es distinta de la actual;
        si coincide, sortea otra al azar.
        """
        if not self.practica_activa:
            return
        self._elegir_letra(self._letra_elegida())
        self.etiqueta_resultado.config(
            text=f"Nueva letra: {self.letra_actual}", fg=COLORES["texto_claro"])

    def _terminar_practica(self):
        """Detiene la práctica en cualquier momento y muestra el resumen."""
        if not self.practica_activa:
            return
        self.practica_activa = False
        transcurrido = int(time.time() - self.inicio_tiempo)
        intentos = self.aciertos + self.errores
        if intentos > 0:
            precision = round(100 * self.aciertos / intentos)
            linea_precision = (f"Precisión: {precision}% "
                               f"({self.aciertos} de {intentos} intentos)")
        else:
            linea_precision = "Precisión: — (no hubo intentos confirmados)"
        messagebox.showinfo(
            "Práctica finalizada",
            "Resumen de la práctica de letras:\n\n"
            f"Aciertos: {self.aciertos}\n"
            f"Errores: {self.errores}\n"
            f"Tiempo: {transcurrido // 60}:{transcurrido % 60:02d}\n"
            f"{linea_precision}\n\n"
            "¡Sigue practicando!")
        self._reiniciar_interfaz()

    def _reiniciar_interfaz(self):
        self.practica_activa = False
        self._detener_bucle()
        self._detener_temporizador()
        self.reproductor_gif.detener()
        self.letra_actual = None
        self.letra_sostenida = None
        self.inicio_sostenimiento = None
        self._camara_anunciada = False
        self._error_reconocimiento_mostrado = False
        self.etiqueta_letra.config(text="—")
        self.etiqueta_descripcion.config(
            text="La descripción de la seña aparecerá aquí.")
        self.etiqueta_resultado.config(text="Sin detecciones todavía",
                                       fg=COLORES["texto_claro"])
        self.etiqueta_tiempo.config(text="Tiempo: 00:00")
        self.etiqueta_aciertos.config(text="Aciertos: 0")
        self.etiqueta_errores.config(text="Errores: 0")
        self.boton_comenzar.config(state="normal")
        self.boton_nueva.config(state="disabled")
        self.boton_terminar.config(state="disabled")
        self.app.camara.detener()
        self._mostrar_marcador("Cámara apagada",
                               "Pulsa «Comenzar práctica» para comenzar")
        self._actualizar_estado(
            "Cámara: apagada · Pulsa «Comenzar práctica» para comenzar",
            COLORES["texto_claro"])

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
        if not self.practica_activa or not self.usar_camara:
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

        if self.practica_activa and self.usar_camara:
            self.id_bucle = self.parent.after(40, self._bucle_interfaz)

    def _procesar_fotograma(self, fotograma):
        ahora = time.time()
        objetivo = self.letra_actual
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
                "Sigue practicando con el teclado (A–Z, Ñ)",
                "El reconocedor no está disponible "
                f"({self.app.error_reconocedor or 'error desconocido'}). "
                "Puedes seguir practicando con el teclado.")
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
                "Sigue practicando con el teclado (A–Z, Ñ)",
                f"Error del reconocedor: {e}  "
                "Puedes seguir practicando con el teclado.")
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
                # TIEMPO_CONFIRMACION e inflaba los errores de la práctica.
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

        self._mostrar_video(fotograma)

    # ==================================================================
    # Reglas de la práctica
    # ==================================================================
    def _procesar_letra_detectada(self, letra):
        """Procesa una letra confirmada (cámara o teclado).

        Acerto: suma un acierto y pasa automáticamente a la siguiente letra.
        Falló: suma un error e informa cuál se esperaba.
        """
        if not self.practica_activa or self.letra_actual is None:
            return

        if letra == self.letra_actual:
            self.aciertos += 1
            self.etiqueta_aciertos.config(text=f"Aciertos: {self.aciertos}")
            self.etiqueta_resultado.config(text=f"¡Correcto! {letra}",
                                           fg=COLORES["exito"])
            self._elegir_letra()   # paso automático a la siguiente letra
        else:
            self.errores += 1
            self.etiqueta_errores.config(text=f"Errores: {self.errores}")
            self.etiqueta_resultado.config(
                text=f"Esa es {letra}, necesitas {self.letra_actual}",
                fg=COLORES["peligro"])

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
            "Sigue practicando con el teclado (A–Z, Ñ)",
            f"{mensaje} Puedes seguir practicando con el teclado.")

    def _alternar_camara(self):
        self.usar_camara = self.var_usar_camara.get()
        if self.usar_camara:
            if self.practica_activa:
                self._iniciar_camara()
        else:
            self._detener_bucle()
            self.app.camara.detener()
            self._mostrar_marcador("Cámara apagada",
                                   "Modo teclado: escribe las letras (A–Z, Ñ)")
            self._actualizar_estado(
                "Modo teclado: escribe las letras (A–Z, Ñ)", COLORES["exito"])

    def _al_pulsar_tecla(self, evento):
        if not self.practica_activa:
            return
        car = evento.char.upper()
        if len(car) == 1 and car in ALFABETO_LSV:
            self._procesar_letra_detectada(car)

    # ==================================================================
    # Actualización de la interfaz
    # ==================================================================
    def _actualizar_estado(self, texto, color):
        self.etiqueta_estado.config(text=texto, fg=color)

    def _mostrar_video(self, fotograma):
        """Muestra el video, ocultando el marcador si aún está visible.

        El intercambio se hace con winfo_manager() (determinista), igual
        que en la pantalla de frases. Nota: winfo_manager() devuelve ""
        cuando el widget no está gestionado, nunca None (comparar con
        None era siempre verdadero).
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
        if self.practica_activa and self.inicio_tiempo:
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
        self.practica_activa = False
        self._detener_bucle()
        self._detener_temporizador()
        self.reproductor_gif.detener()
        try:
            self.app.root.unbind("<Key>")
        except Exception:
            pass
        self.app.camara.detener()