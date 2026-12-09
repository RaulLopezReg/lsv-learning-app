# -*- coding: utf-8 -*-
"""
Constantes y configuración global de "Aprendo LSV".
Aplicación educativa para la enseñanza de la Lengua de Señas Venezolana (LSV).
"""

import os

# ------------------------------------------------------------------
# Rutas del proyecto
# ------------------------------------------------------------------
DIR_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR_MODELOS = os.path.join(DIR_BASE, "modelos")
DIR_DATOS = os.path.join(DIR_BASE, "datos")
DIR_GIFS = os.path.join(DIR_DATOS, "gifs")   # animaciones de referencia (opcional)
ARCHIVO_CONOCIMIENTO_CHATBOT = os.path.join(DIR_DATOS, "base_conocimiento_lsv.json")
ARCHIVO_BASE_DATOS = os.path.join(DIR_DATOS, "lsv_frases.db")

# ------------------------------------------------------------------
# Alfabeto dactilológico de la LSV (27 letras, incluye la Ñ)
# ------------------------------------------------------------------
ALFABETO_LSV = list("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ")

# Dígrafos que se enseñan en el tutorial (no participan en los módulos de práctica)
DIGRAFOS_LSV = ["CH", "LL"]

# Caracteres permitidos en las frases de «Aprender frases»
CARACTERES_VALIDOS = set("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ ")

# ------------------------------------------------------------------
# Niveles de dificultad
# ------------------------------------------------------------------
NIVELES_DIFICULTAD = ["Fácil", "Normal", "Difícil"]

# ------------------------------------------------------------------
# Validación de las frases de «Aprender frases»
# ------------------------------------------------------------------
# Longitud MÍNIMA y MÁXIMA por dificultad, en caracteres del texto normalizado
# (mayúsculas y espacios simples; los espacios entre palabras SÍ cuentan).
# Reglas: Fácil 1–7, Normal 8–20, Difícil 21–50.
MINIMOS_CARACTERES_FRASE = {"Fácil": 1, "Normal": 8, "Difícil": 21}
LIMITES_CARACTERES_FRASE = {"Fácil": 7, "Normal": 20, "Difícil": 50}
MIN_CARACTERES_FRASE = 1

# ------------------------------------------------------------------
# Credenciales y cuentas
# ------------------------------------------------------------------
# Contraseña INICIAL del administrador: en el primer arranque se guarda
# HASHEADA (PBKDF2, como las cuentas de estudiantes) en la base de datos
# y desde entonces se gestiona desde el Panel de administración
# («Usuarios registrados» → «Contraseña del administrador»).
# La variable de entorno LSV_ADMIN_PASS permite fijarla o reiniciarla en
# instalaciones compartidas (p. ej., un laboratorio escolar): mientras
# esté definida, esa contraseña se impone en cada arranque y el panel
# no permite cambiarla.
USUARIO_ADMIN = os.environ.get("LSV_ADMIN_USER", "admin")
CLAVE_ADMIN = os.environ.get("LSV_ADMIN_PASS", "admin123")   # solo semilla

# Política de cuentas de estudiantes
MIN_CARACTERES_USUARIO = 3      # nombre de usuario: mínimo
MAX_CARACTERES_USUARIO = 20     # nombre de usuario: máximo
MIN_CARACTERES_CLAVE = 4        # contraseña: mínimo
# Nombres que no pueden registrarse (evitan confusiones con el rol admin
# o con los registros históricos «Anónimo»/«Estudiante» del ranking)
NOMBRES_RESERVADOS = ("admin", "administrador", "anonimo", "anónimo",
                      "estudiante")

# ------------------------------------------------------------------
# Configuración de la cámara
# ------------------------------------------------------------------
CAMARA_ANCHO = 640
CAMARA_ALTO = 480

# ------------------------------------------------------------------
# Configuración del reconocimiento de manos
# ------------------------------------------------------------------
MAX_NUM_MANOS = 1
CONFIANZA_DETECCION_MIN = 0.7
CONFIANZA_SEGUIMIENTO_MIN = 0.5

# ------------------------------------------------------------------
# Paleta de colores de la interfaz
# ------------------------------------------------------------------
COLORES = {
    "primario": "#2457C5",        # Azul principal
    "primario_oscuro": "#1A3F8F",
    "exito": "#1E8E3E",           # Verde (aciertos)
    "acento": "#E8A020",          # Ámbar (avisos)
    "peligro": "#C53030",         # Rojo (errores)
    "oscuro": "#10203A",          # Azul noche (barra lateral)
    "claro": "#EEF2F7",           # Fondo claro
    "blanco": "#FFFFFF",
    "borde": "#D6DEE8",
    "texto_oscuro": "#182230",
    "texto_claro": "#5B6B7F",
}