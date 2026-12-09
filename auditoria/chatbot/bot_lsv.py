# -*- coding: utf-8 -*-
"""
Asistente conversacional sobre la LSV y el uso de la aplicación.
Base de conocimiento en español, adaptada al contexto venezolano.
"""

import json
import os
import re
import unicodedata
from difflib import SequenceMatcher

from utilidades.constantes import ARCHIVO_CONOCIMIENTO_CHATBOT

PREGUNTAS_RAPIDAS = [
    "¿Qué es la LSV?",
    "¿Cómo se saluda en LSV?",
    "¿Qué es la dactilología?",
    "¿La LSV es igual al español?",
    "¿Cómo creo mi cuenta?",
    "¿Cómo practico letras?",
    "¿Cómo practico frases?",
    "¿Cómo funciona el ranking?",
    "Consejos para practicar",
]


def _normalizar(texto):
    """Minúsculas, sin acentos ni puntuación (para comparar preguntas)."""
    texto = texto.lower().strip()
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9\s]", "", texto)


class BotLSV:
    """Chatbot educativo sobre la Lengua de Señas Venezolana."""

    def __init__(self):
        self.historial = []
        self.base_conocimiento = self._cargar_base()
        self.saludos = ["hola", "buenos dias", "buenas tardes", "buenas noches",
                        "que tal", "epa", "buenas"]
        self.despedidas = ["adios", "chao", "chau", "hasta luego", "nos vemos",
                           "hasta manana", "hasta pronto", "me voy"]

    # ------------------------------------------------------------------
    # Base de conocimiento
    # ------------------------------------------------------------------
    def _cargar_base(self):
        if not os.path.exists(ARCHIVO_CONOCIMIENTO_CHATBOT):
            os.makedirs(os.path.dirname(ARCHIVO_CONOCIMIENTO_CHATBOT), exist_ok=True)
            with open(ARCHIVO_CONOCIMIENTO_CHATBOT, "w", encoding="utf-8") as f:
                json.dump(self._conocimiento_predeterminado(), f, indent=2, ensure_ascii=False)
        try:
            with open(ARCHIVO_CONOCIMIENTO_CHATBOT, "r", encoding="utf-8") as f:
                datos = json.load(f)
            # Normaliza las claves para tolerar acentos en las preguntas
            return {_normalizar(k): v for k, v in datos.items()}
        except Exception:
            return {_normalizar(k): v for k, v in self._conocimiento_predeterminado().items()}

    def _conocimiento_predeterminado(self):
        return {
            "que es la lsv": "La LSV (Lengua de Señas Venezolana) es la lengua visual-manual de la comunidad sorda de Venezuela. Es una lengua completa y natural, con gramática y vocabulario propios, que se expresa con las manos, los brazos, la cara y el cuerpo.",
            "lengua de senas venezolana": "La Lengua de Señas Venezolana (LSV) es la lengua de señas usada en Venezuela. No es un código ni un gesto suelto: es un idioma pleno, con estructura propia y una comunidad de hablantes.",
            "quien usa la lsv": "La usan las personas sordas de Venezuela, sus familias, amigos, intérpretes, docentes y estudiantes. Aprender LSV abre la puerta a una comunicación y una sociedad más inclusivas.",
            "venezuela": "La LSV es la lengua de señas de Venezuela. La comunidad sorda venezolana la usa a lo largo de todo el país y tiene una identidad cultural propia que vale la pena conocer.",
            "la lsv es universal": "No. Ninguna lengua de señas es universal: cada país tiene la suya. En Venezuela se usa la LSV; en Colombia la LSC, en España la LSE, en México la LSM y en Brasil la Libras, entre muchas otras.",
            "diferencia entre la lsv y el espanol": "La LSV no es español 'con las manos'. Tiene su propia gramática: suele usar estructura tema-comentario, aprovecha el espacio para ubicar personas y cosas, y las expresiones faciales cumplen funciones gramaticales. El español, en cambio, se apoya en el orden de las palabras y en la forma oral-escrita.",
            "alfabeto lsv": "El alfabeto dactilológico de la LSV se hace con una sola mano y tiene 27 letras: de la A a la Z, incluida la Ñ. Sirve para deletrear nombres propios, palabras nuevas o términos sin seña establecida. Puedes verlo completo en el tutorial de esta aplicación.",
            "alfabeto dactilologico": "El alfabeto dactilológico de la LSV tiene 27 letras (A–Z, incluida la Ñ) y se realiza con una sola mano. Ábrelo desde «Aprender el alfabeto» en el menú lateral.",
            "dactilologia": "La dactilología es el deletreo palabra por palabra con el alfabeto manual. Se usa para nombres propios, siglas o palabras sin seña. Consejo: mantén la mano a la altura del hombro, quieta, y haz pausas entre palabras, no entre letras.",
            "como se hace la ene": "La Ñ se hace igual que la N (índice y medio doblados sobre el pulgar) pero agregando un pequeño movimiento de vaivén de la mano.",
            "como se hace la ch": "El dígrafo CH se hace con la forma de la C y un movimiento corto y repetido hacia adelante.",
            "como se hace la ll": "El dígrafo LL se hace con la forma de la L y un pequeño movimiento de vaivén hacia abajo.",
            "expresiones faciales": "En la LSV la cara no es decoración: es gramática. Las cejas levantadas pueden indicar pregunta de sí/no, el ceño fruncido marca preguntas como qué/quién/dónde, y el tamaño de la boca puede aportar intensidad o matices como 'muy' o 'lentamente'.",
            "gramatica de la lsv": "Algunas características: 1) Estructura tema-comentario. 2) El tiempo suele establecerse al inicio de la frase. 3) Se usan puntos en el espacio para ubicar personas y cosas. 4) Muchos verbos son direccionales: el movimiento indica quién hace y quién recibe la acción. 5) Las expresiones faciales marcan el tipo de oración.",
            "como aprender lsv": "Aprende practicando: usa el tutorial para dominar el alfabeto, practica las letras y las frases con la cámara en «Aprender letras» y «Aprender frases» y, sobre todo, busca contacto con la comunidad sorda venezolana. Las lenguas de señas se aprenden usándolas, como cualquier otra lengua.",
            "consejos para practicar": "1) Practica a diario, aunque sea 15 minutos. 2) Deletrea frente a un espejo o con la cámara de los módulos de práctica. 3) Deletrea letreros, matrículas o nombres que veas. 4) Aprende con otra persona. 5) La fluidez llega con la práctica: no te frustres al principio.",
            "errores comunes": "Errores frecuentes al empezar: 1) Mover la mano de un lado a otro mientras se deletrea. 2) Olvidar las expresiones faciales. 3) Deletrear sin pausas entre palabras. 4) Mirarse las manos en vez de mantener la atención en la conversación. 5) Traducir palabra por palabra del español en lugar de usar la estructura de la LSV.",
            "comunidad sorda": "La comunidad sorda venezolana comparte una lengua (la LSV), experiencias vivenciales e identidad cultural. Muchas personas se identifican como 'Sordas' con mayúscula para resaltar esa identidad cultural y no solo la condición auditiva.",
            "cultura sorda": "La cultura sorda tiene sus propias normas (por ejemplo, formas de llamar la atención: tocar el hombro o encender y apagar la luz), humor, historia y orgullo de identidad. Conocerla es parte fundamental de aprender la LSV.",
            "interprete de lengua de senas": "El intérprete de LSV facilita la comunicación entre personas sordas y oyentes. Si conversas con una persona sorda a través de un intérprete, dirígete directamente a la persona sorda, no al intérprete.",
            "reconocimiento legal de la lsv": "En Venezuela, la Constitución (artículo 81) ordena garantizar a las personas sordas el uso de la lengua de señas. Además, existen leyes e instituciones que protegen los derechos de las personas con discapacidad.",
            "educacion de ninos sordos": "Los niños sordos pueden adquirir la LSV desde muy pequeños, incluso antes de que un niño oyente hable. El acceso temprano a la lengua de señas es clave para su desarrollo cognitivo, social y educativo.",
            "audifonos": "Los audífonos amplifican el sonido y ayudan a muchas personas con pérdida auditiva, pero no restauran la audición completa. Cada persona decide si los usa o no; muchas personas sordas prefieren comunicarse en LSV.",
            "implante coclear": "El implante coclear puede dar acceso a la sensación de sonido en algunos casos de sordera profunda. En la comunidad sorda existen posturas diversas al respecto; lo importante es respetar las decisiones de cada persona y familia.",
            "lectura labial": "La lectura labial permite entender parte del habla observando los labios, pero solo una fracción de los sonidos es visible, por lo que no alcanza por sí sola para una comunicación completa. La LSV garantiza una comunicación plena.",
            "como se saluda en lsv": "Una forma común de saludar en LSV es saludar con la mano abierta a la altura de la cabeza. Los saludos en LSV siempre van acompañados de contacto visual y expresión facial. Para las variantes regionales, lo mejor es practicar con la comunidad sorda.",
            "como se dice hola": "Esta aplicación se centra en la dactilología: puedes deletrear H-O-L-A con el alfabeto manual que aprendes en el tutorial. Para las señas léxicas de la LSV te recomiendo practicar con personas sordas o con material oficial de la comunidad sorda venezolana.",
            "como se dice gracias": "Puedes deletrear G-R-A-C-I-A-S con el alfabeto dactilológico de la LSV. Para conocer la seña léxica de 'gracias', practica con la comunidad sorda venezolana: las descripciones escritas pueden conducir a errores.",
            "como se dice te quiero": "Puedes deletrear T-E Q-U-I-E-R-O con el alfabeto dactilológico. Para las señas de emoción y afecto, lo ideal es aprenderlas directamente con personas sordas venezolanas.",
            "ayuda con la aplicacion": "En esta aplicación puedes: 1) Crear tu propia cuenta con «Registrarse» en la pantalla de inicio: tu nombre aparecerá en el ranking. 2) Aprender el alfabeto en el tutorial. 3) Practicar las letras una por una en «Aprender letras». 4) Deletrear frases completas en «Aprender frases». 5) Consultar el ranking con las mejores marcas. 6) Preguntarme sobre la LSV. Usa el menú lateral para navegar entre pantallas.",
            "como practico letras": "En «Aprender letras» practicas letra por letra: 1) Pulsa «Comenzar práctica». 2) Se muestra una letra al azar con la descripción de su seña. 3) Haz la seña frente a la cámara (mantenla un segundo para confirmarla) o escribe la letra con el teclado. 4) La pantalla cuenta tus aciertos y tus errores. 5) No hay límite de tiempo: pulsa «Terminar práctica» cuando quieras y verás un resumen de la sesión.",
            "como practico frases": "Para practicar en «Aprender frases»: 1) Elige la dificultad. 2) Pulsa «Nueva frase». 3) Autoriza la cámara si el sistema lo pide. 4) Deletrea cada letra con la LSV (mantén la seña un segundo para confirmarla) o usa el teclado. 5) ¡Completa la frase!",
            "como jugar": "Para practicar en «Aprender frases» (antes llamado «Juego»): 1) Elige la dificultad. 2) Pulsa «Nueva frase». 3) Autoriza la cámara si el sistema lo pide. 4) Deletrea cada letra con la LSV (mantén la seña un segundo para confirmarla) o usa el teclado. 5) ¡Completa la frase!",
            "como funciona el ranking": "El ranking premia tus mejores partidas de «Aprender frases»: cada frase que completas registra tu tiempo y tus errores con el nombre de tu cuenta de usuario, dentro de su nivel de dificultad (Fácil, Normal o Difícil). Se ordena por el menor tiempo y, en caso de empate, gana quien cometió menos errores. Se muestran las 10 mejores marcas de cada nivel y las tres primeras aparecen resaltadas como podio. Si te rindes, la partida no entra al ranking.",
            "donde veo el ranking": "Tienes dos caminos: 1) el botón «Ranking» del menú lateral (con la estrella), que abre la tabla del Top 10 con filtro por nivel de dificultad; o 2) el botón «Ver ranking» que aparece al final del panel derecho del módulo «Aprender frases». Allí verás el jugador, la frase, los errores, el tiempo y la fecha de cada marca.",
            "que es el ranking de frases": "Es la tabla de récords del módulo «Aprender frases». Guarda el nombre del jugador, los errores y el tiempo de cada frase completada, organizados por los tres niveles de dificultad. Su objetivo es motivarte a mejorar: ¡supera tu propia marca y llega al primer puesto del podio!",
            "como salgo en el ranking": "Sales con el nombre de TU cuenta: al registrarte elegiste un nombre único de usuario, y cada vez que completas una frase tu tiempo y tus errores se registran automáticamente con ese nombre en el nivel correspondiente. El administrador aparece como «Administrador». Si superas la mejor marca del nivel, la aplicación te lo celebrará con un aviso de ¡Nuevo récord!",
            "como creo una cuenta": "En la pantalla de inicio pulsa «Registrarse»: escribe un nombre de usuario único (de 3 a 20 caracteres) y una contraseña (mínimo 4 caracteres), y confírmala. La cuenta queda guardada en la base de datos y la sesión se inicia de inmediato con tu nombre. A partir de ahí, cada frase que completes en «Aprender frases» se registra en el ranking con tu nombre de usuario.",
            "como me registro": "En la pantalla de inicio pulsa «Registrarse»: escribe un nombre de usuario único (de 3 a 20 caracteres) y una contraseña (mínimo 4 caracteres), y confírmala. La cuenta queda guardada en la base de datos y la sesión se inicia de inmediato con tu nombre. A partir de ahí, cada frase que completes en «Aprender frases» se registra en el ranking con tu nombre de usuario.",
            "como inicio sesion": "Si ya tienes cuenta, escribe tu nombre de usuario y tu contraseña en la pantalla de inicio y pulsa «Iniciar sesión». Si aún no la tienes, pulsa «Registrarse» y créala en un momento. El administrador inicia sesión con su usuario y contraseña, que puede cambiar en cualquier momento desde el Panel de administración.",
            "olvide mi contrasena": "Si olvidaste tu contraseña, pídele al administrador que elimine tu cuenta desde el Panel de administración (pestaña «Usuarios registrados»). Tus marcas del ranking se conservan. Después podrás registrarte de nuevo con el mismo nombre y una contraseña nueva.",
            "la camara no funciona": "Si la cámara no enciende: 1) Verifica que esté conectada y que ninguna otra aplicación la esté usando. 2) Revisa los permisos de cámara del sistema. 3) Reinicia la aplicación. 4) Recuerda que puedes seguir jugando con el teclado.",
            "consejos para el reconocimiento": "Para un mejor reconocimiento de la mano: buena iluminación sobre la mano, fondo sencillo, la mano completamente dentro del cuadro y ropa de color liso que contraste con la piel.",
        }

    # ------------------------------------------------------------------
    # Lógica de conversación
    # ------------------------------------------------------------------
    def _es_saludo(self, mensaje):
        """Detecta un saludo: la frase debe aparecer como PALABRAS COMPLETAS.

        Antes se buscaba por subcadena y mensajes como «separar» (que
        contiene «epa») o «holanda» (que empieza por «hola») recibían el
        saludo por error. La excepción exacta se comprueba antes que el
        filtro de preguntas para que «que tal» siga siendo un saludo.
        """
        if any(mensaje == s for s in self.saludos):
            return True
        if self._es_pregunta(mensaje):
            return False
        if any(mensaje.startswith(s + " ") for s in self.saludos):
            return True
        return (len(mensaje.split()) <= 2
                and any(self._frase_en_palabras(mensaje, s)
                        for s in self.saludos))

    def _es_despedida(self, mensaje):
        """Detecta una despedida por palabras completas (no por subcadena)."""
        if any(mensaje == d for d in self.despedidas):
            return True
        if self._es_pregunta(mensaje):
            return False
        if any(mensaje.startswith(d + " ") or mensaje.endswith(" " + d)
               for d in self.despedidas):
            return True
        return (len(mensaje.split()) <= 3
                and any(self._frase_en_palabras(mensaje, d)
                        for d in self.despedidas))

    @staticmethod
    def _es_pregunta(mensaje):
        """¿El mensaje parece una pregunta? (no es saludo ni despedida)."""
        palabras_pregunta = ["como", "que", "cual", "cuales", "cuando", "donde",
                             "quien", "cuanto", "significa", "puedo", "aprender"]
        return any(p in palabras_pregunta for p in mensaje.split())

    @staticmethod
    def _frase_en_palabras(mensaje, frase):
        """True si «frase» aparece en «mensaje» como palabras completas."""
        palabras = mensaje.split()
        objetivo = frase.split()
        n = len(objetivo)
        return any(palabras[i:i + n] == objetivo
                   for i in range(len(palabras) - n + 1))

    def _buscar_respuesta(self, pregunta):
        consulta = _normalizar(pregunta)
        if not consulta:
            return None
        if consulta in self.base_conocimiento:
            return self.base_conocimiento[consulta]

        # LEV-1: antes se elegía «la clave más larga que apareciera por
        # subcadena» (puntaje = len(clave)/len(consulta)), lo que
        # favorecía claves largas aunque fueran menos relevantes para la
        # pregunta. Ahora se puntúa por cobertura de palabras: cuántas
        # palabras de la CONSULTA explica la clave (con consultas cortas
        # como «lsv» basta una palabra común) y cuánto se parecen los
        # conjuntos completos (Jaccard). La similitud de caracteres se
        # mantiene como segunda vía.
        palabras_consulta = set(consulta.split())
        mejor_clave, mejor_puntaje = None, 0.0
        for clave in self.base_conocimiento:
            palabras_clave = set(clave.split())
            comunes = palabras_clave & palabras_consulta
            if comunes:
                cobertura = len(comunes) / max(len(palabras_consulta), 1)
                jaccard = len(comunes) / len(palabras_clave | palabras_consulta)
                puntaje = cobertura + jaccard
                if puntaje >= 0.6 and puntaje > mejor_puntaje:
                    mejor_puntaje, mejor_clave = puntaje, clave
            similitud = SequenceMatcher(None, consulta, clave).ratio()
            if similitud > mejor_puntaje and similitud > 0.55:
                mejor_puntaje, mejor_clave = similitud, clave

        if mejor_clave:
            return self.base_conocimiento[mejor_clave]
        return None

    def get_respuesta(self, mensaje):
        """Devuelve la respuesta del asistente a un mensaje del usuario."""
        mensaje_norm = _normalizar(mensaje)
        self.historial.append(("usuario", mensaje))

        if self._es_saludo(mensaje_norm):
            respuesta = ("¡Hola! Soy tu asistente de LSV. Puedo ayudarte con la Lengua "
                         "de Señas Venezolana: su alfabeto, su gramática, la comunidad "
                         "sorda y el uso de esta aplicación. ¿Qué quieres saber?")
        elif self._es_despedida(mensaje_norm):
            respuesta = ("¡Chao! Sigue practicando tu LSV: la constancia es la clave. "
                         "Vuelve cuando quieras. ¡Hasta pronto!")
        else:
            respuesta = self._buscar_respuesta(mensaje)
            if respuesta is None:
                respuesta = ("No estoy seguro de esa pregunta, ¡pero puedo ayudarte! "
                             "Pregúntame sobre:\n"
                             "- Qué es la LSV y quién la usa\n"
                             "- El alfabeto dactilológico y la Ñ\n"
                             "- La gramática y las expresiones faciales\n"
                             "- La comunidad sorda venezolana\n"
                             "- Cómo usar esta aplicación")

        self.historial.append(("asistente", respuesta))
        return respuesta

    def limpiar_historial(self):
        self.historial = []