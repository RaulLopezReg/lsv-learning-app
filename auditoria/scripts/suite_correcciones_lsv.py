# -*- coding: utf-8 -*-
"""Suite de regresión de las correcciones aplicadas a «Aprendo LSV».

Cubre los defectos corregidos tras la auditoría:

  * Reconocedor v2: 27/27 en poses limpias y exactitud por letra con
    augmentación realista (K, Z, S, T, M, N incluidas).
  * MED-1: la seña sostenida se confirma UNA sola vez (se ejecuta el
    código real de ambas pantallas con dependencias sustituidas).
  * MED-2: saludos/despedidas por palabras completas (no subcadenas).
  * LEV-1: búsqueda del chatbot por cobertura de palabras.
  * LEV-3: dibujo de la Ñ sobre fotogramas OpenCV.
  * LEV-5: contraseña del administrador hasheada (PBKDF2) y cambiable.
  * LEV-7: verificación de integridad SHA-256 de los modelos.

Uso:
    python suite_correcciones_lsv.py
"""

import json
import os
import shutil
import sys
import tempfile
import time as _time

# Raíz del proyecto (este archivo vive en <proyecto>/scripts/)
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

RESULTADOS = []


def prueba(nombre):
    def decorador(f):
        try:
            f()
            RESULTADOS.append((nombre, "OK", ""))
        except Exception as e:
            RESULTADOS.append((nombre, "FALLO", f"{type(e).__name__}: {e}"))
    return decorador


# ======================================================================
# 1. Reconocedor v2 (sin cámara)
# ======================================================================
from reconocimiento.poses_lsv import obtener_puntos_letra  # noqa: E402
from reconocimiento.reconocedor_lsv import ReconocedorLSV  # noqa: E402
from utilidades.constantes import ALFABETO_LSV  # noqa: E402

rec = ReconocedorLSV()


@prueba("Reconocedor: 27/27 en poses limpias de referencia")
def _():
    assert rec.entrenado, "el modelo no quedó entrenado"
    fallos = [(letra, rec.predecir(obtener_puntos_letra(letra)))
              for letra in ALFABETO_LSV]
    mal = [(letra, pred) for letra, (pred, _) in fallos if pred != letra]
    assert not mal, f"confusiones en pose limpia: {mal}"


@prueba("Reconocedor: confianza media alta en poses limpias")
def _():
    confs = [rec.predecir(obtener_puntos_letra(letra))[1]
             for letra in ALFABETO_LSV]
    media = float(np.mean(confs))
    print(f"    → confianza media: {media:.3f} (mínima {min(confs):.2f})")
    assert media >= 0.9, f"confianza media baja: {media:.3f}"


@prueba("Reconocedor: exactitud >= 95% con jitter realista (todas las letras)")
def _():
    from banco_letras import evaluar  # reutiliza el generador del banco
    resumen, _ = evaluar(rec, "realista", 60, seed=777)
    print(f"    → exactitud global: {resumen['exactitud_global']:.1%}")
    letras_usuario = {k: resumen["exactitud_por_letra"][k] for k in "KZST"}
    print(f"    → K/Z/S/T: {letras_usuario}")
    assert resumen["exactitud_global"] >= 0.95, \
        f"exactitud realista baja: {resumen['exactitud_global']:.1%}"
    for letra in "KZST":
        assert letras_usuario[letra] >= 0.85, \
            f"letra {letra} por debajo del 85%: {letras_usuario[letra]:.0%}"


@prueba("Reconocedor: modelo en disco pasa la suma de integridad")
def _():
    assert rec._digest_valido(rec.ruta_modelo), "digest del clasificador"
    assert rec._digest_valido(rec.ruta_escalador), "digest del escalador"


@prueba("LEV-7: un .pkl alterado falla la verificación")
def _():
    tmp = tempfile.mkdtemp()
    try:
        copia = os.path.join(tmp, "clasificador_lsv.pkl")
        shutil.copy(rec.ruta_modelo, copia)
        with open(copia + ".sha256", "w", encoding="utf-8") as f:
            f.write(rec._digest_archivo(copia))
        assert rec._digest_valido(copia), "la copia íntegra debería pasar"
        with open(copia, "r+b") as f:
            f.seek(512)
            byte = f.read(1)
            f.seek(512)
            f.write(bytes([byte[0] ^ 0xFF]))
        assert not rec._digest_valido(copia), \
            "un archivo alterado NO debería pasar la suma"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ======================================================================
# 2. MED-1: la seña sostenida se confirma UNA sola vez
#    (se ejecuta el código real de las pantallas, con dependencias
#     de la interfaz sustituidas por stubs)
# ======================================================================
class _Etiqueta:
    def config(self, **kw):
        pass


class _App:
    cargando_reconocedor = False
    error_reconocedor = None

    def __init__(self, guion):
        self.reconocedor = _ReconocedorGuion(guion)


