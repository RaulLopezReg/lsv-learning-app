# -*- coding: utf-8 -*-
"""Smoke test de UI de «Aprendo LSV» bajo Xvfb (sin cámara).

Verifica empíricamente los tres problemas reportados por el usuario:
  1) Tutorial: los consejos de dactilología quedan COMPLETAMENTE visibles.
  2) Aprender frases: «Nueva frase», «Ayuda», «Rendirse» y
     «Ver ranking» quedan completamente visibles, incluso en el peor
     caso (ronda activa con frase y pista en pantalla).
  3) Los GIFs de referencia cargan en tutorial y en «Aprender letras».

Además, desde la ronda del botón «Ayuda»:
  4) «Ayuda» abre una ventana flotante con el GIF de la seña de la
     letra objetivo, sin bloquear ni detener la ronda (y cerrando
     limpia), y el aviso automático aparece al acumular más de 5
     errores formando la MISMA letra, una sola vez por letra.

Método: se recorren TODOS los widgets (labels, botones, canvases,
checkboxes, radios, entries, comboboxes, treeviews) de cada pantalla y se
comprueba que su rectángulo quede dentro del área visible de la ventana
(1150x720 por defecto). Un solo widget recortado falla la prueba.

La sesión de prueba es de solo lectura: entra como administrador, no
escribe puntajes y no toca la base de datos.

Uso (desde la raíz del proyecto):
    python scripts/smoke_ui.py                # con pantalla (Windows/macOS/Linux con X)
    xvfb-run -a python scripts/smoke_ui.py   # Linux sin pantalla (CI)
"""

import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.chdir(BASE)

import tkinter as tk  # noqa: E402
from tkinter import ttk  # noqa: E402

PRUEBAS = []


def registrar(nombre, ok, detalle=""):
    PRUEBAS.append((nombre, bool(ok), detalle))
    print(f"  [{'OK   ' if ok else 'FALLO'}] {nombre}"
          + (f"  -> {detalle}" if detalle and not ok else ""))


from gui.aplicacion import AplicacionLSV  # noqa: E402

app = AplicacionLSV()


def bombear(n=10, pausa_ms=25):
    """Bombea eventos de Tkinter (update + pausa) n veces."""
    for _ in range(n):
        app.root.update_idletasks()
        app.root.update()
        time.sleep(pausa_ms / 1000.0)


bombear(12)

# ----------------------------------------------------------------------
# Login de administrador (de aquí en adelante la sesión es de solo
# lectura: no se escriben puntajes ni se altera la base de datos).
# ----------------------------------------------------------------------
ok_login = app.iniciar_sesion("admin", "admin123")
registrar("Login del administrador (PBKDF2)", ok_login)
if not ok_login:
    print("\nNo se pudo iniciar sesión: abortando.")
    sys.exit(1)
app.mostrar_aplicacion_principal()
bombear(12)

CLASES = (tk.Label, tk.Button, tk.Canvas, tk.Checkbutton, tk.Radiobutton,
          tk.Entry, ttk.Combobox, ttk.Treeview)


def widgets_recortados(marco, tolerancia=0):
    """Rectángulos de widgets activos que salgan del área de la ventana."""
    recortados = []

    def recorrer(w):
        try:
            hijos = w.winfo_children()
        except tk.TclError:
            hijos = []
        for hijo in hijos:
            recorrer(hijo)
        try:
            if not w.winfo_ismapped():
                return
        except tk.TclError:
            return
        if isinstance(w, CLASES):
            x1, y1 = w.winfo_rootx(), w.winfo_rooty()
            x2, y2 = x1 + w.winfo_width(), y1 + w.winfo_height()
            rx, ry = app.root.winfo_rootx(), app.root.winfo_rooty()
            rw, rh = app.root.winfo_width(), app.root.winfo_height()
            if (x1 < rx - tolerancia or y1 < ry - tolerancia or
                    x2 > rx + rw + tolerancia or y2 > ry + rh + tolerancia):
                texto = ""
                try:
                    texto = str(w.cget("text"))[:40].replace("\n", " ")
                except Exception:
                    pass
                recortados.append((type(w).__name__, texto, (x1, y1, x2, y2)))

    recorrer(marco)
    return recortados


