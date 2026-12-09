# Aprendo LSV — Estado actual del programa

**Aplicación de escritorio para aprender la Lengua de Señas Venezolana (LSV)**
Documento de referencia sobre el estado del programa. Sustituye al antiguo
`README.md` (en inglés y desactualizado), que fue eliminado.

---

## 1. ¿Qué es Aprendo LSV?

Aprendo LSV es una aplicación educativa con interfaz gráfica (Tkinter) que
enseña la dactilología de la Lengua de Señas Venezolana. El estudiante
practica las 27 letras del alfabeto manual —incluida la Ñ— y forma frases
completas deletreándolas ante la cámara web, con reconocimiento de señas en
tiempo real. Todos los módulos funcionan también con el teclado (A–Z y Ñ),
de modo que la aplicación es plenamente utilizable sin cámara, sin
conexión a internet y sin dependencias de servicios externos.

El programa está pensado para un uso autónomo en PC: cada estudiante crea
su propia cuenta, practica a su ritmo, consulta el tutorial con
animaciones de cada seña y compite sanamente en el ranking por niveles de
dificultad. El administrador gestiona las frases y las cuentas desde un
panel exclusivo.

## 2. Requisitos y ejecución

| Requisito | Detalle |
|---|---|
| Python | 3.8 o superior |
| Sistema | Windows, macOS o GNU/Linux (desarrollado y probado en los tres flujos de Tkinter) |
| Cámara | Opcional; sin cámara el programa pasa automáticamente a modo teclado |

```bash
pip install -r requirements.txt   # opencv-python, mediapipe, numpy, Pillow, scikit-learn
python main.py
```

La base de datos se crea y siembra sola en el primer arranque
(`datos/lsv_frases.db`). Los modelos del reconocedor viajan con el
programa (`modelos/clasificador_lsv.pkl` y `modelos/escalador_lsv.pkl`).

## 3. Cuentas y acceso

- **Estudiantes**: se registran con «Registrarse» en la pantalla de
  entrada. Nombre de usuario único de 3 a 20 caracteres (la comparación
  ignora mayúsculas: «ANA» y «ana» son la misma cuenta) y contraseña de 4
  o más caracteres. Los nombres reservados (`admin`, `administrador`,
  `anonimo`, `estudiante`) no pueden registrarse. Al registrarse, la
  sesión arranca automáticamente con la nueva cuenta.
- **Seguridad**: las contraseñas se guardan como hash
  PBKDF2-HMAC-SHA256 con 100 000 iteraciones y salt aleatorio por
  usuario; nunca en texto plano.
- **Administrador**: acceso estático `admin` / `admin123`. Es el único
  rol con acceso a la base de datos (panel de administración).

## 4. Módulos de la aplicación

### 4.1 Tutorial del alfabeto
Guía visual de las 27 letras (con los dígrafos CH y LL como material
extra). Cada letra muestra una **animación GIF de referencia**
(`datos/gifs/`) con la transición y el movimiento característico de la
seña (vaivén de la Ñ, trazos de la J y la Z, vibración de CH, rebote de
LL); si falta el GIF, se dibuja una mano esquemática, de modo que el
módulo siempre funciona. Incluye la descripción didáctica de cada seña y
consejos de dactilología.

### 4.2 Aprender letras
Práctica de letras una a una: la letra aparece en grande junto a su
descripción y su GIF de referencia. Incluye el **selector «Elegir letra
concreta (opcional)»**, que permite fijar la letra a practicar; si se
deja en «Aleatoria», el sorteo excluye la letra en pantalla y el avance
automático tras cada acierto sigue siendo aleatorio. Los aciertos y
errores se cuentan en pantalla, no hay límite de tiempo y «Terminar
práctica» muestra un resumen de la sesión. Funciona con cámara o
teclado.

### 4.3 Aprender frases
El estudiante deletrea la frase completa letra por letra. Características
vigentes:

- **Tres niveles**: Fácil (palabras cortas), Normal (frases comunes) y
  Difícil (oraciones largas, varias con Ñ).
