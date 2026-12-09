# -*- coding: utf-8 -*-
"""Prueba de regresión: el cierre de la aplicación nunca congela la ventana.

Reproduce el cuelgue reportado por el usuario (ventana «No responde» al
cerrar la aplicación durante una práctica; traceback del terminal:

    al_cerrar (aplicacion.py) → reconocedor.liberar()
      → detector.liberar (detector_manos.py) → HandLandmarker.close()
      → executor.submit(dispatch_and_free).result()   ← espera SIN tope
    KeyboardInterrupt   ← Ctrl+C del usuario
    ...
    Exception ignored on threading shutdown  ← hilos internos atascados

) inyectando un detector FALSO cuyo close() se cuelga para siempre, y
verifica los tres niveles de defensa introducidos:

  A) DetectorManos (sin GUI):
     1. liberar() devuelve el control dentro del tope aunque close() cuelgue.
     2. Tras liberar(), detectar() responde al instante con (fotograma, None).
     3. liberar() es idempotente (segunda llamada: inmediata, sin repetir close).
     4. detectar() nunca espera el candado más de ~0.5 s (tope de adquisición).
     5. Un close() normal termina limpio (True) y se ejecuta una sola vez.

  B) ReconocedorLSV (sin GUI):
     6. liberar() informa «cierre atascado» (False) cuando el detector cuelga.
     7. predecir_fotograma() devuelve valores neutros tras liberar().
     8. La propiedad 'detector' no recrea un landmarker tras liberar().

  C) Aplicación completa (bajo Xvfb, sin cámara ni MediaPipe):
     9. al_cerrar() destruye la ventana en tiempo acotado aunque el close()
        interno esté colgado, y marca cierre_atascado.
    10. Con un close() normal, cierre_atascado queda en False y cierra rápido.

Uso (desde la raíz del proyecto):
    xvfb-run -a python scripts/prueba_cierre_sin_bloqueo.py
"""

import os
import sys
import threading
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.chdir(BASE)

import numpy as np  # noqa: E402

PRUEBAS = []


def registrar(nombre, ok, detalle=""):
    PRUEBAS.append((nombre, bool(ok), detalle))
    print(f"  [{'OK   ' if ok else 'FALLO'}] {nombre}"
          + (f"  -> {detalle}" if detalle and not ok else ""))


FOTOGRAMA = np.zeros((8, 8, 3), dtype=np.uint8)


class LandmarkerFalso:
    """Imita al HandLandmarker de MediaPipe.

    Con retraso=None su close() se cuelga para siempre (reproduce el
    deadlock del reporte); con retraso=numérico es un close() normal.
    """

    def __init__(self, retraso=None):
        self.retraso = retraso
        self.llamadas_close = 0
        self._permiso = threading.Event()

    def close(self):
        self.llamadas_close += 1
        if self.retraso is not None:
            time.sleep(self.retraso)
        else:
            self._permiso.wait()      # espera para siempre: el «cuelgue»

    def dejar_pasar(self):
        """Permite terminar al hilo vigilante colgado (limpieza)."""
        self._permiso.set()


def detector_con(landmarker):
    """DetectorManos REAL sin pasar por __init__ (no requiere MediaPipe)."""
    from reconocimiento.detector_manos import DetectorManos
    d = object.__new__(DetectorManos)
    d._estrategia = "tareas"
    d.localizador = landmarker
    d._cerrado = False
    d._candado = threading.Lock()
    return d


def reconocedor_con(detector):
    """ReconocedorLSV REAL sin pasar por __init__ (no entrena nada)."""
    from reconocimiento.reconocedor_lsv import ReconocedorLSV
    r = object.__new__(ReconocedorLSV)
    r._detector = detector
    r._error_detector = None
    r._liberado = False
    r.cierre_limpio = True
    r.entrenado = True
    return r


# ----------------------------------------------------------------------
print("=" * 78)
print("Prueba de regresión: cierre de la aplicación sin bloqueos")
print("(reproduce el cuelgue «No responde» reportado al cerrar la ventana)")
print("=" * 78)

# ----------------------------------------------------------------------
# A) DetectorManos
# ----------------------------------------------------------------------
print("\n— A) DetectorManos —")

colgado = LandmarkerFalso()                 # close() que nunca regresa
d = detector_con(colgado)
t0 = time.perf_counter()
limpio = d.liberar(tope_segundos=1.0)
dt = time.perf_counter() - t0
registrar("A1. liberar() con close() colgado devuelve el control en el tope",
          limpio is False and 0.9 <= dt <= 3.0,
          f"limpio={limpio} dt={dt:.2f}s")

t0 = time.perf_counter()
fotograma, puntos = d.detectar(FOTOGRAMA)
dt = time.perf_counter() - t0
registrar("A2. tras liberar(), detectar() responde al instate y sin puntos",
          puntos is None and dt < 0.1 and fotograma is FOTOGRAMA,
          f"puntos={puntos!r} dt={dt:.3f}s")

