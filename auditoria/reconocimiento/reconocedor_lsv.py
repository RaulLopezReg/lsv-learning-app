# -*- coding: utf-8 -*-
"""
Reconocedor de la LSV: clasifica los puntos de la mano en letras del
alfabeto dactilológico venezolano usando un Random Forest entrenado con
rasgos geométricos generados a partir de las poses de referencia.

Correcciones respecto a la versión anterior:
  * El detector de manos (MediaPipe) se "precalienta" al final de __init__.
    Como __init__ corre en un hilo en segundo plano, la primera
    inicialización (que puede incluir la descarga del modelo de la nueva
    API de MediaPipe) NUNCA bloquea la interfaz.
  * La propiedad 'detector' memoriza el primer error: si la inicialización
    falla, no se reintenta en cada fotograma.
  * CORRECCIÓN de congelamiento: el clasificador usa SIEMPRE n_jobs=1
    (también se fuerza tras cargar el .pkl, que pudo guardarse con
    n_jobs=-1) y la predicción por fotograma promedia los árboles
    directamente (_probas_sin_paralelo) en lugar de llamar a
    predict_proba(). Con n_jobs=-1 cada predict_proba() del bucle de la
    interfaz (25 veces por segundo) despachaba trabajo a través de
    joblib.Parallel (procesos loky según la versión de scikit-learn) y
    esperaba resultados sin límite de tiempo; si un trabajador se
    estancaba (antivirus, memoria, interferencia con MediaPipe/TensorFlow)
    el hilo de la interfaz quedaba bloqueado para siempre y la ventana
    aparecía como "No responde". Con el promedio directo la predicción es
    un bucle ordinario dentro del proceso (~1-2 ms por fotograma) y jamás
    entra en joblib.Parallel, así que ese bloqueo es estructuralmente
    imposible.

Mejoras v2 (exactitud por letra):
  * Rasgos geométricos ampliados de 69 a 113: distancias pulgar↔todas las
    puntas/falanges/nudillos (clave para K, S, T, M, N), todos los pares
    de puntas y falanges medias, ángulos de dirección de cada dedo
    respecto al eje de la palma (invariantes a la rotación global: clave
    para G/Q/P/D/Z) y ángulo de cruce índice-medio (clave para R/U/V).
    Ningún rasgo usa la coordenada z de MediaPipe: su signo depende de
    qué cara de la mano mira a la cámara y no es fiable.
  * Augmentación realista del entrenamiento: variación de longitud y
    dirección de CADA dedo (las manos reales difieren en proporciones),
    cizalla sutil y mezcla de muestras limpias/difíciles. La rotación
    global se mantiene moderada (±0.35 rad) porque la orientación es
    parte del significado de G/Q, K/P, H y L.
  * Validación de compatibilidad al cargar el .pkl: si cambia la
    dimensión de rasgos, el modelo obsoleto se descarta y se reentrena
    automáticamente (antes, un modelo viejo producía predicciones
    silenciosamente erróneas o nulas).
  * Verificación de integridad (LEV-7): al guardar el modelo se escribe
    un resumen SHA-256 junto a cada .pkl (<nombre>.pkl.sha256) y al
    cargarlo se comprueba. Un archivo truncado o alterado (descarga
    incompleta, disco dañado) se descarta y se reentrena. Nota: pickle
    solo debe cargar archivos generados por la propia aplicación; el
    resumen detecta corrupción accidental, no un atacante con acceso de
    escritura al equipo.
"""

import hashlib
import os
import pickle

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

from reconocimiento.poses_lsv import obtener_puntos_letra
from utilidades.constantes import ALFABETO_LSV, DIR_MODELOS