def ir_a(nombre):
    app.mostrar_pantalla(nombre)
    bombear(14)
    marco = app.area_contenido.winfo_children()[0]
    return marco, getattr(marco, "_screen_ref", None)


# ----------------------------------------------------------------------
# 1) TUTORIAL: consejos visibles + GIFs activos
# ----------------------------------------------------------------------
print("\n— Tutorial —")
marco, pant = ir_a("tutorial")
recortes = widgets_recortados(marco)
registrar("Tutorial: ningún widget recortado (ventana 1150x720)",
          not recortes, str(recortes))

# Los seis consejos, visibles al 100 %
consejos = []

def _buscar_consejos(w):
    try:
        for h in w.winfo_children():
            _buscar_consejos(h)
    except tk.TclError:
        return
    try:
        if isinstance(w, tk.Label) and str(w.cget("text")).startswith("•"):
            consejos.append(w)
    except Exception:
        pass

_buscar_consejos(marco)
registrar("Tutorial: hay 6 consejos de dactilología", len(consejos) == 6,
          f"encontrados {len(consejos)}")
rx, ry = app.root.winfo_rootx(), app.root.winfo_rooty()
rb = ry + app.root.winfo_height()
ultimo = max((c.winfo_rooty() + c.winfo_height()) for c in consejos) \
    if consejos else 10 ** 9
registrar("Tutorial: el último consejo queda dentro de la ventana",
          ultimo <= rb, f"borde inferior del consejo {ultimo} vs ventana {rb}")

# GIFs: A la letra inicial y las poses corregidas
ok_gifs = True
detalle_gif = ""
for letra in ("A", "K", "S", "T", "Z", "Ñ", "CH", "LL"):
    pant._seleccionar(letra)
    bombear(4)
    if not pant.reproductor.cargando:
        ok_gifs = False
        detalle_gif += f"{letra} sin GIF; "
registrar("Tutorial: GIF animado activo en A, K, S, T, Z, Ñ, CH y LL",
          ok_gifs, detalle_gif)
recortes = widgets_recortados(marco)
registrar("Tutorial: nada recortado tras navegar por las letras",
          not recortes, str(recortes))

# ----------------------------------------------------------------------
# 2) APRENDER LETRAS: GIF de referencia visible
# ----------------------------------------------------------------------
print("\n— Aprender letras —")
marco, pant = ir_a("letras")
recortes = widgets_recortados(marco)
registrar("Aprender letras: ningún widget recortado", not recortes,
          str(recortes))
# El GIF se anima con la letra activa: inicia una práctica en modo
# teclado (sin cámara) y comprueba la pista visual.
pant.usar_camara = False
pant.var_usar_camara.set(False)
pant._comenzar_practica()
bombear(10)
registrar("Aprender letras: práctica iniciada en modo teclado",
          pant.practica_activa and pant.letra_actual in "ABCDEFGHIJKLMNÑOPQRSTUVWXYZ",
          f"letra={pant.letra_actual!r}")
gif_ok = pant.reproductor_gif.cargando
registrar("Aprender letras: GIF de la seña activo", gif_ok)
recortes = widgets_recortados(marco)
registrar("Aprender letras: ningún widget recortado con la práctica activa",
          not recortes, str(recortes))

# ----------------------------------------------------------------------
# 3) APRENDER FRASES: botones accesibles (estado inicial y peor caso)
# ----------------------------------------------------------------------
print("\n— Aprender frases —")
marco, pant = ir_a("juego")
recortes = widgets_recortados(marco)
registrar("Aprender frases: ningún widget recortado (estado inicial)",
          not recortes, str(recortes))

botones_ok = all(b.winfo_rooty() + b.winfo_height()
                 <= app.root.winfo_rooty() + app.root.winfo_height()
                 for b in (pant.boton_nueva, pant.boton_ayuda,
                           pant.boton_rendirse, pant.boton_ranking))
registrar("Aprender frases: Nueva frase/Ayuda/Rendirse/Ranking visibles",
          botones_ok)

# Peor caso: ronda activa en modo teclado (sin cámara), frase + pista
pant.usar_camara = False
pant.var_usar_camara.set(False)
pant._nueva_frase()
bombear(16)
registrar("Aprender frases: ronda iniciada en modo teclado",
          pant.juego_activo, f"frase={pant.frase_actual}")
