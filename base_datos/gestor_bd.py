# -*- coding: utf-8 -*-
"""
Gestor de la base de datos SQLite: frases de «Aprender frases»,
puntuaciones (ranking) y usuarios registrados.

Cuentas de estudiantes:
  * Cada usuario se registra con un nombre ÚNICO (comparación sin distinción
    de mayúsculas) y una contraseña guardada como hash PBKDF2-HMAC-SHA256
    con salt aleatorio por usuario (nunca en texto plano).

Cuenta del administrador (LEV-5):
  * Vive en su PROPIA tabla («admin», una sola fila), separada de las
    cuentas de estudiantes, para que no pueda eliminarse desde el panel.
  * La contraseña también se guarda como hash PBKDF2. La constante
    CLAVE_ADMIN (configurable con la variable de entorno LSV_ADMIN_PASS)
    actúa solo de semilla inicial; después se cambia desde el Panel de
    administración.
"""

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime

from utilidades.constantes import (
    ARCHIVO_BASE_DATOS, CARACTERES_VALIDOS, CLAVE_ADMIN,
    LIMITES_CARACTERES_FRASE, MAX_CARACTERES_USUARIO,
    MIN_CARACTERES_CLAVE, MIN_CARACTERES_FRASE, MIN_CARACTERES_USUARIO,
    MINIMOS_CARACTERES_FRASE,
    NIVELES_DIFICULTAD, NOMBRES_RESERVADOS,
)

# Coste del derivado de clave: ~50 ms por login, imperceptible en el uso
# de escritorio pero suficiente para frenar ataques de fuerza bruta.
ITERACIONES_PBKDF2 = 100_000

# Frases iniciales en español, con contexto venezolano y la letra Ñ
FRASES_INICIALES = [
    ("HOLA", "Fácil", "Saludo básico"),
    ("GRACIAS", "Fácil", "Se dice al recibir algo"),
    ("SI", "Fácil", "Palabra para afirmar"),
    ("NO", "Fácil", "Palabra para negar"),
    ("AMIGO", "Fácil", "Persona de confianza"),
    ("CASA", "Fácil", "Lugar donde vivimos"),
    ("AGUA", "Fácil", "Líquido que bebemos"),
    ("GATO", "Fácil", "Animal doméstico que maúlla"),
    ("PAZ", "Fácil", "Valor que compartimos"),
    ("FAMILIA", "Fácil", "Nuestro grupo de origen"),
    ("BUENOS DIAS", "Normal", "Saludo para la mañana"),
    ("BUENAS NOCHES", "Normal", "Saludo para la tarde-noche"),
    ("COMO ESTAS", "Normal", "Pregunta por el ánimo"),
    ("MUCHAS GRACIAS", "Normal", "Agradecimiento enfático"),
    ("TE QUIERO", "Normal", "Expresión de cariño"),
    ("POR FAVOR", "Normal", "Se usa para pedir"),
    ("DE NADA", "Normal", "Respuesta a «gracias»"),
    ("ME LLAMO ANA", "Normal", "Presentarse"),
    ("HASTA MAÑANA", "Normal", "Despedida con la letra Ñ"),
    ("VENEZUELA", "Normal", "País donde se usa la LSV"),
    ("ME GUSTA APRENDER LA LSV", "Difícil", "Sobre esta aplicación"),
    ("LA NIÑA ESTA FELIZ", "Difícil", "Incluye la letra Ñ"),
    ("MI MAMA ME ENSEÑA MUCHO", "Difícil", "Frase con la letra Ñ"),
    ("VENEZUELA ES MI PAIS", "Difícil", "Orgullo venezolano"),
    ("LAS SEÑAS SON LENGUA", "Difícil", "Idea clave de la LSV"),
    ("APRENDER SEÑAS ES HERMOSO", "Difícil", "Motivación"),
]