- **Selector «Elegir frase concreta (opcional)»**: además del sorteo
  aleatorio permite practicar una frase específica del nivel vigente.
  Con la partida activa, cambiar la frase reinicia la ronda sin
  registrar nada en la base de datos (no distorsiona el ranking).
- **Reconocimiento**: la seña debe sostenerse ~1 segundo para
  confirmarse (barra de progreso sobre el video); si la cámara o el
  reconocedor fallan, el módulo informa con claridad y sigue en modo
  teclado.
- **Tiempo y errores** en vivo, botones «Ayuda (ver la seña)» y
  «Rendirse».
- **Ayuda visual de la seña**: el botón «Ayuda» abre una ventana
  flotante y no bloqueante con el GIF animado de la letra que debe
  formarse ahora y su descripción didáctica; no roba el foco (el modo
  teclado sigue funcionando con la ayuda abierta) y se cierra sola,
  con Esc o con su botón. Si el usuario acumula más de 5 errores
  formando la MISMA letra, esa ventana se abre automáticamente una
  única vez por letra para asistirlo sin interrumpir la partida.
- **Ranking automático**: al completar la frase, el resultado (jugador,
  tiempo, errores) queda registrado en el nivel correspondiente.

### 4.4 Celebración de frase completada (novedad de esta versión)
Al deletrear la última letra ya no aparece una ventana emergente
estándar: se muestra una **tarjeta de felicitación flotante y animada**
(`gui/celebracion.py`) con:

- Encabezado con degradado azul → violeta → rosa, estrellas y el título
  «★ ¡Frase completada! ★».
- **Confeti animado** dibujado en un Canvas (rectángulos, círculos y
  triángulos de colores que caen con balanceo, relleno inicial y lluvia
  continua). Es Tkinter puro: sin imágenes ni librerías nuevas.
- La frase completada entre comillas, fichas de **Tiempo / Errores /
  Nivel** y un **mensaje de ánimo** elegido al azar.
- **Banda dorada «★ ¡NUEVO RÉCORD DEL NIVEL …! ★»** cuando se supera la
  mejor marca (antes era un segundo mensaje emergente).
- Botón «¡Seguir aprendiendo!», cierre con **Esc** o clic en cualquier
  punto de la tarjeta, y **autocierre a los 12 segundos** con cuenta
  regresiva visible.

Es un cambio **puramente estético**: la evaluación del récord, el
registro del puntaje y el reinicio de la interfaz funcionan igual que
antes; la tarjeta no bloquea la aplicación, cancela sus temporizadores
al cerrarse y se cierra sola al cambiar de pantalla. Por compatibilidad
se evitan los emojis (pueden verse como cuadros en sistemas sin fuente
de emojis) usando símbolos universales como «★».

### 4.5 Ranking
Top 10 por nivel (Fácil, Normal, Difícil) ordenado por **menor tiempo** y,
en empate, menores errores; solo cuentan las frases completadas. Los tres
primeros puestos llevan colores de podio. Se abre desde el menú lateral o
con «Ver ranking» dentro de «Aprender frases».

### 4.6 Panel de administración (solo admin)
Alta, edición y baja de frases con filtrado por nivel y estadísticas de
conteo. El formulario muestra un **contador de caracteres en vivo**
según el máximo de la dificultad elegida (se pone rojo al superarlo) y
valida al guardar: no se admiten frases repetidas (aunque se escriban
con otras mayúsculas o espacios), ni más largas que el máximo de su
nivel (Fácil 7, Normal 20, Difícil 50 caracteres, espacios incluidos),
ni frases de una sola letra. La pestaña **«Usuarios registrados»**
lista las cuentas creadas y permite eliminarlas (al eliminar un
usuario, sus registros del ranking se conservan como histórico).

### 4.7 Asistente (chatbot)
Preguntas y respuestas sobre LSV, cultura sorda y uso de la aplicación,
con accesos rápidos por temas. La base de conocimiento está en
`datos/base_conocimiento_lsv.json` y `chatbot/bot_lsv.py`.

## 5. Reconocimiento de señas

