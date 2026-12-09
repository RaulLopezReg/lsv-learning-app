# -*- coding: utf-8 -*-
"""
Gestor de cámara en segundo plano.

Un hilo dedicado se encarga ÚNICAMENTE de abrir la cámara (probando varios
índices y backends), de capturar fotogramas y de LIBERAR el dispositivo.
La interfaz lee el último fotograma disponible desde el hilo principal, de
modo que NUNCA se tocan componentes de Tkinter desde un hilo secundario
(causa principal del error de la cámara que no activaba y no daba respuesta).

Corrección respecto a la versión anterior (congelamiento «No responde» al
pasar de «Aprender letras» a «Aprender frases»):
  1) REGLA DE PROPIEDAD: la cámara la abre, la lee y la libera SIEMPRE el
     mismo hilo de captura. Antes, detener() podía ejecutar release() desde
     el hilo de la interfaz mientras el hilo de captura seguía dentro de
     read(): VideoCapture no es apto para uso simultáneo desde dos hilos y
     esa llamada concurrente sobre el mismo manejador nativo bloquea el
     proceso de forma irreversible (ventana «No responde»).
  2) SESIONES: cada iniciar() incrementa un número de sesión. Un hilo
     rezagado (p. ej., detenido con tope de tiempo durante una lectura
     lenta del driver) detecta que su sesión venció y termina solo, sin
     publicar fotogramas ni estados antiguos. Antes, tras un tope vencido,
     self.hilo quedaba en None y un nuevo iniciar() podía arrancar un
     SEGUNDO hilo de captura mientras el primero seguía vivo: ambos
     peleaban por el mismo dispositivo.
  3) detener() ya no libera nada por su cuenta: señala el alto, espera al
     hilo con un tope y, si este sobrevive, se le deja terminar (él libera
     su cámara en un finally). El estado compartido queda marcado como no
     disponible de inmediato.
  4) Si la cámara no abre a la primera (p. ej., el hilo de la pantalla
     anterior aún está soltando el dispositivo), se reintenta unos segundos
     antes de declarar el modo teclado.

API pública sin cambios: iniciar(), detener(), obtener_fotograma(),
abriendo, disponible, error.
"""

import sys
import time
import threading

import cv2

from utilidades.constantes import CAMARA_ANCHO, CAMARA_ALTO