class GestorBD:
    """Operaciones CRUD sobre frases, puntuaciones y ranking."""

    def __init__(self):
        os.makedirs(os.path.dirname(ARCHIVO_BASE_DATOS), exist_ok=True)
        self._crear_tablas()
        self._migrar()
        self._sembrar_datos()
        self._sanear_frases()
        self._asegurar_admin()

    def _conectar(self):
        con = sqlite3.connect(ARCHIVO_BASE_DATOS)
        con.row_factory = sqlite3.Row
        return con

    def _crear_tablas(self):
        con = self._conectar()
        try:
            con.execute("""CREATE TABLE IF NOT EXISTS frases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                texto TEXT NOT NULL,
                dificultad TEXT NOT NULL,
                pista TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS puntajes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                frase_id INTEGER,
                texto TEXT NOT NULL,
                dificultad TEXT NOT NULL,
                completada INTEGER NOT NULL,
                tiempo INTEGER NOT NULL,
                errores INTEGER NOT NULL,
                fecha TEXT NOT NULL,
                jugador TEXT DEFAULT '')""")
            con.execute("""CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
                hash_contrasena TEXT NOT NULL,
                salt TEXT NOT NULL,
                fecha_registro TEXT NOT NULL)""")
            # Cuenta del administrador: tabla aparte, una sola fila (LEV-5).
            con.execute("""CREATE TABLE IF NOT EXISTS admin (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                hash_contrasena TEXT NOT NULL,
                salt TEXT NOT NULL)""")
            con.commit()
        finally:
            con.close()

    def _migrar(self):
        """Migraciones idempotentes para bases de datos de versiones anteriores.

        La columna «jugador» se agregó con el sistema de ranking. En bases
        creadas antes de esa versión, ALTER TABLE la añade sin perder datos;
        en bases nuevas (donde CREATE TABLE ya la incluye) no hace nada.
        """
        con = self._conectar()
        try:
            columnas = {fila["name"] for fila in
                        con.execute("PRAGMA table_info(puntajes)").fetchall()}
            if "jugador" not in columnas:
                con.execute("ALTER TABLE puntajes ADD COLUMN jugador TEXT DEFAULT ''")
                con.commit()
        finally:
            con.close()

    def _sembrar_datos(self):
        con = self._conectar()
        try:
            total = con.execute("SELECT COUNT(*) FROM frases").fetchone()[0]
            if total == 0:
                con.executemany(
                    "INSERT INTO frases (texto, dificultad, pista) VALUES (?, ?, ?)",
                    FRASES_INICIALES)
                con.commit()
        finally:
            con.close()

    def _asegurar_admin(self):
        """Crea o sincroniza la cuenta del administrador (LEV-5).

        La contraseña se guarda SOLO como hash PBKDF2 con salt aleatorio,
        igual que las cuentas de estudiantes. CLAVE_ADMIN actúa de semilla
        inicial; si se define la variable de entorno LSV_ADMIN_PASS, esa
        contraseña se impone en cada arranque (útil en aulas) y el panel
        de administración no permite cambiarla.
        """
        con = self._conectar()
        try:
            fila = con.execute(
                "SELECT hash_contrasena, salt FROM admin WHERE id = 1").fetchone()
            impuesta = os.environ.get("LSV_ADMIN_PASS") is not None
            if fila is not None:
                if not impuesta:
                    return   # ya existe: la gestiona el Panel de administración
                # ¿La contraseña impuesta ya está vigente?
                intento = self._hashear_clave(CLAVE_ADMIN, fila["salt"])
                if hmac.compare_digest(intento, fila["hash_contrasena"]):
                    return
            salt = secrets.token_hex(16)
            hash_hex = self._hashear_clave(CLAVE_ADMIN, salt)
            if fila is None:
                con.execute(
                    "INSERT INTO admin (id, hash_contrasena, salt) "
                    "VALUES (1, ?, ?)", (hash_hex, salt))
            else:
                con.execute(
                    "UPDATE admin SET hash_contrasena = ?, salt = ? "
                    "WHERE id = 1", (hash_hex, salt))
            con.commit()
        finally:
            con.close()

    def autenticar_admin(self, clave):
        """True si la contraseña del administrador es válida (PBKDF2)."""
        if not clave:
            return False
        con = self._conectar()
        try:
            fila = con.execute(
                "SELECT hash_contrasena, salt FROM admin WHERE id = 1").fetchone()
        finally:
            con.close()
        if fila is None:
            return False
        intento = self._hashear_clave(clave, fila["salt"])
        return hmac.compare_digest(intento, fila["hash_contrasena"])

    def cambiar_clave_admin(self, clave_actual, clave_nueva):
        """Cambia la contraseña del administrador. Devuelve (ok, mensaje)."""
        if os.environ.get("LSV_ADMIN_PASS") is not None:
            return False, ("La contraseña está fijada por la variable de "
                           "entorno LSV_ADMIN_PASS en este equipo.")
        if not self.autenticar_admin(clave_actual):
            return False, "La contraseña actual no es correcta."
        if not clave_nueva or len(clave_nueva) < MIN_CARACTERES_CLAVE:
            return False, (f"La nueva contraseña debe tener al menos "
                           f"{MIN_CARACTERES_CLAVE} caracteres.")
        salt = secrets.token_hex(16)
        hash_hex = self._hashear_clave(clave_nueva, salt)
        con = self._conectar()
        try:
            con.execute(
                "UPDATE admin SET hash_contrasena = ?, salt = ? WHERE id = 1",
                (hash_hex, salt))
            con.commit()
        finally:
            con.close()
        return True, "Contraseña del administrador actualizada."

    # ------------------------------------------------------------------
    # Usuarios registrados (cuentas individuales de estudiantes)
    # ------------------------------------------------------------------
    @staticmethod
    def _hashear_clave(clave, salt):
        """Deriva la clave con PBKDF2-HMAC-SHA256 (salt y hash en hex)."""
        return hashlib.pbkdf2_hmac(
            "sha256", clave.encode("utf-8"), bytes.fromhex(salt),
            ITERACIONES_PBKDF2).hex()

    @staticmethod
    def validar_nombre_usuario(nombre):
        """Normaliza y valida el nombre; lanza ValueError si es inválido."""
        nombre = (nombre or "").strip()
        if not nombre:
            raise ValueError("El nombre de usuario no puede estar vacío.")
        if len(nombre) < MIN_CARACTERES_USUARIO:
            raise ValueError(
                f"El nombre de usuario debe tener al menos "
                f"{MIN_CARACTERES_USUARIO} caracteres.")
        if len(nombre) > MAX_CARACTERES_USUARIO:
            raise ValueError(
                f"El nombre de usuario no puede superar "
                f"{MAX_CARACTERES_USUARIO} caracteres.")
        if any(c.isspace() and c != " " for c in nombre):
            raise ValueError(
                "El nombre de usuario no puede contener saltos de línea "
                "ni tabulaciones.")
        if nombre.lower() in NOMBRES_RESERVADOS:
            raise ValueError(
                "Ese nombre está reservado. Elige un nombre diferente.")
        return nombre

    def registrar_usuario(self, nombre, clave):
        """Crea la cuenta y devuelve dict(id, nombre).

        Lanza ValueError con un mensaje amigable si el nombre es inválido,
        está reservado o ya existe (la unicidad no distingue mayúsculas:
        «ANA» y «ana» son la misma cuenta).
        """
        nombre = self.validar_nombre_usuario(nombre)
        if not clave or len(clave) < MIN_CARACTERES_CLAVE:
            raise ValueError(
                f"La contraseña debe tener al menos "
                f"{MIN_CARACTERES_CLAVE} caracteres.")
        salt = secrets.token_hex(16)
        hash_hex = self._hashear_clave(clave, salt)
        con = self._conectar()
        try:
            try:
                con.execute(
                    """INSERT INTO usuarios
                       (nombre, hash_contrasena, salt, fecha_registro)
                       VALUES (?, ?, ?, ?)""",
                    (nombre, hash_hex, salt,
                     datetime.now().strftime("%Y-%m-%d %H:%M")))
                con.commit()
            except sqlite3.IntegrityError:
                raise ValueError(
                    f"El nombre «{nombre}» ya está registrado. Elige otro.")
            fila = con.execute(
                "SELECT id, nombre FROM usuarios WHERE nombre = ?",
                (nombre,)).fetchone()
            return dict(fila)
        finally:
            con.close()

    def autenticar_usuario(self, nombre, clave):
        """Devuelve dict(id, nombre) si las credenciales son válidas; None si no."""
        nombre = (nombre or "").strip()
        if not nombre or not clave:
            return None
        con = self._conectar()
        try:
            fila = con.execute(
                """SELECT id, nombre, hash_contrasena, salt FROM usuarios
                   WHERE nombre = ?""", (nombre,)).fetchone()
        finally:
            con.close()
        if fila is None:
            return None
        intento = self._hashear_clave(clave, fila["salt"])
        # compare_digest: comparación en tiempo constante (evita fugas de tiempo)
        if hmac.compare_digest(intento, fila["hash_contrasena"]):
            return {"id": fila["id"], "nombre": fila["nombre"]}
        return None

    def usuario_existe(self, nombre):
        """True si ya existe una cuenta con ese nombre (sin mayúsculas/minúsculas)."""
        con = self._conectar()
        try:
            fila = con.execute(
                "SELECT 1 FROM usuarios WHERE nombre = ?",
                ((nombre or "").strip(),)).fetchone()
            return fila is not None
        finally:
            con.close()

    def listar_usuarios(self):
        """Cuentas registradas, ordenadas por nombre (para el panel admin)."""
        con = self._conectar()
        try:
            filas = con.execute(
                """SELECT id, nombre, fecha_registro FROM usuarios
                   ORDER BY nombre COLLATE NOCASE""").fetchall()
            return [dict(f) for f in filas]
        finally:
            con.close()

    def contar_usuarios(self):
        con = self._conectar()
        try:
            return con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        finally:
            con.close()

    def eliminar_usuario(self, usuario_id):
        """Elimina la cuenta indicada. Las marcas del ranking se conservan
        como registro histórico (solo el administrador puede hacerlo)."""
        con = self._conectar()
        try:
            con.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
            con.commit()
            return con.total_changes > 0
        finally:
            con.close()

    # ------------------------------------------------------------------
    # Frases
    # ------------------------------------------------------------------
    # Reglas de validación acordadas con el usuario:
    #   * Sin duplicados (comparación normalizada: mayúsculas y espacios
    #     redundantes no distinguen frases).
    #   * Rangos de longitud por dificultad, contando TODOS los caracteres
    #     del texto normalizado (espacios incluidos):
    #     Fácil 1–7, Normal 8–20, Difícil 21–50.
    @staticmethod
    def _normalizar_frase(texto):
        """Mayúsculas + espacios simples («hola  Mundo » → «HOLA MUNDO»)."""
        return " ".join((texto or "").split()).upper()

    def frase_duplicada(self, texto, excluir_id=None):
        """True si la frase ya existe (comparación normalizada).

        «Hola», «  HOLA  » y «hola» cuentan como la misma frase. Con
        «excluir_id» se ignora esa fila (permite re-guardar una frase
        que se está editando sin cambiar su texto).
        """
        normalizada = self._normalizar_frase(texto)
        if not normalizada:
            return False
        con = self._conectar()
        try:
            filas = con.execute("SELECT id, texto FROM frases").fetchall()
        finally:
            con.close()
        for fila in filas:
            if excluir_id is not None and fila["id"] == excluir_id:
                continue
            if self._normalizar_frase(fila["texto"]) == normalizada:
                return True
        return False

    def _validar_frase(self, texto, dificultad, excluir_id=None):
        """Valida una frase antes de guardarla; devuelve el texto normalizado.

        Lanza ValueError con un mensaje listo para mostrar al usuario:
          * Solo letras A-Z, Ñ y espacios (la dactilología no deletrea
            números ni acentos).
          * Dentro del rango de caracteres de la dificultad.
          * Sin duplicados (comparación normalizada).
        """
        texto = self._normalizar_frase(texto)
        if not texto:
            raise ValueError("Escribe el texto de la frase.")
        if not all(c in CARACTERES_VALIDOS for c in texto):
            raise ValueError(
                "La frase solo puede contener letras de la A a la Z "
                "(incluida la Ñ) y espacios.\nNo se permiten números ni "
                "tildes: la dactilología no deletrea acentos.")
        if dificultad not in NIVELES_DIFICULTAD:
            raise ValueError("La dificultad debe ser Fácil, Normal o Difícil.")
        if len(texto) < MIN_CARACTERES_FRASE:
            raise ValueError(
                f"La frase debe tener al menos {MIN_CARACTERES_FRASE} "
                "carácter.")
        minimo = MINIMOS_CARACTERES_FRASE[dificultad]
        limite = LIMITES_CARACTERES_FRASE[dificultad]
        if len(texto) < minimo:
            raise ValueError(
                f"Las frases «{dificultad}» deben tener al menos "
                f"{minimo} caracteres (espacios incluidos).")
        if len(texto) > limite:
            raise ValueError(
                f"«{texto}» tiene {len(texto)} caracteres y las frases "
                f"«{dificultad}» admiten como máximo {limite} "
                "(espacios incluidos).")
        if self.frase_duplicada(texto, excluir_id=excluir_id):
            raise ValueError(
                f"La frase «{texto}» ya existe en la base de datos: "
                "las frases no pueden repetirse.")
        return texto

    def _sanear_frases(self):
        """Normaliza y depura las frases de bases de datos anteriores.

        Antes de esta versión el panel de administración aceptaba
        duplicados y frases fuera del rango de su dificultad. Al arrancar
        sobre una base antigua:
          1. Cada texto se normaliza (mayúsculas, espacios simples).
          2. Los duplicados se eliminan (se conserva el de menor ID).
          3. Las frases fuera del rango de su dificultad se reclasifican
             al primer nivel cuyo rango las admite.
        En una base ya válida no se modifica nada. Los cambios se
        informan por consola para dejar constancia.
        """
        con = self._conectar()
        try:
            filas = con.execute(
                "SELECT id, texto, dificultad FROM frases ORDER BY id"
            ).fetchall()
            vistos = {}
            avisos = []
            for fila in filas:
                frase_id = fila["id"]
                texto = self._normalizar_frase(fila["texto"])
                if texto != fila["texto"]:
                    con.execute("UPDATE frases SET texto = ? WHERE id = ?",
                                (texto, frase_id))
                    avisos.append(f"normalizada #{frase_id}: {texto!r}")
                # Duplicados: «filas» llega ordenada por ID, así que el
                # primero que se ve es el que se conserva.
                if texto in vistos:
                    con.execute("DELETE FROM frases WHERE id = ?",
                                (frase_id,))
                    avisos.append(
                        f"eliminada #{frase_id} {texto!r} "
                        f"(duplicaba #{vistos[texto]})")
                    continue
                vistos[texto] = frase_id
                # Reclasificación por longitud
                dificultad = fila["dificultad"]
                if dificultad in LIMITES_CARACTERES_FRASE:
                    longitud = len(texto)
                    minimo = MINIMOS_CARACTERES_FRASE[dificultad]
                    limite = LIMITES_CARACTERES_FRASE[dificultad]
                    if not minimo <= longitud <= limite:
                        nueva = next((
                            n for n in NIVELES_DIFICULTAD
                            if MINIMOS_CARACTERES_FRASE[n] <= longitud
                            <= LIMITES_CARACTERES_FRASE[n]
                        ), None)
                        if nueva is not None:
                            con.execute(
                                "UPDATE frases SET dificultad = ? "
                                "WHERE id = ?", (nueva, frase_id))
                            avisos.append(
                                f"reclasificada #{frase_id} {texto!r}: "
                                f"{dificultad} → {nueva} "
                                f"({longitud} caracteres)")
                        else:
                            print(
                                f"[BD] Aviso: la frase #{frase_id} «{texto}» "
                                "no corresponde a ningún rango de "
                                "dificultad; revísala en el panel de "
                                "administración.")
            # Índice único: la propia base de datos rechaza duplicados
            # exactos (segunda barrera, además de la validación en
            # Python, frente a carreras entre procesos).
            try:
                con.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS "
                    "idx_frases_texto_unico ON frases (texto COLLATE NOCASE)")
            except sqlite3.IntegrityError:
                print("[BD] Aviso: no se pudo crear el índice único de "
                      "frases (quedan duplicados sin resolver).")
            con.commit()
        finally:
            con.close()
        if avisos:
            print("[BD] Saneamiento de frases heredadas:")
            for aviso in avisos:
                print(f"[BD]   {aviso}")

    def obtener_todas_las_frases(self):
        con = self._conectar()
        try:
            filas = con.execute("SELECT * FROM frases ORDER BY id").fetchall()
            return [dict(f) for f in filas]
        finally:
            con.close()

    def obtener_frases_por_dificultad(self, dificultad):
        con = self._conectar()
        try:
            filas = con.execute(
                "SELECT * FROM frases WHERE dificultad = ? ORDER BY id",
                (dificultad,)).fetchall()
            return [dict(f) for f in filas]
        finally:
            con.close()

    def obtener_frase_aleatoria(self, dificultad):
        con = self._conectar()
        try:
            fila = con.execute(
                "SELECT * FROM frases WHERE dificultad = ? ORDER BY RANDOM() LIMIT 1",
                (dificultad,)).fetchone()
            return dict(fila) if fila else None
        finally:
            con.close()

    def contar_por_dificultad(self):
        con = self._conectar()
        try:
            filas = con.execute(
                "SELECT dificultad, COUNT(*) AS n FROM frases GROUP BY dificultad"
            ).fetchall()
            return {f["dificultad"]: f["n"] for f in filas}
        finally:
            con.close()

    def agregar_frase(self, texto, dificultad, pista=None):
        """Inserta una frase VALIDADA; lanza ValueError si no cumple.

        La validación completa (caracteres permitidos, longitud máxima
        según la dificultad, mínimo de caracteres y ausencia de
        duplicados) vive aquí, en la capa de datos, para que se aplique
        sea cual sea el código que llame a este método.
        """
        texto = self._validar_frase(texto, dificultad)
        con = self._conectar()
        try:
            try:
                con.execute(
                    "INSERT INTO frases (texto, dificultad, pista) "
                    "VALUES (?, ?, ?)",
                    (texto, dificultad, pista))
                con.commit()
            except sqlite3.IntegrityError:
                # El índice único detectó el duplicado (p. ej., otra
                # instancia de la aplicación lo insertó primero).
                raise ValueError(
                    f"La frase «{texto}» ya existe en la base de datos: "
                    "las frases no pueden repetirse.") from None
        finally:
            con.close()

    def actualizar_frase(self, frase_id, texto, dificultad, pista):
        """Actualiza una frase VALIDADA; lanza ValueError si no cumple.

        La comprobación de duplicados ignora la propia fila: así se
        pueden guardar cambios de pista o dificultad sin tocar el texto.
        """
        texto = self._validar_frase(texto, dificultad, excluir_id=frase_id)
        con = self._conectar()
        try:
            cursor = con.execute(
                "UPDATE frases SET texto = ?, dificultad = ?, pista = ? "
                "WHERE id = ?",
                (texto, dificultad, pista, frase_id))
            con.commit()
            if cursor.rowcount == 0:
                raise ValueError(
                    "La frase que se intenta actualizar ya no existe.")
        finally:
            con.close()

    def eliminar_frase(self, frase_id):
        con = self._conectar()
        try:
            con.execute("DELETE FROM frases WHERE id = ?", (frase_id,))
            con.commit()
            return con.total_changes > 0
        finally:
            con.close()

    # ------------------------------------------------------------------
    # Puntuaciones
    # ------------------------------------------------------------------
    def guardar_puntaje(self, frase_id, texto, dificultad, completada, tiempo,
                        errores, jugador="Anónimo"):
        con = self._conectar()
        try:
            con.execute(
                """INSERT INTO puntajes
                   (frase_id, texto, dificultad, completada, tiempo, errores,
                    fecha, jugador)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (frase_id, texto, dificultad, int(completada), int(tiempo),
                 int(errores), datetime.now().strftime("%Y-%m-%d %H:%M"),
                 jugador or "Anónimo"))
            con.commit()
        finally:
            con.close()

    # ------------------------------------------------------------------
    # Ranking («Aprender frases»)
    # ------------------------------------------------------------------
    # Reglas del ranking, acordadas con el usuario:
    #   * Solo cuentan las frases COMPLETADAS (rendirse no genera entrada).
    #   * Orden: menor TIEMPO primero; desempate por MENOR nº de errores.
    #   * Se muestran las LIMITE_RANKING mejores marcas por dificultad.
    #   * El nombre registrado es el del usuario de la sesión.
    LIMITE_RANKING = 10

    def obtener_ranking(self, dificultad, limite=LIMITE_RANKING):
        """Top de marcas del nivel indicado (solo partidas completadas).

        Los registros anteriores al sistema de ranking (jugador vacío o
        NULL) se normalizan como «Anónimo».
        """
        con = self._conectar()
        try:
            filas = con.execute(
                """SELECT CASE
                           WHEN jugador IS NULL OR jugador = '' THEN 'Anónimo'
                           ELSE jugador
                       END AS jugador,
                       texto, dificultad, tiempo, errores, fecha
                   FROM puntajes
                   WHERE completada = 1 AND dificultad = ?
                   ORDER BY tiempo ASC, errores ASC, fecha ASC
                   LIMIT ?""",
                (dificultad, int(limite))).fetchall()
            return [dict(f) for f in filas]
        finally:
            con.close()

    def contar_partidas_validas(self, dificultad):
        """Nº total de frases completadas registradas en el nivel."""
        con = self._conectar()
        try:
            return con.execute(
                """SELECT COUNT(*) FROM puntajes
                   WHERE completada = 1 AND dificultad = ?""",
                (dificultad,)).fetchone()[0]
        finally:
            con.close()

    def es_nuevo_record(self, dificultad, tiempo, errores):
        """True si (tiempo, errores) supera la mejor marca del nivel.

        Debe llamarse ANTES de insertar el puntaje de la partida actual.
        La comparación es lexicográfica: gana el menor tiempo y, en caso
        de empate en tiempo, el menor nº de errores. Un empate exacto
        NO es récord (hay que superar la marca). Si el nivel aún no
        tiene marcas, la primera frase completada es récord.
        """
        con = self._conectar()
        try:
            fila = con.execute(
                """SELECT tiempo, errores FROM puntajes
                   WHERE completada = 1 AND dificultad = ?
                   ORDER BY tiempo ASC, errores ASC, fecha ASC
                   LIMIT 1""",
                (dificultad,)).fetchone()
        finally:
            con.close()
        if fila is None:
            return True
        return (int(tiempo), int(errores)) < (fila["tiempo"], fila["errores"])

    def contar_partidas(self):
        con = self._conectar()
        try:
            return con.execute("SELECT COUNT(*) FROM puntajes").fetchone()[0]
        finally:
            con.close()

    @staticmethod
    def formatear_tiempo(segundos):
        """Segundos → 'm:ss' (mismo formato que la pantalla de juego)."""
        s = max(0, int(segundos))
        return f"{s // 60}:{s % 60:02d}"