MediaPipe Hands detecta 21 puntos de la mano en cada fotograma; de ahí se
extraen rasgos geométricos (posiciones, extensiones, ángulos y distancias
entre dedos) que clasifica un **Random Forest** entrenado
(`modelos/`). La detección exige confianza mínima de 0.45 y sostenimiento
de 1 segundo. El hilo de captura está desacoplado de la interfaz y todos
los fallos degradan a modo teclado con aviso claro en la barra de estado.

## 6. Base de datos

SQLite en `datos/lsv_frases.db` con tres tablas: **frases** (texto,
dificultad, pista), **puntajes** (jugador, frase, nivel, completada,
tiempo, errores, fecha) y **usuarios** (cuentas con hash PBKDF2). El
gestor (`base_datos/gestor_bd.py`) siembra 26 frases iniciales con
contexto venezolano y la letra Ñ en el primer arranque.

### 6.1 Validación de frases

La capa de datos rechaza (`ValueError` con mensaje para el usuario)
cualquier frase que:

- contenga algo distinto de letras A-Z, Ñ y espacios;
- tenga menos de 2 caracteres o más del máximo de su dificultad:
  **Fácil ≤ 7, Normal ≤ 20, Difícil ≤ 50** (espacios incluidos; son
  solo máximos: una frase corta puede clasificarse en un nivel superior
  si el docente lo decide);
- duplique una existente, comparando el texto normalizado (mayúsculas
  y espacios redundantes no distinguen frases).

Además, un índice `UNIQUE` sobre `frases.texto` protege contra
duplicados incluso si otra instancia del programa escribe a la vez, y
al arrancar el gestor **sanea bases heredadas** de versiones
anteriores: normaliza los textos, elimina duplicados (conserva el ID
menor) y reclasifica al nivel correcto las frases que superaban el
máximo de su dificultad, dejando constancia en la consola.

## 7. Estructura del proyecto

```
sign_language_teacher/
|-- main.py                        # Punto de entrada
|-- requirements.txt               # Dependencias
|-- setup.py                       # Empaquetado
|-- ESTADO_DEL_PROGRAMA.md         # Este documento
|-- gui/
|   |-- aplicacion.py              # Ventana principal y navegación
|   |-- celebracion.py             # Tarjeta de felicitación animada (nuevo)
|   |-- pantallas/
|       |-- pantalla_inicio.py     # Entrada, registro y tablero
|       |-- pantalla_tutorial.py   # Tutorial del alfabeto con GIFs
|       |-- pantalla_letras.py     # Aprender letras (con selector)
|       |-- pantalla_juego.py      # Aprender frases (con selector y celebración)
|       |-- pantalla_ranking.py    # Ranking por niveles
|       |-- pantalla_admin.py      # Panel de administración
|       |-- pantalla_chatbot.py    # Asistente LSV
|-- reconocimiento/                # MediaPipe + Random Forest
|-- base_datos/gestor_bd.py        # SQLite: frases, puntajes, usuarios
|-- chatbot/bot_lsv.py             # Base de conocimiento del asistente
|-- utilidades/                    # constantes.py, camara.py, reproductor_gif.py
|-- datos/                         # lsv_frases.db, GIFs, conocimiento JSON
|-- modelos/                       # clasificador_lsv.pkl, escalador_lsv.pkl
|-- scripts/                       # generar_gifs_lsv.py, regenerar_modelo.py
```

## 8. Pruebas realizadas en esta versión

La celebración se verificó con la GUI real bajo servidor gráfico virtual:
victoria completa por teclado (frase «SI» del nivel Fácil), ausencia total
de `messagebox.showinfo` en la ruta de victoria, datos correctos en la
tarjeta (frase, tiempo, errores, nivel), registro del puntaje en la base
de datos y reinicio de la interfaz intactos, banda de récord presente solo
cuando corresponde, cierre manual, autocierre configurado, cierre por
`cleanup()` al cambiar de pantalla y navegación sin regresiones. Las
pruebas de los selectores de letra y de frase anteriores siguen pasando
íntegras, y la base de datos entregada quedó sin registros de prueba.