t0 = time.perf_counter()
limpio2 = d.liberar()
dt = time.perf_counter() - t0
registrar("A3. liberar() es idempotente (no repite el close() colgado)",
          limpio2 is True and colgado.llamadas_close == 1 and dt < 0.1,
          f"limpio2={limpio2} closes={colgado.llamadas_close} dt={dt:.3f}s")

d4 = detector_con(LandmarkerFalso())
d4._candado.acquire()                       # simula un close() con el candado
t0 = time.perf_counter()
_, puntos4 = d4.detectar(FOTOGRAMA)
dt = time.perf_counter() - t0
d4._candado.release()
registrar("A4. detectar() no espera el candado más de ~0.5 s",
          puntos4 is None and 0.4 <= dt <= 1.5, f"dt={dt:.2f}s")

normal = LandmarkerFalso(retraso=0.15)      # close() normal pero lento
d5 = detector_con(normal)
limpio5 = d5.liberar(tope_segundos=2.0)
limpio5b = d5.liberar()
registrar("A5. close() normal: liberación limpia, una sola vez",
          limpio5 is True and limpio5b is True
          and normal.llamadas_close == 1,
          f"limpio={limpio5}/{limpio5b} closes={normal.llamadas_close}")

# ----------------------------------------------------------------------
# B) ReconocedorLSV
# ----------------------------------------------------------------------
print("\n— B) ReconocedorLSV —")

r = reconocedor_con(detector_con(LandmarkerFalso()))
t0 = time.perf_counter()
limpio_r = r.liberar()
dt = time.perf_counter() - t0
registrar("B6. liberar() informa «cierre atascado» cuando el close() cuelga",
          limpio_r is False and 0.9 <= dt <= 4.0,
          f"limpio={limpio_r} dt={dt:.2f}s")

f, letra, conf, pts = r.predecir_fotograma(FOTOGRAMA)
registrar("B7. predecir_fotograma() tras liberar() es neutro (sin excepción)",
          letra is None and conf == 0.0 and pts is None and f is FOTOGRAMA,
          f"letra={letra!r} conf={conf!r}")

intento = None
try:
    _ = r.detector
except RuntimeError:
    intento = "RuntimeError"
registrar("B8. la propiedad 'detector' no recrea el landmarker tras liberar()",
          intento == "RuntimeError", f"resultado={intento!r}")

# ----------------------------------------------------------------------
# C) Aplicación completa (Xvfb)
# ----------------------------------------------------------------------
print("\n— C) Aplicación completa (Xvfb) —")

from gui.aplicacion import AplicacionLSV  # noqa: E402


def esperar_carga(app, tope=120.0):
    """Espera a que el hilo de carga del reconocedor termine."""
    hilo = app._hilo_carga
    if hilo is not None and hilo.is_alive():
        hilo.join(timeout=tope)
    return not (hilo is not None and hilo.is_alive())


app = AplicacionLSV()
carga_ok = esperar_carga(app)
if not carga_ok:
    print("  Aviso: el reconocedor seguía cargando; se prueba igualmente.")

app.reconocedor = reconocedor_con(detector_con(LandmarkerFalso()))
t0 = time.perf_counter()
app.al_cerrar()
dt = time.perf_counter() - t0
try:
    ventana_cerrada = not app.root.winfo_exists()
except Exception:
    ventana_cerrada = True
registrar("C9. al_cerrar() cierra la ventana en tiempo acotado aunque el "
          "close() interno esté colgado, y marca cierre_atascado",
          ventana_cerrada and dt < 8.0 and app.cierre_atascado,
          f"dt={dt:.2f}s cerrada={ventana_cerrada} "
          f"cierre_atascado={app.cierre_atascado}")

app2 = AplicacionLSV()
carga_ok2 = esperar_carga(app2)
if not carga_ok2:
    print("  Aviso: el reconocedor seguía cargando; se prueba igualmente.")

app2.reconocedor = reconocedor_con(
    detector_con(LandmarkerFalso(retraso=0.1)))
t0 = time.perf_counter()
app2.al_cerrar()
dt2 = time.perf_counter() - t0
registrar("C10. con close() normal: cierre rápido, limpio y sin atasco",
          dt2 < 5.0 and not app2.cierre_atascado,
          f"dt={dt2:.2f}s cierre_atascado={app2.cierre_atascado}")

# Idempotencia del cierre completo de la app
t0 = time.perf_counter()
app2.al_cerrar()
dt3 = time.perf_counter() - t0
registrar("C11. al_cerrar() es idempotente (segunda llamada inmediata)",
          dt3 < 0.1, f"dt={dt3:.3f}s")

# ----------------------------------------------------------------------
# Resumen
# ----------------------------------------------------------------------
fallos = [p for p in PRUEBAS if not p[1]]
print("\n" + "=" * 78)
print(f"Prueba de cierre sin bloqueos: {len(PRUEBAS)} comprobaciones · "
      f"{len(PRUEBAS) - len(fallos)} OK · {len(fallos)} fallos")
for nombre, _, detalle in fallos:
    print(f"  FALLO: {nombre} -> {detalle}")
sys.exit(1 if fallos else 0)
