# -*- coding: utf-8 -*-
"""
Detector de manos para la LSV.

Soporta las DOS generaciones de la API de MediaPipe:

  1) API clásica (mp.solutions.hands): presente hasta que Google
     reestructuró el paquete. No requiere descargar ningún modelo.
  2) Nueva API de tareas (mediapipe.tasks ... HandLandmarker): la única
     disponible en las versiones modernas, en las que 'mp.solutions' ya
     no existe. Necesita el archivo 'hand_landmarker.task', que se
     descarga automáticamente (una sola vez) a la carpeta modelos/.

El error que motivó esta reescritura fue:
    AttributeError: module 'mediapipe' has no attribute 'solutions'
La versión instalada de mediapipe es moderna, la API clásica fue
eliminada, así que el detector usa ahora la API de tareas.
"""

import os
import threading
import time
import urllib.request

import cv2

try:
    import mediapipe as mp
    MEDIAPIPE_IMPORTADO = True
except Exception:
    mp = None
    MEDIAPIPE_IMPORTADO = False

from utilidades.constantes import (
    MAX_NUM_MANOS, CONFIANZA_DETECCION_MIN, CONFIANZA_SEGUIMIENTO_MIN,
    DIR_MODELOS,
)
from reconocimiento.poses_lsv import CONEXIONES_MANO, PUNTAS_DEDOS

RUTA_MODELO_TAREAS = os.path.join(DIR_MODELOS, "hand_landmarker.task")
URL_MODELO_TAREAS = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
TAMANO_MINIMO_MODELO = 1_000_000  # un archivo menor se considera corrupto/incompleto


def _tiene_api_clasica():
    """¿Esta instalación expone la API clásica (mp.solutions.hands)?"""
    if not MEDIAPIPE_IMPORTADO:
        return False
    try:
        return hasattr(mp, "solutions") and hasattr(mp.solutions, "hands")
    except Exception:
        return False


def _tiene_api_tareas():
    """¿Esta instalación expone la nueva API de tareas (mediapipe.tasks)?"""
    if not MEDIAPIPE_IMPORTADO:
        return False
    try:
        from mediapipe.tasks import python  # noqa: F401
        from mediapipe.tasks.python import vision  # noqa: F401
        return True
    except Exception:
        return False