## 9. Personalización y mantenimiento

- **Colores y constantes**: `utilidades/constantes.py` (paleta, alfabeto,
  niveles, política de cuentas, rutas).
- **Frases**: desde el panel de administración (recomendado) o en
  `FRASES_INICIALES` de `base_datos/gestor_bd.py`.
- **GIFs de señas**: regenerar los esquemáticos con
  `python scripts/generar_gifs_lsv.py` o sustituirlos por grabaciones
  reales (GIF de ~300 px, 10–15 fps) nombrados `A.gif` … `Z.gif`,
  `Ñ.gif`, `CH.gif`, `LL.gif` en `datos/gifs/`; el programa los toma sin
  cambios de código.
- **Celebración**: los textos de ánimo, la paleta del confeti y los
  degradados están al inicio de `gui/celebracion.py`; el tiempo de
  autocierre es el atributo `SEGUNDOS_AUTOCIERRE`.
## 10. Ronda de correcciones posterior a la auditoría (reconocedor v2)

Correcciones aplicadas sobre los hallazgos de la auditoría externa, con
verificación automatizada antes de la entrega (22/22 pruebas de la suite
de auditoría y 19/19 de la nueva suite de regresión).

### Reconocedor (prioridad: exactitud de las 27 letras)

El diagnóstico midió la exactitud POR LETRA con variaciones sintéticas
que imitan manos reales: 85 % en distribución de entrenamiento y 79 %
con variación realista, con confusiones sistemáticas en K/V, S/A/T,
M/N/Ñ, I/J, R/U/V y G/Q/P. Tres causas: poses geométricamente casi
idénticas entre sí (G≈Q, P no apuntaba hacia abajo, Ñ≈N, J≈I), rasgos
pobres (69) y un entrenamiento de 180 muestras rígidas por letra.

- `reconocimiento/poses_lsv.py`: poses rediseñadas donde la geometría
  no distinguía la letra. P y Q se construyen ahora rotando K y G
  («igual que… pero apuntando hacia abajo», como dice el tutorial). La
  N pliega el anular junto al meñique (dos dedos sobre el pulgar; la M
  son tres). La Ñ captura el vaivén con el índice y el medio abiertos
  en sentidos opuestos. La J engancha el meñique, la Z traza la
  diagonal con el índice casi recto, y K/S/T/A separan el pulgar con
  claridad (entre los dedos / plano al frente / al costado).
- `reconocimiento/reconocedor_lsv.py`: rasgos ampliados de 69 a 113
  (distancias pulgar↔todas las puntas, falanges y nudillos; pares de
  puntas y falanges; ángulos de dirección respecto al eje de la palma,
  invariantes a la rotación; ángulo de cruce índice-medio). Ningún
  rasgo usa la coordenada z de MediaPipe (su signo depende de qué cara
  de la mano mira a la cámara). Entrenamiento: 700 variantes por letra
  con jitter por dedo (proporciones y ángulos), cizalla, rotación
  moderada y ruido en dos niveles; bosque de 300 árboles con
  `min_samples_leaf=2` para contener el tamaño del .pkl.
- Resultado medido (200 variantes/letra, semilla independiente):
  **99 % en distribución de entrenamiento (ninguna letra por debajo
  del 95 %), 97 % con jitter realista y 84 % en el escenario extremo**
  (antes: 85 / 79 / 60). Letras antes problemáticas con jitter
  realista: K 96 %, Z 94 %, S 91 %, T 98 %, M 96 %, N 92 %. En las
  poses limpias de referencia: 27/27 con confianza media 0,99.
- El cargador del modelo valida ahora el alfabeto Y la dimensión de
  rasgos: si `extraer_rasgos` cambia, el .pkl obsoleto se descarta y
  se reentrena solo. Al guardar, se escribe un resumen SHA-256 junto a
  cada .pkl y se comprueba al cargar (LEV-7): un archivo truncado o
  alterado no se deserializa.
- Regenerar el modelo: `python scripts/regenerar_modelo.py` (~65 s).