class Camara:
    """Captura de video segura para la interfaz Tkinter."""

    def __init__(self):
        self.hilo = None
        self._bloqueo = threading.RLock()   # reentrante: hay anidamientos
        self._ultimo_fotograma = None
        self._ejecutar = False
        self._sesion = 0                    # identifica la sesión vigente
        self.disponible = False
        self.error = None

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def iniciar(self):
        """Inicia la captura en segundo plano. No bloquea la interfaz."""
        with self._bloqueo:
            if self._ejecutar:
                return
            # Una sesión nueva invalida a cualquier hilo rezagado anterior.
            self._sesion += 1
            sesion = self._sesion
            self.error = None
            self.disponible = False
            self._ultimo_fotograma = None
            self._ejecutar = True

        previo = self.hilo
        if previo is not None and previo.is_alive():
            # Rezagado de una sesión anterior: morirá solo al ver su sesión
            # vencida; se le da un tope breve de cortesía antes de seguir.
            previo.join(timeout=1.0)

        self.hilo = threading.Thread(target=self._bucle_captura,
                                     args=(sesion,), daemon=True)
        self.hilo.start()

    def detener(self):
        """Detiene la captura y deja la cámara lista para reabrirse.

        SOLO señala el alto y espera al hilo con un tope. NUNCA libera el
        dispositivo desde este hilo: hacerlo mientras el hilo de captura
        está dentro de read() bloquea el proceso (ventana «No responde»).
        Si el hilo no termina dentro del tope (lectura lenta del driver),
        se le deja terminar solo: él libera su cámara al terminar.
        """
        with self._bloqueo:
            self._sesion += 1        # vence la sesión de cualquier rezagado
            self._ejecutar = False
            self.disponible = False
            self.error = None
            self._ultimo_fotograma = None

        hilo = self.hilo
        if hilo is not None and hilo.is_alive():
            hilo.join(timeout=1.5)
            # Si sobrevivió al tope, conservar la referencia para que la
            # próxima iniciar() lo espere; si ya terminó, limpiar.
            self.hilo = hilo if hilo.is_alive() else None
        else:
            self.hilo = None

    def obtener_fotograma(self):
        """Devuelve una copia del último fotograma capturado, o None."""
        with self._bloqueo:
            if self.disponible and self._ultimo_fotograma is not None:
                return self._ultimo_fotograma.copy()
        return None

    @property
    def abriendo(self):
        """True mientras el hilo intenta abrir la cámara."""
        with self._bloqueo:
            return self._ejecutar and not self.disponible and self.error is None

    # ------------------------------------------------------------------
    # Hilo de captura
    # ------------------------------------------------------------------
    def _sesion_vigente(self, sesion):
        """¿Esta sesión sigue siendo la vigente? False = hilo rezagado."""
        with self._bloqueo:
            return sesion == self._sesion and self._ejecutar

    def _bucle_captura(self, sesion):
        """Abre, captura y libera el dispositivo. Dueno unico de la camara."""
        captura = self._abrir_camara(sesion)
        # Reintentos: al cambiar de pantalla, el hilo de la pantalla anterior
        # puede tardar un instante en soltar el dispositivo.
        intentos = 0
        while captura is None and intentos < 3 and self._sesion_vigente(sesion):
            intentos += 1
            time.sleep(0.6)
            captura = self._abrir_camara(sesion)
        if captura is None:
            # Solo informa del fallo si la sesión sigue vigente (un rezagado
            # no debe ensuciar el estado de la sesión nueva). El bloqueo
            # cubre el estado completo: si se escribiera disponible/error/
            # _ejecutar por separado, la interfaz podría leer un estado a
            # medio actualizar (LEV-6).
            with self._bloqueo:
                if sesion == self._sesion and self._ejecutar:
                    self.disponible = False
                    self.error = ("No se pudo abrir la cámara. Verifica que esté "
                                  "conectada y que ninguna otra aplicación la "
                                  "esté usando.")
                    self._ejecutar = False
            return

        fallos = 0
        try:
            with self._bloqueo:
                if not self._sesion_vigente(sesion):
                    return   # la sesion vencio mientras se abria
                self.disponible = True
            while self._sesion_vigente(sesion):
                try:
                    ok, fotograma = captura.read()
                except Exception:
                    ok, fotograma = False, None
                if not self._sesion_vigente(sesion):
                    break
                if ok and fotograma is not None:
                    fallos = 0
                    with self._bloqueo:
                        if self._sesion_vigente(sesion):
                            self._ultimo_fotograma = fotograma
                else:
                    fallos += 1
                    if fallos > 60:
                        with self._bloqueo:
                            if sesion == self._sesion and self._ejecutar:
                                self.disponible = False
                                self.error = "La cámara dejó de enviar imágenes."
                        break
                time.sleep(0.03)  # evita bucles que consumen el 100% de CPU
        finally:
            # REGLA DE PROPIEDAD: solo el hilo dueno libera el dispositivo.
            try:
                captura.release()
            except Exception:
                pass
            with self._bloqueo:
                if self._sesion_vigente(sesion):
                    self.disponible = False
                    self._ultimo_fotograma = None

    def _abrir_camara(self, sesion):
        """Prueba varios indices/backends hasta encontrar una camara util."""
        if sys.platform.startswith("win"):
            # CAP_DSHOW suele ser mas rapido y estable que MSMF en Windows
            candidatos = [(0, cv2.CAP_DSHOW), (1, cv2.CAP_DSHOW),
                          (0, cv2.CAP_MSMF), (1, cv2.CAP_MSMF)]
        else:
            candidatos = [(0, cv2.CAP_ANY), (1, cv2.CAP_ANY), (2, cv2.CAP_ANY)]
        for indice, backend in candidatos:
            if not self._sesion_vigente(sesion):
                return None   # se pidio detener o renovar mientras abria
            try:
                captura = cv2.VideoCapture(indice, backend)
                time.sleep(0.25)
                if captura.isOpened():
                    captura.set(cv2.CAP_PROP_FRAME_WIDTH, CAMARA_ANCHO)
                    captura.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMARA_ALTO)
                    ok, fotograma = captura.read()
                    if ok and fotograma is not None:
                        if not self._sesion_vigente(sesion):
                            captura.release()
                            return None
                        print("Cámara abierta. Índice:", indice, "· Backend:", backend)
                        return captura
                captura.release()
            except Exception:
                continue
        return None