class ReconocedorLSV:
    """Reconoce letras del alfabeto LSV a partir de los puntos de la mano."""

    def __init__(self):
        self._detector = None
        self._error_detector = None
        self.clasificador = None
        self.escalador = None
        self.entrenado = False
        self._liberado = False      # liberar() ya se ejecutó (apagado)
        self.cierre_limpio = True   # ¿terminó el close() interno en su tope?
        self.ruta_modelo = os.path.join(DIR_MODELOS, "clasificador_lsv.pkl")
        self.ruta_escalador = os.path.join(DIR_MODELOS, "escalador_lsv.pkl")

        self._cargar_modelo()
        if not self.entrenado:
            self._entrenar_con_datos_sinteticos()

        # Precalentar el detector de manos: se hace aquí, dentro del hilo en
        # segundo plano, para que la primera inicialización (incluida la
        # descarga del modelo de la nueva API, si aplica) no congele la
        # interfaz. Si falla, solo se registra: el juego seguirá en modo
        # teclado y el error se mostrará con claridad al usar la cámara.
        try:
            self.detector
        except Exception as e:
            print(f"Detector de manos no disponible: {e}")
            print("El juego funcionará en modo teclado hasta que se resuelva.")

    # El detector (MediaPipe) se crea en diferido...
    @property
    def detector(self):
        """Detector de manos (MediaPipe).

        Si la creación falla, el error se memoriza: los siguientes accesos
        lanzan el mismo error sin reintentar (evita reintentos por fotograma).
        Tras liberar() ya no se recrea: sería peor dejar vivo un landmarker
        nuevo en pleno apagado de la aplicación.
        """
        if self._liberado:
            raise RuntimeError("El reconocedor ya fue liberado.")
        if self._detector is not None:
            return self._detector
        if self._error_detector is not None:
            raise RuntimeError(self._error_detector)
        try:
            from reconocimiento.detector_manos import DetectorManos
            self._detector = DetectorManos()
            return self._detector
        except Exception as e:
            self._error_detector = str(e)
            raise RuntimeError(str(e)) from e

    # ------------------------------------------------------------------
    # Persistencia del modelo
    # ------------------------------------------------------------------
    def _cargar_modelo(self):
        try:
            if os.path.exists(self.ruta_modelo) and os.path.exists(self.ruta_escalador):
                # LEV-7: integridad. Un .pkl truncado o alterado (descarga
                # incompleta, disco dañado) ni siquiera se deserializa.
                if not (self._digest_valido(self.ruta_modelo)
                        and self._digest_valido(self.ruta_escalador)):
                    print("Modelo LSV corrupto o alterado (la suma SHA-256 "
                          "no coincide): se reentrena desde cero.")
                    self.entrenado = False
                    return
                with open(self.ruta_modelo, "rb") as f:
                    self.clasificador = pickle.load(f)
                with open(self.ruta_escalador, "rb") as f:
                    self.escalador = pickle.load(f)
                # El modelo debe corresponder al alfabeto actual (27 letras)
                # Y a la dimensión de rasgos vigente: si extraer_rasgos
                # cambia, los .pkl antiguos dejan de ser válidos y
                # reentrenar desde cero es lo único seguro.
                rasgos_prueba = self.extraer_rasgos(obtener_puntos_letra("A"))
                dimension_actual = (len(rasgos_prueba)
                                    if rasgos_prueba is not None else -1)
                dimension_modelo = getattr(self.escalador, "n_features_in_", -1)
                if (len(self.clasificador.classes_) == len(ALFABETO_LSV)
                        and dimension_modelo == dimension_actual):
                    # CRÍTICO: los .pkl anteriores se guardaron con
                    # n_jobs=-1; si no se fuerza a 1 aquí, cada
                    # predict_proba() del bucle de la interfaz pasaría de
                    # nuevo por joblib/loky (ver docstring de la clase).
                    # n_jobs solo afecta al despacho en paralelo; la
                    # predicción por muestra es idéntica.
                    try:
                        self.clasificador.set_params(n_jobs=1)
                    except Exception:
                        pass
                    self.entrenado = True
                    print("Modelo LSV cargado correctamente.")
                    return
                print(f"Modelo LSV obsoleto (rasgos {dimension_modelo} != "
                      f"{dimension_actual}): se reentrena desde cero.")
        except Exception as e:
            print(f"No se pudo cargar el modelo LSV: {e}")
        self.entrenado = False

    def _guardar_modelo(self):
        os.makedirs(DIR_MODELOS, exist_ok=True)
        with open(self.ruta_modelo, "wb") as f:
            pickle.dump(self.clasificador, f)
        with open(self.ruta_escalador, "wb") as f:
            pickle.dump(self.escalador, f)
        # LEV-7: resúmenes de integridad junto a cada .pkl.
        for ruta in (self.ruta_modelo, self.ruta_escalador):
            with open(ruta + ".sha256", "w", encoding="utf-8") as f:
                f.write(self._digest_archivo(ruta))
        print("Modelo LSV guardado.")

    @staticmethod
    def _digest_archivo(ruta):
        """SHA-256 del archivo, por bloques (el clasificador pesa varios MB)."""
        digesto = hashlib.sha256()
        with open(ruta, "rb") as f:
            for bloque in iter(lambda: f.read(65536), b""):
                digesto.update(bloque)
        return digesto.hexdigest()

    def _digest_valido(self, ruta):
        """True si el resumen .sha256 de «ruta» existe y coincide.

        Si el resumen no existe (instalación de una versión anterior) se
        acepta el archivo: la validación de alfabeto y dimensión de rasgos
        sigue actuando como red de seguridad.
        """
        ruta_suma = ruta + ".sha256"
        if not os.path.exists(ruta_suma):
            return True
        try:
            with open(ruta_suma, encoding="utf-8") as f:
                esperado = f.read().strip()
            return esperado == self._digest_archivo(ruta)
        except OSError:
            return False

    # ------------------------------------------------------------------
    # Entrenamiento sintético
    # ------------------------------------------------------------------
    def _entrenar_con_datos_sinteticos(self):
        """Entrena con variaciones realistas de las poses de referencia.

        Cada letra genera 700 variantes con augmentación compuesta: jitter
        por dedo (proporciones y ángulos articulares), rotación global
        moderada, cizalla y ruido en dos niveles. Antes eran 180 muestras
        rígidas por letra: el modelo aprendía solo la geometría exacta de
        la pose de referencia y confundía las letras cuya diferencia es
        sutil (K/V, S/A/T, M/N/Ñ, I/J, R/U, G/Q).
        """
        print("Entrenando el reconocedor de la LSV (solo la primera vez)...")
        rng = np.random.default_rng(42)
        X, y = [], []
        muestras_por_letra = 700

        for indice, letra in enumerate(ALFABETO_LSV):
            base = obtener_puntos_letra(letra)
            muestras = 0
            while muestras < muestras_por_letra:
                variante = self._aumentar_muestra(base, rng)
                rasgos = self.extraer_rasgos(variante)
                if rasgos is not None:
                    X.append(rasgos)
                    y.append(indice)
                    muestras += 1

        self.escalador = StandardScaler()
        X_escalado = self.escalador.fit_transform(np.array(X))

        # n_jobs=1: el entrenamiento corre en un hilo en segundo plano y
        # tarda unos segundos; a cambio el modelo guardado NUNCA despacha
        # joblib/loky en predict_proba() desde el hilo de la interfaz.
        # min_samples_leaf=2 y max_depth=18 controlan el tamaño del .pkl
        # (con árboles completamente libres superaba los 250 MB); la
        # exactitud medida no cambia de forma apreciable.
        self.clasificador = RandomForestClassifier(
            n_estimators=300, max_depth=18, min_samples_leaf=2,
            random_state=42, n_jobs=1)
        self.clasificador.fit(X_escalado, y)
        self.entrenado = True
        self._guardar_modelo()
        print("Entrenamiento del reconocedor LSV completado.")

    @staticmethod
    def _jitter_dedos(puntos, rng, escala_max=0.10, angulo_max=0.09):
        """Varía la longitud y dirección de cada dedo alrededor de su MCP.

        Las manos reales difieren en proporciones y ángulos articulares;
        sin esta variación el modelo solo aprende la geometría rígida de
        la pose de referencia. Los máximos son moderados a propósito:
        no deben invadir la pose de letras vecinas (p. ej. el gancho del
        meñique es lo que distingue la I de la J).
        """
        r = np.array(puntos, dtype=float)
        for mcp, punta in [(1, 4), (5, 8), (9, 12), (13, 16), (17, 20)]:
            escala = rng.uniform(1 - escala_max, 1 + escala_max)
            ang = rng.uniform(-angulo_max, angulo_max)
            c, s = np.cos(ang), np.sin(ang)
            for j in range(mcp + 1, punta + 1):
                v = (r[j, :2] - r[mcp, :2]) * escala
                r[j, 0] = r[mcp, 0] + c * v[0] - s * v[1]
                r[j, 1] = r[mcp, 1] + s * v[0] + c * v[1]
                r[j, 2] = r[mcp, 2] + (r[j, 2] - r[mcp, 2]) * escala
        return r

    @staticmethod
    def _cizalla(puntos, rng, maximo=0.05):
        """Cizalla sutil en el plano de la imagen (simula la perspectiva)."""
        r = np.array(puntos, dtype=float)
        s1, s2 = rng.uniform(-maximo, maximo), rng.uniform(-maximo, maximo)
        x, y = r[:, 0].copy(), r[:, 1].copy()
        r[:, 0] = x + s1 * y
        r[:, 1] = y + s2 * x
        return r

    def _aumentar_muestra(self, base, rng):
        """Pipeline de augmentación para una pose de referencia.

        Tres tramos: prototipos limpios (anclan el centro de cada clase),
        jitter estándar (variaciación típica entre manos) y jitter ampliado
        (cierra la brecha con las manos menos cuidadas al deletrear, sin
        llegar a los extremos que destruirían la identidad de la letra).
        """
        u = rng.random()
        if u < 0.50:
            v = self._jitter_dedos(base, rng)
        elif u < 0.80:
            v = self._jitter_dedos(base, rng, escala_max=0.14,
                                   angulo_max=0.15)
        else:
            v = np.array(base, dtype=float)
        # La rotación global se mantiene moderada (±0.35 rad) porque la
        # orientación ES parte del significado de G/Q, K/P, H y L:
        # ampliarla haría solaparse las nubes de G y Q (son la misma
        # forma girada 45 grados).
        v = self._rotar(v, rng.uniform(-0.35, 0.35))
        if rng.random() < 0.5:
            v = self._cizalla(v, rng)
        # Mezcla de muestras limpias y difíciles (ruido alto en 1 de cada 4)
        sigma = 0.03 if rng.random() < 0.25 else 0.015
        return v + rng.normal(0, sigma, v.shape)

    @staticmethod
    def _rotar(puntos, angulo):
        """Rota las coordenadas (x, y) alrededor de la muñeca."""
        r = np.array(puntos, dtype=float)
        c, s = np.cos(angulo), np.sin(angulo)
        rot = np.array([[c, -s], [s, c]])
        r[:, :2] = (rot @ r[:, :2].T).T
        return r

    # ------------------------------------------------------------------
    # Rasgos geométricos (v2: 113 rasgos, todos en el plano x-y)
    # ------------------------------------------------------------------
    @staticmethod
    def extraer_rasgos(puntos):
        """Extrae rasgos geométricos invariantes a escala y posición.

        La coordenada z de MediaPipe NO se usa en ningún rasgo: su signo
        depende de qué cara de la mano mira a la cámara (palma o dorso) y
        varía entre fotogramas, de modo que entrenar con ella introduciría
        errores sistemáticos con manos reales.
        """
        if puntos is None or len(puntos) != 21:
            return None
        lm = np.asarray(puntos, dtype=float)
        if lm.ndim != 2 or lm.shape[1] < 2:
            return None

        norm = lm - lm[0]  # origen en la muñeca
        escala = np.linalg.norm(norm[9]) + 1e-8
        norm = norm / escala
        xy = norm[:, :2]

        def dist(a, b):
            return float(np.linalg.norm(xy[a] - xy[b]))

        def angulo(va, vb):
            na = np.linalg.norm(va) + 1e-8
            nb = np.linalg.norm(vb) + 1e-8
            cos = float(np.dot(va, vb) / (na * nb))
            return float(np.arccos(np.clip(cos, -1.0, 1.0)))

        rasgos = []

        # 1) Coordenadas normalizadas (42)
        for i in range(21):
            rasgos.extend([norm[i][0], norm[i][1]])

        # 2) Longitudes por dedo: MCP→PIP, PIP→punta y MCP→punta (15)
        for mcp, pip, punta in [(2, 3, 4), (5, 6, 8), (9, 10, 12),
                                (13, 14, 16), (17, 18, 20)]:
            rasgos.append(dist(mcp, pip))
            rasgos.append(dist(pip, punta))
            rasgos.append(dist(mcp, punta))

        # 3) Pulgar↔cada punta, cada falange media y cada nudillo (12)
        #    Es el bloque que separa K de V, S de A/T y M de N.
        for j in (8, 12, 16, 20):
            rasgos.append(dist(4, j))
        for j in (7, 11, 15, 19):
            rasgos.append(dist(4, j))
        for j in (5, 9, 13, 17):
            rasgos.append(dist(4, j))

        # 4) Puntas entre sí (6) y falanges medias entre sí (6):
        #    separación de dedos y cruce índice-medio (R/U/V/K)
        for a, b in [(8, 12), (8, 16), (8, 20),
                     (12, 16), (12, 20), (16, 20)]:
            rasgos.append(dist(a, b))
        for a, b in [(7, 11), (7, 15), (7, 19),
                     (11, 15), (11, 19), (15, 19)]:
            rasgos.append(dist(a, b))

        # 5) Nudillos adyacentes (3) y ancho de la palma (1)
        for a, b in [(5, 9), (9, 13), (13, 17)]:
            rasgos.append(dist(a, b))
        rasgos.append(dist(0, 17))

        # 6) Punta↔muñeca (5)
        for punta in (4, 8, 12, 16, 20):
            rasgos.append(float(np.linalg.norm(xy[punta])))

        # 7) Curvatura por dedo en las dos articulaciones (10)
        for mcp, pip, punta in [(1, 2, 4), (5, 6, 8), (9, 10, 12),
                                (13, 14, 16), (17, 18, 20)]:
            rasgos.append(angulo(xy[mcp] - xy[0], xy[pip] - xy[mcp]))
            rasgos.append(angulo(xy[pip] - xy[mcp], xy[punta] - xy[pip]))

        # 8) Dirección de cada dedo respecto al eje de la palma (5).
        #    Invariante a la rotación global: separa G/Q/P/K/D/Z/H/L.
        eje = xy[9] - xy[0]
        for mcp, punta in [(1, 4), (5, 8), (9, 12), (13, 16), (17, 20)]:
            rasgos.append(angulo(eje, xy[punta] - xy[mcp]))

        # 9) Abertura entre dedos contiguos (4)
        direcciones = [xy[4] - xy[1], xy[8] - xy[5], xy[12] - xy[9],
                       xy[16] - xy[13], xy[20] - xy[17]]
        for i in range(4):
            rasgos.append(angulo(direcciones[i], direcciones[i + 1]))

        # 10) Cruce índice↔medio: ángulo entre el segmento de falanges
        #     medias y el de puntas (R ≈ 180°, U/V ≈ 0°) (1)
        rasgos.append(angulo(xy[11] - xy[7], xy[12] - xy[8]))

        # 11) Eje de la palma (2) y círculo pulgar-índice (1)
        rasgos.extend([eje[0], eje[1]])
        rasgos.append(dist(4, 8))

        return np.array(rasgos)

    # ------------------------------------------------------------------
    # Predicción
    # ------------------------------------------------------------------
    def _probas_sin_paralelo(self, X):
        """Promedia las probabilidades de los 80 árboles SIN joblib.

        RandomForestClassifier.predict_proba() ejecuta su bucle de árboles
        dentro de joblib.Parallel (con procesos loky en scikit-learn < 1.5).
        Se le llama ~25 veces por segundo desde el hilo de la interfaz; si
        un despacho se estancaba, Parallel._retrieve esperaba SIN límite de
        tiempo (time.sleep(0.01) en bucle) y la ventana quedaba "No
        responde". Este método hace internamente lo mismo que predict_proba
        (promedio de árboles), pero 100 % en el proceso actual y en ~1-2 ms.
        Si sklearn cambiara sus atributos internos, hay respaldo con
        predict_proba (con n_jobs=1 forzado tras la carga).
        """
        try:
            estimadores = self.clasificador.estimators_
            total = None
            for arbol in estimadores:
                p = arbol.predict_proba(X)
                if p.ndim == 1:               # árbol binario (caso 2 clases)
                    p = p.reshape(1, -1)
                if total is None:
                    total = np.zeros((X.shape[0], len(self.clasificador.classes_)),
                                     dtype=np.float64)
                if p.shape[1] != total.shape[1]:
                    raise ValueError("forma inesperada del árbol")
                total += p
            return total / len(estimadores)
        except Exception:
            return self.clasificador.predict_proba(X)

    def predecir(self, puntos):
        """Devuelve (letra, confianza) a partir de los puntos de la mano."""
        if not self.entrenado or puntos is None:
            return None, 0.0
        try:
            rasgos = self.extraer_rasgos(puntos)
            if rasgos is None:
                return None, 0.0
            rasgos_escalados = self.escalador.transform(rasgos.reshape(1, -1))
            # CRÍTICO: nunca llamar predict_proba() directamente aquí (bucle
            # de la interfaz): usar el promedio directo de árboles, que no
            # pasa por joblib (ver _probas_sin_paralelo).
            probas = self._probas_sin_paralelo(rasgos_escalados)[0]
            mejor = int(np.argmax(probas))
            letra = ALFABETO_LSV[self.clasificador.classes_[mejor]]
            return letra, float(probas[mejor])
        except Exception:
            return None, 0.0

    def predecir_fotograma(self, fotograma):
        """Procesa un fotograma y devuelve (fotograma, letra, confianza, puntos).

        Tras liberar() (apagado de la aplicación) devuelve valores neutros:
        el bucle de la interfaz puede estar en plena ronda y debe terminar
        sin excepciones en mitad del cierre.
        """
        if self._liberado:
            return fotograma, None, 0.0, None
        fotograma, puntos = self.detector.detectar(fotograma, dibujar=True)
        if puntos:
            letra, confianza = self.predecir(puntos)
            return fotograma, letra, confianza, puntos
        return fotograma, None, 0.0, None

    def liberar(self):
        """Libera recursos. Idempotente y sin bloqueos indefinidos.

        Devuelve True si el cierre interno terminó de forma limpia y False
        si hubo que abandonarlo por tiempo (el close() de MediaPipe se
        quedó colgado: ver DetectorManos.liberar). En ese caso la
        aplicación debe terminar el proceso de inmediato (main.py) para
        no colgarse después en el apagado de los hilos internos.
        """
        if self._liberado:
            return self.cierre_limpio
        self._liberado = True
        if self._detector is not None:
            try:
                self.cierre_limpio = bool(self._detector.liberar())
            except Exception:
                self.cierre_limpio = False
        self._detector = None
        return self.cierre_limpio