### Defectos funcionales

- **MED-1** (seña sostenida reconfirmada cada segundo): nueva bandera
  `letra_confirmada` en `pantalla_juego.py` y `pantalla_letras.py`. La
  seña se procesa UNA vez; para repetir la misma letra hay que bajar
  la mano o hacer otra seña. Antes, mantener la mano quieta inflaba
  los errores de la ronda.
- **MED-2** (saludo por subcadena: «separar» contiene «epa»): los
  saludos y las despedidas del chatbot se detectan ahora por palabras
  completas, con un filtro de preguntas (una pregunta nunca es
  despedida). «separar» y «holanda» ya no saludan; «que tal»,
  «buenos dias, me llamo Ana» y «nos vemos» siguen funcionando.
- **LEV-1** (heurística de la clave más larga): la búsqueda del chatbot
  puntúa por cobertura de palabras de la consulta y similitud Jaccard;
  las consultas cortas («lsv», «gracias») dejan de caer al fallback.
- **LEV-2** (`winfo_manager() is not None` siempre verdadero): la
  comparación correcta es contra `""`; ahora el intercambio
  marcador/vídeo no ejecuta `pack_forget()` en cada fotograma.
- **LEV-3** (cv2.putText no dibuja la Ñ): nueva utilidad
  `utilidades/texto_cv.py` (`poner_texto`) que dibuja la Ñ como N con
  virgulilla y de-acenta las vocales; la usan las superposiciones
  «Meta:» y «Detectado:» de ambos módulos de práctica.
- **LEV-4** (confusión M→N): resuelta con las poses y rasgos nuevos
  (M 96 % / N 92 % con jitter realista; antes 51 % / 53 %).
- **LEV-5** (credenciales admin fijas en el código): la contraseña del
  administrador vive ahora HASHEADA (PBKDF2-HMAC-SHA256, salt propio)
  en una tabla `admin` separada de las cuentas de estudiantes, se
  siembra en el primer arranque y se cambia desde el Panel de
  administración («Usuarios registrados»). La variable de entorno
  `LSV_ADMIN_PASS` permite fijarla en instalaciones compartidas. La
  pantalla de inicio ya no muestra la contraseña.
- **LEV-6** (escrituras sin lock en `utilidades/camara.py`): los
  cambios de estado del hilo de captura (`disponible`, `error`,
  `_ejecutar`) y la propiedad `abriendo` se hacen ahora bajo el mismo
  bloqueo, de forma atómica respecto a la interfaz.

### Pruebas

- `suite_correcciones_lsv.py` (nueva, 19 pruebas): 27/27 en poses
  limpias, umbral de exactitud con jitter realista, integridad SHA-256
  (incluido un .pkl alterado que debe fallar), escenario MED-1 que
  ejecuta el código real de ambas pantallas con dependencias
  sustituidas, saludos/despedidas por palabras completas, búsqueda del
  chatbot, dibujo de la Ñ y ciclo completo de la contraseña admin.
- La suite de la auditoría pasa 22/22 (su prueba de normalización
  «Anónimo» consulta ahora la BD directamente: antes dependía de que la
  marca quedara dentro del Top-10 y fallaba por diseño).

## 11. Ronda de ajustes de interfaz (visibilidad y GIFs)

Tres defectos de presentación detectados usando la aplicación con la
ventana en su tamaño por defecto (1150x720):

1. **Consejos del tutorial desplazados fuera de pantalla.** La banda
   inferior de «Consejos de dactilología» necesitaba ~160 px extra: el
   contenido vertical total (~800 px) excedía el área visible (~680 px)
   y los consejos quedaban cortados por el borde inferior. Los consejos
   se movieron a la columna izquierda, justo debajo de la rejilla de
   letras (donde había ~350 px sin usar), el panel de detalle se
   compactó ligeramente y la descripción ajusta su ajuste de línea al
   ancho real de la columna (`_al_redimensionar_detalle`). Ningún
   consejo se eliminó y todo cabe sin recortes.