class _ReconocedorGuion:
    """Devuelve (letra, confianza) programadas para cada fotograma."""

    def __init__(self, guion):
        self.guion = guion
        self.indice = 0

    def predecir_fotograma(self, fotograma):
        letra, confianza = self.guion[self.indice]
        self.indice += 1
        return fotograma, letra, confianza, None


class _Reloj:
    """time.time() programado por fotograma."""

    def __init__(self, instantes):
        self.instantes = instantes
        self.indice = 0

    def time(self):
        t = self.instantes[self.indice]
        self.indice += 1
        return t


def _escenario_med1(clase_pantalla, modulo):
    """Sostiene A, espera, sostiene más, cambia a B, baja la mano y repite A.

    Antes de la corrección, mantener A durante 3,5 s disparaba
    _procesar_letra_detectada('A') tres veces (una por segundo).
    Ahora debe dispararse UNA vez hasta que la mano cambie o se pierda.
    """
    guion = [("A", 0.90),   # t=0.0  aparece A
             ("A", 0.90),   # t=1.1  cumple el segundo → procesa A (1.ª vez)
             ("A", 0.90),   # t=2.2  sigue sostenida → NO reprocesa
             ("A", 0.90),   # t=3.5  sigue sostenida → NO reprocesa
             ("B", 0.90),   # t=4.0  seña nueva → reinicia el reloj
             ("B", 0.90),   # t=5.2  cumple el segundo → procesa B
             (None, 0.0),   # t=6.0  baja la mano → reinicia todo
             ("A", 0.90),   # t=6.5  vuelve a aparecer A
             ("A", 0.90)]   # t=7.7  cumple el segundo → procesa A otra vez
    instantes = [0.0, 1.1, 2.2, 3.5, 4.0, 5.2, 6.0, 6.5, 7.7]

    pantalla = clase_pantalla.__new__(clase_pantalla)
    pantalla.app = _App(guion)
    pantalla.etiqueta_resultado = _Etiqueta()
    pantalla.juego_activo = True
    pantalla.practica_activa = True
    pantalla.letra_actual = "A"          # pantalla de letras lo lee directo
    pantalla.letra_sostenida = None
    pantalla.inicio_sostenimiento = None
    pantalla.letra_confirmada = False

    procesadas = []
    pantalla._procesar_letra_detectada = procesadas.append
    pantalla._mostrar_video = lambda fotograma: None
    pantalla._dibujar_barra = lambda fotograma, fr, color: None
    pantalla._letra_objetivo = lambda: "A"

    reloj_original = modulo.time
    modulo.time = _Reloj(instantes)
    fotograma = np.zeros((120, 160, 3), dtype=np.uint8)
    try:
        for _ in guion:
            pantalla._procesar_fotograma(fotograma)
    finally:
        modulo.time = reloj_original

    return procesadas


@prueba("MED-1 (pantalla frases): la seña se cuenta UNA sola vez")
def _():
    from gui.pantallas import pantalla_juego
    procesadas = _escenario_med1(pantalla_juego.PantallaJuego,
                                 pantalla_juego)
    print(f"    → letras procesadas: {procesadas}")
    assert procesadas == ["A", "B", "A"], \
        f"esperaba [A, B, A] (una por seña), llegó {procesadas}"


@prueba("MED-1 (pantalla letras): la seña se cuenta UNA sola vez")
def _():
    from gui.pantallas import pantalla_letras
    procesadas = _escenario_med1(pantalla_letras.PantallaLetras,
                                 pantalla_letras)
    print(f"    → letras procesadas: {procesadas}")
    assert procesadas == ["A", "B", "A"], \
        f"esperaba [A, B, A] (una por seña), llegó {procesadas}"


# ======================================================================
# 3. MED-2 + LEV-1: chatbot
# ======================================================================
from chatbot.bot_lsv import BotLSV  # noqa: E402

bot = BotLSV()


def _es_saludo(mensaje):
    return bot._es_saludo(mensaje)


@prueba("MED-2: «separar» NO es un saludo (contiene «epa»)")
def _():
    r = bot.get_respuesta("separar")
    assert "asistente de LSV" not in r, f"«separar» recibió el saludo: {r[:50]}"


@prueba("MED-2: «holanda» NO es un saludo (empieza por «hola»)")
def _():
    assert not _es_saludo("holanda"), "«holanda» marcado como saludo"


@prueba("MED-2: saludos legítimos siguen funcionando")
def _():
    for mensaje in ("hola", "epa", "que tal", "buenos dias",
                    "buenas tardes", "hey hola", "buenos dias, me llamo ana"):
        normalizado = bot._es_saludo  # se prueba la detección pura
        assert normalizado(mensaje.replace(",", "").strip()), \
            f"«{mensaje}» debería ser saludo"