recortes = widgets_recortados(marco)
registrar("Aprender frases: ningún widget recortado con la ronda activa",
          not recortes, str(recortes))
botones_ok = all(b.winfo_rooty() + b.winfo_height()
                 <= app.root.winfo_rooty() + app.root.winfo_height()
                 for b in (pant.boton_nueva, pant.boton_ayuda,
                           pant.boton_rendirse, pant.boton_ranking))
registrar("Aprender frases: botones visibles con la ronda activa",
          botones_ok)
registrar("Aprender frases: la pista es visible en pantalla",
          bool(str(pant.etiqueta_pista.cget("text")).strip()))

# Botón «Ayuda»: ventana flotante con el GIF de la seña, sin bloquear
pant._mostrar_ayuda()
bombear(6)
ayuda_viva = (pant.ventana_ayuda is not None
              and pant.ventana_ayuda.viva())
registrar("Aprender frases: «Ayuda» abre la ventana sin detener la ronda",
          ayuda_viva and pant.juego_activo,
          f"ventana_ayuda={pant.ventana_ayuda!r} "
          f"juego_activo={pant.juego_activo}")
gif_ayuda = (pant.ventana_ayuda is not None
             and pant.ventana_ayuda.reproductor.cargando)
registrar("Aprender frases: la ventana de ayuda anima el GIF de la seña",
          gif_ayuda)
pant._cerrar_ayuda()
bombear(3)
registrar("Aprender frases: la ventana de ayuda se cierra limpia",
          pant.ventana_ayuda is None and pant.juego_activo)

# Aviso automático: más de 5 errores con la MISMA letra → ayuda sugerida
objetivo = pant._letra_objetivo()
erronea = "Z" if objetivo != "Z" else "X"
for _ in range(6):
    pant._procesar_letra_detectada(erronea)
bombear(4)
registrar("Aprender frases: aviso de ayuda tras más de 5 errores en una letra",
          pant.ventana_ayuda is not None and pant.ventana_ayuda.sugerida,
          f"errores_letra={pant.errores_letra} objetivo={objetivo!r}")
pant._cerrar_ayuda()
bombear(2)
for _ in range(3):   # más errores con la misma letra: no vuelve a abrirse
    pant._procesar_letra_detectada(erronea)
bombear(3)
registrar("Aprender frases: el aviso se sugiere una sola vez por letra",
          pant.ventana_ayuda is None,
          f"ventana_ayuda={pant.ventana_ayuda!r}")
pant._cerrar_ayuda()

# ----------------------------------------------------------------------
# 4) Resto de pantallas (regresión de visibilidad)
# ----------------------------------------------------------------------
print("\n— Resto de pantallas —")
for nombre in ("inicio", "ranking", "chatbot", "admin"):
    marco, _ = ir_a(nombre)
    recortes = widgets_recortados(marco)
    registrar(f"Pantalla «{nombre}»: ningún widget recortado", not recortes,
              str(recortes))

# ----------------------------------------------------------------------
# 5) Informativo: tamaño mínimo soportado (960x640)
# ----------------------------------------------------------------------
print("\n— Tamaño mínimo 960x640 (informativo) —")
app.root.geometry("960x640")
bombear(14)
for nombre in ("tutorial", "juego"):
    marco, _ = ir_a(nombre)
    recortes = widgets_recortados(marco)
    print(f"    minsize {nombre}: {len(recortes)} widget(s) recortado(s)"
          + (f" -> {recortes}" if recortes else ""))
app.root.geometry("1150x720")
bombear(8)

# ----------------------------------------------------------------------
# Cierre y resumen
# ----------------------------------------------------------------------
app.al_cerrar()

fallos = [p for p in PRUEBAS if not p[1]]
print("\n" + "=" * 78)
print(f"Smoke test de UI: {len(PRUEBAS)} comprobaciones · "
      f"{len(PRUEBAS) - len(fallos)} OK · {len(fallos)} fallos")
for nombre, _, detalle in fallos:
    print(f"  FALLO: {nombre} -> {detalle}")
sys.exit(1 if fallos else 0)