2. **«Nueva frase» inaccesible en «Aprender frases».** El panel derecho
   apilaba ~680 px de contenido en ~600 px disponibles, de modo que
   «Nueva frase», «Saltar letra», «Rendirse» y «Ver ranking» caían bajo
   el borde inferior. La barra de acciones ahora se empaqueta primero y
   desde abajo (side=BOTTOM), así no puede ser empujada fuera de la
   pantalla por el crecimiento del resto del contenido; «Saltar letra»
   y «Rendirse» comparten una fila de dos columnas y el bloque se
   compactó (tipografías de la frase, el progreso y la letra objetivo
   reducidas un punto). Los cuatro botones quedan visibles incluso con
   la ronda activa (frase y pista en pantalla).
3. **GIFs animados desaparecidos.** La carpeta `datos/gifs/` no venía
   en el paquete: el tutorial y «Aprender letras» caían siempre al
   esquema estático. Se regeneraron los 29 GIF (A–Z, Ñ, CH, LL) con
   `scripts/generar_gifs_lsv.py` a partir de las poses CORREGIDAS del
   reconocedor v2, de modo que la animación es coherente con lo que la
   aplicación detecta.

### Pruebas de esta ronda

- `scripts/smoke_ui.py` (nuevo, 20 comprobaciones): abre la aplicación
  real, inicia sesión y recorre las 7 pantallas midiendo el rectángulo
  de cada widget contra el área visible de la ventana. Resultado: 20/20,
  cero widgets recortados en 1150x720 y también en el tamaño mínimo
  960x640; GIF activo en A, K, S, T, Z, Ñ, CH y LL; ronda de «Aprender
  frases» iniciada en modo teclado sin cámara.
- `scripts/suite_correcciones_lsv.py`: sigue en 19/19 tras los cambios.
- flake8 en los archivos tocados: mismas 52 observaciones de estilo que
  la ronda anterior (sangría colgante propia del proyecto); ninguna
  nueva introducida.

## 12. Botón «Ayuda» con el GIF de la seña (Aprender frases)

Sustitución del botón «Saltar letra (+1 error)»: saltar una letra sin
formarla contradecía el propósito didáctico del módulo (y además
sumaba un error al registro de la ronda). Los cambios:

1. **Botón «Ayuda (ver la seña)».** Abre `gui/ayuda_sena.py` (nuevo):
   una ventana flotante pequeña con el GIF animado de la letra que
   debe formarse ahora (los mismos `datos/gifs/` del tutorial), su
   descripción didáctica, botón «¡Entendido, sigo!», cierre con Esc y
   autocierre a los 10 segundos con cuenta regresiva. No usa grab_set
   y no roba el foco (se lo devuelve a la ventana principal, porque
   los eventos de teclado de una Toplevel no pasan por los bindtags de
   la raíz y el modo teclado se rompería), de modo que la ronda y el
   modo teclado siguen funcionando con la ayuda abierta. Se posiciona
   sobre el panel de controles (derecha) para no tapar el video de la
   cámara (izquierda), y si faltara el GIF la descripción didáctica
   queda como respaldo.
2. **Aviso automático por acumulación de errores.** Si el usuario
   acumula más de 5 errores formando la MISMA letra
   (`ERRORES_PARA_AYUDA`), el módulo abre esa misma ventana en modo
   «sugerida» (título motivacional «¿Te atascaste con la «X»? Mira la
   seña:») una única vez por letra. El contador `errores_letra` se
   reinicia al avanzar de letra o al empezar otra ronda, así que el
   aviso puede volver a salir con la siguiente letra problemática; el
   botón «Ayuda» permanece disponible siempre. La ventana se cierra al
   terminar la ronda, rendirse o salir de la pantalla (sin dejar
   temporizadores sueltos).

### Pruebas de esta ronda

- `scripts/smoke_ui.py` ampliado de 20 a 25 comprobaciones: visibilidad
  del botón «Ayuda» (estado inicial y ronda activa), apertura de la
  ventana sin detener la ronda, GIF de la seña animándose, cierre
  limpio, aviso automático tras 6 errores con la misma letra y no
  repetición del aviso con más errores. Resultado: 25/25.