@prueba("MED-2: despedidas legítimas y preguntas con «adios»")
def _():
    assert bot._es_despedida("chao"), "«chao» debería ser despedida"
    assert bot._es_despedida("me voy a dormir"), "«me voy» al inicio"
    assert bot._es_despedida("muchas gracias por todo, nos vemos"), \
        "«nos vemos» al final de una frase larga"
    assert not bot._es_despedida("que significa adios"), \
        "una pregunta no es despedida"
    assert not bot._es_despedida("donde nos vemos manana"), \
        "una pregunta no es despedida"


@prueba("LEV-1: «quien usa la lsv en venezuela» responde lo pertinente")
def _():
    r = bot.get_respuesta("¿Quién usa la LSV en Venezuela?")
    assert "personas sordas" in r.lower(), f"respuesta inesperada: {r[:80]}"


@prueba("LEV-1: consultas cortas («lsv», «gracias») no caen al fallback")
def _():
    for consulta in ("lsv", "gracias", "dactilologia"):
        r = bot.get_respuesta(consulta)
        assert "No estoy seguro" not in r, \
            f"«{consulta}» cayó al fallback: {r[:60]}"


@prueba("Bot: la base de conocimiento del JSON está actualizada")
def _():
    from utilidades.constantes import ARCHIVO_CONOCIMIENTO_CHATBOT
    ruta = ARCHIVO_CONOCIMIENTO_CHATBOT
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    texto = " ".join(str(v) for v in datos.values())
    assert "contraseña de siempre" not in texto, \
        "el JSON aún dice que el admin usa una contraseña fija"


# ======================================================================
# 4. LEV-3: texto con Ñ sobre fotogramas OpenCV
# ======================================================================
@prueba("LEV-3: poner_texto dibuja «Meta: Ñ» sin errores")
def _():
    from utilidades.texto_cv import poner_texto
    fotograma = np.zeros((60, 220, 3), dtype=np.uint8)
    poner_texto(fotograma, "Meta: Ñ", (10, 40), escala=0.8,
                color=(255, 255, 255), grosor=2)
    assert fotograma.sum() > 0, "no se dibujó nada"
    # La versión con acentos tampoco debe fallar (á → a)
    poner_texto(fotograma, "Días de práctica: AÁEÉÑñ", (10, 25))


@prueba("LEV-3: _preparar conserva la Ñ y de-acenta las vocales")
def _():
    from utilidades.texto_cv import _preparar
    assert _preparar("áéíóú ñ ÁÉÍÓÚ Ñ") == "aeiou ñ AEIOU Ñ"


# ======================================================================
# 5. LEV-5: cuenta del administrador (PBKDF2 en la base de datos)
# ======================================================================
from base_datos.gestor_bd import GestorBD  # noqa: E402

db = GestorBD()


@prueba("LEV-5: el admin autentica con PBKDF2 (semilla inicial)")
def _():
    assert db.autenticar_admin("admin123"), "la semilla inicial no autentica"
    assert not db.autenticar_admin("otra-clave"), "aceptó una clave falsa"
    assert not db.autenticar_admin(""), "aceptó clave vacía"


@prueba("LEV-5: cambiar la contraseña del admin (y restaurarla)")
def _():
    ok, mensaje = db.cambiar_clave_admin("admin123", "temporal99")
    assert ok, f"no permitió cambiar: {mensaje}"
    assert db.autenticar_admin("temporal99"), "la clave nueva no autentica"
    assert not db.autenticar_admin("admin123"), "la clave vieja sigue viva"
    # Clave actual incorrecta → rechazo
    ok, _ = db.cambiar_clave_admin("incorrecta", "loquesea1")
    assert not ok, "aceptó cambiar con la clave actual equivocada"
    # Restaurar la semilla para no sorprender al usuario final
    ok, _ = db.cambiar_clave_admin("temporal99", "admin123")
    assert ok and db.autenticar_admin("admin123"), "no se pudo restaurar"


@prueba("LEV-5: la contraseña no está en texto plano en la base")
def _():
    import sqlite3
    from utilidades.constantes import ARCHIVO_BASE_DATOS
    con = sqlite3.connect(ARCHIVO_BASE_DATOS)
    try:
        fila = con.execute(
            "SELECT hash_contrasena, salt FROM admin WHERE id = 1").fetchone()
    finally:
        con.close()
    assert fila and fila[0] and fila[1], "no hay registro del admin"
    assert "admin123" not in fila[0], "¡la contraseña está en texto plano!"


# ======================================================================
# Resumen
# ======================================================================
print()
print("=" * 78)
fallos = 0
for nombre, estado, detalle in RESULTADOS:
    marca = "OK" if estado == "OK" else "X "
    if estado == "FALLO":
        fallos += 1
    print(f"  {marca} [{estado:^5}] {nombre}" +
          (f"\n           > {detalle}" if detalle else ""))
print("=" * 78)
print(f"  Total: {len(RESULTADOS)} pruebas · {fallos} fallos · "
      f"{_time.strftime('%H:%M:%S')}")
sys.exit(1 if fallos else 0)