class DetectorManos:
    """Detecta manos y extrae sus 21 puntos, con la API que haya disponible."""

    def __init__(self):
        if not MEDIAPIPE_IMPORTADO:
            raise RuntimeError(
                "MediaPipe no está instalado. Ejecuta: pip install mediapipe")

        self._estrategia = None
        self._cerrado = False              # liberar() ya comenzó (o terminó)
        self._candado = threading.Lock()  # detectar() ↔ liberar() no conviven

        if _tiene_api_clasica():
            self._iniciar_clasica()
        elif _tiene_api_tareas():
            self._iniciar_tareas()
        else:
            raise RuntimeError(
                "La versión instalada de mediapipe no expone ni la API clásica "
                "(mp.solutions) ni la nueva API de tareas (mediapipe.tasks). "
                "Instala una versión compatible, por ejemplo: "
                'pip install "mediapipe==0.10.14"')

    # ------------------------------------------------------------------
    # Estrategia 1: API clásica (mediapipe antiguo)
    # ------------------------------------------------------------------
    def _iniciar_clasica(self):
        self.mp_hands = mp.solutions.hands
        self.mp_dibujo = mp.solutions.drawing_utils
        self.mp_estilos = mp.solutions.drawing_styles
        self.manos = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=MAX_NUM_MANOS,
            min_detection_confidence=CONFIANZA_DETECCION_MIN,
            min_tracking_confidence=CONFIANZA_SEGUIMIENTO_MIN,
        )
        self._estrategia = "clasica"
        print("Detector de manos: API clásica de MediaPipe (mp.solutions.hands).")

    # ------------------------------------------------------------------
    # Estrategia 2: API de tareas (mediapipe moderno)
    # ------------------------------------------------------------------
    def _iniciar_tareas(self):
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        ruta_modelo = self._asegurar_modelo_tareas()
        opciones = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=ruta_modelo),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=MAX_NUM_MANOS,
            min_hand_detection_confidence=CONFIANZA_DETECCION_MIN,
            min_hand_presence_confidence=CONFIANZA_DETECCION_MIN,
            min_tracking_confidence=CONFIANZA_SEGUIMIENTO_MIN,
        )
        self._vision = vision
        self.localizador = vision.HandLandmarker.create_from_options(opciones)
        self._ultimo_ts_ms = 0
        self._estrategia = "tareas"
        print("Detector de manos: nueva API de tareas de MediaPipe (HandLandmarker).")

    def _asegurar_modelo_tareas(self):
        """Devuelve la ruta del modelo de tareas, descargándolo si hace falta."""
        if os.path.exists(RUTA_MODELO_TAREAS):
            try:
                if os.path.getsize(RUTA_MODELO_TAREAS) >= TAMANO_MINIMO_MODELO:
                    return RUTA_MODELO_TAREAS  # ya descargado y válido
            except OSError:
                pass
            try:
                os.remove(RUTA_MODELO_TAREAS)  # corrupto o incompleto
            except OSError:
                pass

        os.makedirs(DIR_MODELOS, exist_ok=True)
        temporal = RUTA_MODELO_TAREAS + ".descarga"
        print("Descargando el modelo de detección de manos "
              "(hand_landmarker.task, ~8 MB, solo la primera vez)…")
        print(f"  Origen: {URL_MODELO_TAREAS}")
        try:
            with urllib.request.urlopen(URL_MODELO_TAREAS, timeout=60) as respuesta, \
                    open(temporal, "wb") as archivo:
                while True:
                    bloque = respuesta.read(65536)
                    if not bloque:
                        break
                    archivo.write(bloque)
            if os.path.getsize(temporal) < TAMANO_MINIMO_MODELO:
                raise ValueError("el archivo descargado está incompleto")
            os.replace(temporal, RUTA_MODELO_TAREAS)
        except Exception as e:
            if os.path.exists(temporal):
                try:
                    os.remove(temporal)
                except OSError:
                    pass
            raise RuntimeError(
                "No se pudo descargar el modelo de detección de manos.\n"
                f"Descárgalo manualmente desde:\n  {URL_MODELO_TAREAS}\n"
                f"y guárdalo como:\n  {RUTA_MODELO_TAREAS}\n"
                "Alternativa: instala una versión clásica de mediapipe con "
                'pip install "mediapipe==0.10.14"') from e
        print(f"Modelo de manos guardado en: {RUTA_MODELO_TAREAS}")
        return RUTA_MODELO_TAREAS

    # ------------------------------------------------------------------
    # Detección
    # ------------------------------------------------------------------
    def detectar(self, fotograma, dibujar=True):
        """
        Detecta la mano en el fotograma.

        Devuelve:
            (fotograma_procesado, lista de 21 tuplas (x, y, z) en píxeles, o None)

        Si el detector ya fue liberado (apagado de la aplicación), devuelve
        (fotograma, None) sin lanzar excepciones: los bucles de la interfaz
        deben poder terminar con naturalidad durante el cierre. El candado
        se toma con un tope corto para que NUNCA se espere a un close()
        atascado (el hilo de la interfaz no puede quedarse secuestrado).
        """
        if self._cerrado or self._estrategia is None:
            return fotograma, None
        if not self._candado.acquire(timeout=0.5):
            return fotograma, None   # cierre en curso o detección atascada
        try:
            if self._cerrado or self._estrategia is None:
                return fotograma, None
            if self._estrategia == "clasica":
                return self._detectar_clasica(fotograma, dibujar)
            if self._estrategia == "tareas":
                return self._detectar_tareas(fotograma, dibujar)
            raise RuntimeError("El detector de manos no fue inicializado.")
        finally:
            self._candado.release()

    def _detectar_clasica(self, fotograma, dibujar):
        manos = self.manos   # ref. local: liberar() puede anular el atributo
        if manos is None:
            return fotograma, None
        fotograma_rgb = cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB)
        resultados = manos.process(fotograma_rgb)

        puntos = None
        if resultados.multi_hand_landmarks:
            mano = resultados.multi_hand_landmarks[0]
            if dibujar:
                self.mp_dibujo.draw_landmarks(
                    fotograma, mano, self.mp_hands.HAND_CONNECTIONS,
                    self.mp_estilos.get_default_hand_landmarks_style(),
                    self.mp_estilos.get_default_hand_connections_style(),
                )
            h, w, _ = fotograma.shape
            puntos = [(int(p.x * w), int(p.y * h), p.z) for p in mano.landmark]

        return fotograma, puntos

    def _detectar_tareas(self, fotograma, dibujar):
        localizador = self.localizador   # ref. local contra liberar()
        if localizador is None:
            return fotograma, None
        rgb = cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # La API de tareas exige marcas de tiempo estrictamente crecientes
        ts_ms = int(time.monotonic() * 1000)
        if ts_ms <= self._ultimo_ts_ms:
            ts_ms = self._ultimo_ts_ms + 1
        self._ultimo_ts_ms = ts_ms

        resultado = localizador.detect_for_video(imagen, ts_ms)

        puntos = None
        if resultado.hand_landmarks:
            mano = resultado.hand_landmarks[0]
            h, w, _ = fotograma.shape
            puntos = [(int(lm.x * w), int(lm.y * h), lm.z) for lm in mano]
            if dibujar:
                self._dibujar_mano(fotograma, puntos)

        return fotograma, puntos

    @staticmethod
    def _dibujar_mano(fotograma, puntos):
        """Dibuja el esqueleto de la mano (la API de tareas no incluye
        utilidades de dibujo, se dibuja a mano con OpenCV)."""
        for a, b in CONEXIONES_MANO:
            cv2.line(fotograma, (puntos[a][0], puntos[a][1]),
                     (puntos[b][0], puntos[b][1]), (255, 170, 0), 2)
        for i in range(21):
            radio = 6 if i in PUNTAS_DEDOS else 4
            color = (0, 170, 255) if i in PUNTAS_DEDOS else (255, 255, 255)
            cv2.circle(fotograma, (puntos[i][0], puntos[i][1]), radio, color, -1)

    def liberar(self, tope_segundos=3.0):
        """Libera los recursos SIN bloquear indefinidamente al llamador.

        CORRECCIÓN del cuelgue «No responde» al cerrar la aplicación: el
        close() de la API de tareas de MediaPipe delega la orden a un
        ejecutor interno y espera el resultado con .result() SIN límite de
        tiempo. Esa espera se puede quedar colgada para siempre (defecto
        conocido de la API de tareas: landmarker creado en un hilo de carga
        y cerrado desde el hilo de la interfaz; también con Python 3.13+
        no soportado aún por MediaPipe). Antes, el hilo de la interfaz
        quedaba secuestrado dentro de este método y la ventana se congelaba
        hasta matar el proceso con Ctrl+C.

        Esquema de seguridad:
          1) Se marca el detector como cerrado ANTES de tocar nada: los
             bucles de detección dejan de usarlo en su siguiente vuelta.
          2) El close() real se ejecuta en un hilo vigilante (demonio) y
             se espera con un tope de tiempo. Si termina, liberación
             limpia; si se atasca, se abandona: el hilo morirá junto con
             el proceso y el sistema operativo reclama los recursos.

        Devuelve True si el cierre terminó dentro del tope, False si hubo
        que abandonarlo (la aplicación debe salir entonces de inmediato
        para no colgarse al final del todo; ver main.py).
        """
        if self._cerrado:
            return True
        self._cerrado = True
        estrategia = self._estrategia
        self._estrategia = None       # detectar() deja de aceptar trabajo

        objetivo = None
        if estrategia == "clasica":
            objetivo = getattr(self, "manos", None)
            self.manos = None
        elif estrategia == "tareas":
            objetivo = getattr(self, "localizador", None)
            self.localizador = None

        if objetivo is None:
            return True

        termino = threading.Event()

        def _cerrar_en_vigilante():
            try:
                # El candado evita convivir con una detección en vuelo;
                # si el close() se cuelga con el candado tomado, nadie lo
                # espera para siempre: detectar() tiene su propio tope.
                with self._candado:
                    objetivo.close()
            except Exception:
                pass
            finally:
                termino.set()

        threading.Thread(target=_cerrar_en_vigilante,
                         name="cierre-detector-manos",
                         daemon=True).start()

        if termino.wait(timeout=tope_segundos):
            return True
        print(f"Aviso: el cierre interno de MediaPipe no terminó en "
              f"{tope_segundos:.0f} s y fue abandonado. La aplicación "
              "puede cerrarse con normalidad.")
        return False