- flake8 en los archivos tocados (`gui/ayuda_sena.py`,
  `gui/pantallas/pantalla_juego.py`, `scripts/smoke_ui.py`): sin
  observaciones nuevas respecto de la ronda anterior.

## 13. Cierre de la aplicación sin bloqueos (cuelgue «No responde»)

Reporte del usuario: al cerrar la ventana durante una práctica, la
aplicación se congelaba por completo («No responde») y había que matar el
proceso con Ctrl+C. El terminal mostraba:

```
Exception in Tkinter callback
  aplicacion.py al_cerrar → reconocedor.liberar()
  detector_manos.py liberar → localizador.close()
  hand_landmarker.py close → executor.submit(dispatch_and_free).result()
  concurrent/futures result → threading.wait → waiter.acquire()
KeyboardInterrupt
Exception ignored on threading shutdown …
```

Causa raíz: el `close()` de la API de tareas de MediaPipe delega la orden
a un ejecutor interno y espera el resultado SIN límite de tiempo. Esa
espera se quedó colgada (defecto conocido de esa API: el landmarker se
crea en el hilo de carga en segundo plano y se cierra desde el hilo de la
interfaz; además el equipo de prueba usa Python 3.14, aún no soportado
oficialmente por MediaPipe) y el hilo de la interfaz quedaba secuestrado
dentro de `al_cerrar()`. El Ctrl+C interrumpía la espera y, al morir el
proceso, los hilos internos de MediaPipe seguían atascados
(«Exception ignored on threading shutdown»).

Corrección en tres capas (ninguna cambia el comportamiento normal):

1. `reconocimiento/detector_manos.py` — `liberar()` ya nunca bloquea al
   llamador: marca el detector como cerrado ANTES de liberar (los bucles
   dejan de usarlo), ejecuta el `close()` real en un hilo vigilante
   (demonio) y espera con tope de 3 s; si no termina, lo abandona (el
   proceso va a terminar y el sistema operativo reclama los recursos) y
   devuelve False. Además un candado (`Lock`) garantiza que `detectar()`
   y `liberar()` nunca convivan: `detectar()` toma el candado con tope
   de 0.5 s y, tras liberar o con el candado ocupado, devuelve
   `(fotograma, None)` sin excepciones (el bucle de la interfaz termina
   con naturalidad).
2. `reconocimiento/reconocedor_lsv.py` — `liberar()` idempotente que
   informa si el cierre fue limpio; `predecir_fotograma()` devuelve
   valores neutros tras liberar; la propiedad `detector` no recrea un
   landmarker en pleno apagado.
3. `gui/aplicacion.py` + `main.py` — `al_cerrar()` idempotente: detiene
   la cámara, espera un margen breve al hilo de carga del reconocedor
   (primera ejecución: entrenamiento/descarga) y libera sin bloquearse.
   Ctrl+C ahora cierra ordenado también. Si el cierre interno quedó
   atascado, `main()` termina el proceso de inmediato con `os._exit(0)`
   —seguro: la BD abre/cierra su conexión en cada operación—, lo que
   elimina el cuelgue final de «threading shutdown».

### Pruebas de esta ronda

- `scripts/prueba_cierre_sin_bloqueo.py` (nuevo, 11 comprobaciones):
  reproduce el cuelgue con un detector falso cuyo `close()` nunca
  regresa y verifica las tres capas: tope de `liberar()`, `detectar()`
  instantáneo tras liberar, idempotencia, tope del candado, cierre
  limpio normal, aviso de atasco, neutralidad de `predecir_fotograma()`
  y `al_cerrar()` acotado con la ventana destruida. Resultado: 11/11.
- `scripts/smoke_ui.py`: sigue en 25/25 tras los cambios.
- `scripts/suite_correcciones_lsv.py`: sigue en 19/19 (reconocedor 27/27
  incluido).
- flake8 en los archivos tocados: ninguna observación nueva respecto de
  la ronda anterior.
