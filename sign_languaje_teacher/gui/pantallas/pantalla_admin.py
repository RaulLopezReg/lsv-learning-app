# -*- coding: utf-8 -*-
"""
Pantalla de administración: gestión CRUD de las frases de «Aprender frases».
"""

import tkinter as tk
from tkinter import ttk, messagebox

from utilidades.constantes import (
    COLORES, NIVELES_DIFICULTAD, LIMITES_CARACTERES_FRASE,
    MINIMOS_CARACTERES_FRASE,
)


class PantallaAdmin:
    """Panel de administración de la base de datos (solo administrador).

    Pestañas: «Frases» (CRUD de las frases de «Aprender frases») y
    «Usuarios registrados» (listado y eliminación de las cuentas
    individuales de los estudiantes).
    """

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.id_editando = None
        self._construir_ui()
        self._cargar_frases()
        self._cargar_usuarios()

    def _construir_ui(self):
        tk.Label(self.parent, text="Panel de administración",
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 26, "bold"), anchor="w").pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.parent,
            text="Gestión de la base de datos: frases de «Aprender frases» "
                 "y cuentas de estudiantes registradas",
            bg=COLORES["claro"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 12), anchor="w").pack(fill=tk.X, pady=(0, 15))

        # Pestañas: el administrador es el único rol con acceso a la base
        # de datos (el elemento «admin» del menú solo existe para su rol).
        self.notebook = ttk.Notebook(self.parent)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        pestana_frases = tk.Frame(self.notebook, bg=COLORES["claro"])
        pestana_usuarios = tk.Frame(self.notebook, bg=COLORES["claro"])
        self.notebook.add(pestana_frases, text="  Frases  ")
        self.notebook.add(pestana_usuarios, text="  Usuarios registrados  ")
        self.notebook.bind("<<NotebookTabChanged>>", self._al_cambiar_pestana)

        self._construir_formulario(pestana_frases)
        self._construir_listado(pestana_frases)
        self._construir_usuarios(pestana_usuarios)

    def _al_cambiar_pestana(self, evento=None):
        """Refresca las cuentas cada vez que se abre su pestaña."""
        try:
            indice = self.notebook.index(self.notebook.select())
        except Exception:
            return
        if indice == 1:
            self._cargar_usuarios()

    def _construir_formulario(self, parent):
        formulario = tk.Frame(parent, bg=COLORES["blanco"],
                              highlightbackground=COLORES["borde"],
                              highlightthickness=1, width=400)
        formulario.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 15))
        formulario.pack_propagate(False)

        self.titulo_formulario = tk.Label(formulario, text="Agregar nueva frase",
            bg=COLORES["blanco"], fg=COLORES["primario"],
            font=("Segoe UI", 16, "bold"))
        self.titulo_formulario.pack(anchor="w", padx=15, pady=(15, 15))

        marco_texto = tk.Frame(formulario, bg=COLORES["blanco"])
        marco_texto.pack(fill=tk.X, padx=15, pady=5)
        tk.Label(marco_texto, text="Texto de la frase:*", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill=tk.X)
        self.entrada_texto = tk.Text(marco_texto, height=3, font=("Segoe UI", 11),
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"], bd=1,
            relief="solid", wrap=tk.WORD)
        self.entrada_texto.pack(fill=tk.X, pady=(3, 0))
        self.entrada_texto.bind("<KeyRelease>", self._normalizar_texto_frase)

        # Contador en vivo: muestra cuántos caracteres lleva la frase y
        # el máximo de la dificultad elegida (se pone rojo si se pasa).
        self.etiqueta_contador = tk.Label(marco_texto, text="",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 9), anchor="e")
        self.etiqueta_contador.pack(fill=tk.X, pady=(2, 0))

        marco_dif = tk.Frame(formulario, bg=COLORES["blanco"])
        marco_dif.pack(fill=tk.X, padx=15, pady=10)
        tk.Label(marco_dif, text="Dificultad:*", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill=tk.X)
        self.var_dificultad = tk.StringVar(value=NIVELES_DIFICULTAD[0])
        ttk.Combobox(marco_dif, textvariable=self.var_dificultad,
                     values=NIVELES_DIFICULTAD, font=("Segoe UI", 11),
                     state="readonly").pack(fill=tk.X, pady=(3, 0))
        # Al cambiar la dificultad cambia el rango permitido: refresca
        # el contador de caracteres.
        self.var_dificultad.trace_add("write", self._actualizar_contador)

        marco_pista = tk.Frame(formulario, bg=COLORES["blanco"])
        marco_pista.pack(fill=tk.X, padx=15, pady=5)
        tk.Label(marco_pista, text="Pista (opcional):", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 10, "bold"),
                 anchor="w").pack(fill=tk.X)
        self.entrada_pista = tk.Entry(marco_pista, font=("Segoe UI", 11),
            bg=COLORES["claro"], fg=COLORES["texto_oscuro"], bd=1, relief="solid")
        self.entrada_pista.pack(fill=tk.X, pady=(3, 0))

        botones = tk.Frame(formulario, bg=COLORES["blanco"])
        botones.pack(fill=tk.X, padx=15, pady=(15, 10))
        self.boton_guardar = tk.Button(botones, text="Agregar frase",
            bg=COLORES["exito"], fg=COLORES["blanco"],
            font=("Segoe UI", 11, "bold"), bd=0, padx=20, pady=10, cursor="hand2",
            command=self._guardar_frase)
        self.boton_guardar.pack(fill=tk.X, pady=(0, 5))
        self.boton_cancelar = tk.Button(botones, text="Cancelar edición",
            bg=COLORES["texto_claro"], fg=COLORES["blanco"],
            font=("Segoe UI", 10), bd=0, padx=15, pady=8, cursor="hand2",
            state="disabled", command=self._cancelar_edicion)
        self.boton_cancelar.pack(fill=tk.X)

        tk.Label(formulario,
            text="* Campos obligatorios\nLas frases se guardan en MAYÚSCULAS "
                 "y sin tildes (la dactilología no deletrea acentos).\n"
                 "Longitud: Fácil 1–7 · Normal 8–20 · Difícil 21–50 "
                 "caracteres (espacios incluidos).\nNo se admiten frases "
                 "repetidas.",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 9), anchor="w", justify=tk.LEFT
            ).pack(anchor="w", padx=15, pady=(10, 0))
        self._actualizar_contador()

    def _construir_listado(self, parent):
        listado = tk.Frame(parent, bg=COLORES["blanco"],
                           highlightbackground=COLORES["borde"], highlightthickness=1)
        listado.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        encabezado = tk.Frame(listado, bg=COLORES["blanco"])
        encabezado.pack(fill=tk.X, padx=15, pady=(10, 5))
        tk.Label(encabezado, text="Frases existentes", bg=COLORES["blanco"],
                 fg=COLORES["texto_oscuro"], font=("Segoe UI", 16, "bold")
                 ).pack(side=tk.LEFT)

        filtro = tk.Frame(encabezado, bg=COLORES["blanco"])
        filtro.pack(side=tk.RIGHT)
        tk.Label(filtro, text="Filtro:", bg=COLORES["blanco"],
                 fg=COLORES["texto_claro"], font=("Segoe UI", 10)
                 ).pack(side=tk.LEFT, padx=(0, 5))
        self.var_filtro = tk.StringVar(value="Todas")
        combo = ttk.Combobox(filtro, textvariable=self.var_filtro,
            values=["Todas"] + NIVELES_DIFICULTAD, font=("Segoe UI", 10),
            state="readonly", width=10)
        combo.pack(side=tk.LEFT)
        combo.bind("<<ComboboxSelected>>", lambda e: self._cargar_frases())
        tk.Button(filtro, text="\u27F3", bg=COLORES["primario"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=8, pady=2, cursor="hand2", command=self._cargar_frases
                  ).pack(side=tk.LEFT, padx=(5, 0))

        self.etiqueta_conteo = tk.Label(listado, text="", bg=COLORES["blanco"],
            fg=COLORES["texto_claro"], font=("Segoe UI", 10))
        self.etiqueta_conteo.pack(anchor="w", padx=15, pady=(0, 5))

        marco_arbol = tk.Frame(listado, bg=COLORES["blanco"])
        marco_arbol.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)
        barra = ttk.Scrollbar(marco_arbol)
        barra.pack(side=tk.RIGHT, fill=tk.Y)
        self.arbol = ttk.Treeview(marco_arbol,
            columns=("ID", "Frase", "Dificultad", "Pista"),
            displaycolumns=("Frase", "Dificultad", "Pista"),
            show="headings", yscrollcommand=barra.set)
        self.arbol.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        barra.config(command=self.arbol.yview)

        self.arbol.heading("ID", text="ID")
        self.arbol.heading("Frase", text="Frase")
        self.arbol.heading("Dificultad", text="Dificultad")
        self.arbol.heading("Pista", text="Pista")
        self.arbol.column("ID", width=40, anchor="center")
        self.arbol.column("Frase", width=220)
        self.arbol.column("Dificultad", width=80, anchor="center")
        self.arbol.column("Pista", width=170)

        acciones = tk.Frame(listado, bg=COLORES["blanco"])
        acciones.pack(fill=tk.X, padx=15, pady=(5, 15))
        tk.Button(acciones, text="Editar seleccionada", bg=COLORES["acento"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=15, pady=8, cursor="hand2", command=self._editar_seleccionada
                  ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Button(acciones, text="Eliminar seleccionada", bg=COLORES["peligro"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=15, pady=8, cursor="hand2", command=self._eliminar_seleccionada
                  ).pack(side=tk.LEFT)

    # ------------------------------------------------------------------
    # Operaciones
    # ------------------------------------------------------------------
    def _normalizar_texto_frase(self, *_):
        texto = self.entrada_texto.get("1.0", "end-1c")
        texto_mayusculas = texto.upper()
        if texto != texto_mayusculas:
            prefijo_cursor = self.entrada_texto.get(
                "1.0", tk.INSERT).upper()
            self.entrada_texto.delete("1.0", tk.END)
            self.entrada_texto.insert("1.0", texto_mayusculas)
            self.entrada_texto.mark_set(
                tk.INSERT, f"1.0 + {len(prefijo_cursor)} chars")
        self._actualizar_contador()

    def _actualizar_contador(self, *_):
        """Refresca «n / máximo» según la dificultad elegida.

        La longitud se cuenta igual que en la capa de datos: sobre el
        texto normalizado (mayúsculas, espacios simples), contando los
        espacios entre palabras. Si se supera el máximo, el contador se
        muestra en rojo antes de intentar guardar.
        """
        dificultad = self.var_dificultad.get()
        minimo = MINIMOS_CARACTERES_FRASE[dificultad]
        limite = LIMITES_CARACTERES_FRASE.get(dificultad, 50)
        texto = self.entrada_texto.get("1.0", tk.END).strip()
        n = len(" ".join(texto.split()))
        self.etiqueta_contador.config(
            text=f"{n} caracteres ({minimo}–{limite} para «{dificultad}»)",
            fg=(COLORES["peligro"] if n < minimo or n > limite
                else COLORES["texto_claro"]))

    def _cargar_frases(self):
        for item in self.arbol.get_children():
            self.arbol.delete(item)

        filtro = self.var_filtro.get()
        if filtro == "Todas":
            frases = self.app.db.obtener_todas_las_frases()
        else:
            frases = self.app.db.obtener_frases_por_dificultad(filtro)

        for frase in frases:
            self.arbol.insert("", "end", values=(
                frase["id"], frase["texto"], frase["dificultad"],
                frase.get("pista") or ""))

        conteo = self.app.db.contar_por_dificultad()
        self.etiqueta_conteo.config(
            text=(f"Total: {sum(conteo.values())} "
                  f"(Fácil: {conteo.get('Fácil', 0)}, "
                  f"Normal: {conteo.get('Normal', 0)}, "
                  f"Difícil: {conteo.get('Difícil', 0)})"))

    def _guardar_frase(self):
        texto = self.entrada_texto.get("1.0", tk.END).strip().upper()
        dificultad = self.var_dificultad.get()
        pista = self.entrada_pista.get().strip()

        # La validación completa (texto vacío, caracteres permitidos,
        # longitud según la dificultad y duplicados) vive en la capa de
        # datos (GestorBD) y se comunica con ValueError: aquí solo se
        # muestra el mensaje al administrador.
        try:
            if self.id_editando:
                self.app.db.actualizar_frase(
                    self.id_editando, texto, dificultad, pista or None)
                messagebox.showinfo("Listo",
                                    "Frase actualizada correctamente.")
            else:
                self.app.db.agregar_frase(texto, dificultad, pista or None)
                messagebox.showinfo("Listo", "Frase agregada correctamente.")
        except ValueError as error:
            messagebox.showwarning("Error de validación", str(error))
            return

        self._cancelar_edicion()
        self._cargar_frases()

    def _editar_seleccionada(self):
        seleccion = self.arbol.selection()
        if not seleccion:
            messagebox.showinfo("Selecciona una frase",
                                "Selecciona una frase para editar.")
            return
        valores = self.arbol.item(seleccion[0], "values")
        self.id_editando = valores[0]

        self.entrada_texto.delete("1.0", tk.END)
        self.entrada_texto.insert("1.0", valores[1])
        self.var_dificultad.set(valores[2])
        self.entrada_pista.delete(0, tk.END)
        if valores[3]:
            self.entrada_pista.insert(0, valores[3])
        self._actualizar_contador()

        self.titulo_formulario.config(text="Editar frase")
        self.boton_guardar.config(text="Actualizar frase", bg=COLORES["acento"])
        self.boton_cancelar.config(state="normal")

    def _eliminar_seleccionada(self):
        seleccion = self.arbol.selection()
        if not seleccion:
            messagebox.showinfo("Selecciona una frase",
                                "Selecciona una frase para eliminar.")
            return
        valores = self.arbol.item(seleccion[0], "values")
        if messagebox.askyesno("Confirmar eliminación",
                f"¿Seguro que quieres eliminar esta frase?\n\n«{valores[1]}»"):
            if self.app.db.eliminar_frase(valores[0]):
                messagebox.showinfo("Eliminada", "Frase eliminada correctamente.")
                if self.id_editando == valores[0]:
                    self._cancelar_edicion()
                self._cargar_frases()
            else:
                messagebox.showerror("Error", "No se pudo eliminar la frase.")

    def _cancelar_edicion(self):
        self.id_editando = None
        self.entrada_texto.delete("1.0", tk.END)
        self.var_dificultad.set(NIVELES_DIFICULTAD[0])
        self.entrada_pista.delete(0, tk.END)
        self._actualizar_contador()
        self.titulo_formulario.config(text="Agregar nueva frase")
        self.boton_guardar.config(text="Agregar frase", bg=COLORES["exito"])
        self.boton_cancelar.config(state="disabled")

    # ------------------------------------------------------------------
    # Usuarios registrados (pestaña del panel de administración)
    # ------------------------------------------------------------------
    def _construir_usuarios(self, parent):
        """Pestaña de cuentas: listado y eliminación por parte del admin."""
        marco = tk.Frame(parent, bg=COLORES["blanco"],
                         highlightbackground=COLORES["borde"],
                         highlightthickness=1)
        marco.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        encabezado = tk.Frame(marco, bg=COLORES["blanco"])
        encabezado.pack(fill=tk.X, padx=15, pady=(10, 5))
        tk.Label(encabezado, text="Cuentas de estudiantes registradas",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 16, "bold")).pack(side=tk.LEFT)
        tk.Button(encabezado, text="⟳ Actualizar", bg=COLORES["primario"],
                  fg=COLORES["blanco"], font=("Segoe UI", 10, "bold"), bd=0,
                  padx=10, pady=4, cursor="hand2", command=self._cargar_usuarios
                  ).pack(side=tk.RIGHT)

        self.etiqueta_usuarios = tk.Label(marco, text="", bg=COLORES["blanco"],
            fg=COLORES["texto_claro"], font=("Segoe UI", 10))
        self.etiqueta_usuarios.pack(anchor="w", padx=15, pady=(0, 5))

        marco_arbol = tk.Frame(marco, bg=COLORES["blanco"])
        marco_arbol.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)
        barra = ttk.Scrollbar(marco_arbol)
        barra.pack(side=tk.RIGHT, fill=tk.Y)
        self.arbol_usuarios = ttk.Treeview(marco_arbol,
            columns=("ID", "Usuario", "Registro"),
            displaycolumns=("Usuario", "Registro"),
            show="headings", yscrollcommand=barra.set)
        self.arbol_usuarios.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        barra.config(command=self.arbol_usuarios.yview)

        self.arbol_usuarios.heading("ID", text="ID")
        self.arbol_usuarios.heading("Usuario", text="Nombre de usuario")
        self.arbol_usuarios.heading("Registro", text="Fecha de registro")
        self.arbol_usuarios.column("ID", width=50, anchor="center")
        self.arbol_usuarios.column("Usuario", width=220)
        self.arbol_usuarios.column("Registro", width=150, anchor="center")

        acciones = tk.Frame(marco, bg=COLORES["blanco"])
        acciones.pack(fill=tk.X, padx=15, pady=(5, 15))
        tk.Button(acciones, text="Eliminar cuenta seleccionada",
                  bg=COLORES["peligro"], fg=COLORES["blanco"],
                  font=("Segoe UI", 10, "bold"), bd=0, padx=15, pady=8,
                  cursor="hand2", command=self._eliminar_usuario
                  ).pack(side=tk.LEFT)
        tk.Label(acciones,
            text="Eliminar una cuenta NO borra sus marcas del ranking "
                 "(se conservan como historial).",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(12, 0))

        # --- Contraseña del administrador (LEV-5) ---
        # Antes las credenciales del admin eran fijas (admin/admin123) y
        # estaban escritas en el código; ahora viven hasheadas (PBKDF2) en
        # la base de datos y se cambian aquí.
        marco_clave = tk.LabelFrame(
            marco, text="Contraseña del administrador",
            bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
            font=("Segoe UI", 10, "bold"), padx=10, pady=8)
        marco_clave.pack(fill=tk.X, padx=15, pady=(0, 15))

        fila_campos = tk.Frame(marco_clave, bg=COLORES["blanco"])
        fila_campos.pack(fill=tk.X, pady=2)
        tk.Label(fila_campos, text="Contraseña actual:", width=18, anchor="e",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.entrada_clave_actual = tk.Entry(fila_campos, show="*", width=22)
        self.entrada_clave_actual.pack(side=tk.LEFT, padx=(6, 14))
        tk.Label(fila_campos, text="Nueva contraseña:", width=18, anchor="e",
                 bg=COLORES["blanco"], fg=COLORES["texto_oscuro"],
                 font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.entrada_clave_nueva = tk.Entry(fila_campos, show="*", width=22)
        self.entrada_clave_nueva.pack(side=tk.LEFT, padx=6)

        fila_boton = tk.Frame(marco_clave, bg=COLORES["blanco"])
        fila_boton.pack(fill=tk.X, pady=(6, 0))
        tk.Button(fila_boton, text="Cambiar contraseña",
                  bg=COLORES["primario"], fg=COLORES["blanco"],
                  font=("Segoe UI", 10, "bold"), bd=0, padx=14, pady=6,
                  cursor="hand2", command=self._cambiar_clave_admin
                  ).pack(side=tk.LEFT)
        self.etiqueta_clave_admin = tk.Label(
            fila_boton, text="Mínimo 4 caracteres. Se guarda cifrada (PBKDF2).",
            bg=COLORES["blanco"], fg=COLORES["texto_claro"],
            font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(12, 0))

    def _cargar_usuarios(self):
        """Rellena la tabla con las cuentas registradas."""
        for item in self.arbol_usuarios.get_children():
            self.arbol_usuarios.delete(item)
        try:
            usuarios = self.app.db.listar_usuarios()
        except Exception as e:
            usuarios = []
            print(f"Error al leer los usuarios: {e}")
        for usuario in usuarios:
            self.arbol_usuarios.insert("", "end", values=(
                usuario["id"], usuario["nombre"],
                usuario.get("fecha_registro") or ""))
        self.etiqueta_usuarios.config(
            text=f"Total de cuentas registradas: {len(usuarios)}")

    def _cambiar_clave_admin(self):
        """LEV-5: cambia la contraseña del administrador (hash PBKDF2)."""
        actual = self.entrada_clave_actual.get()
        nueva = self.entrada_clave_nueva.get()
        if not actual or not nueva:
            messagebox.showinfo(
                "Faltan datos",
                "Escribe la contraseña actual y la nueva contraseña.")
            return
        try:
            ok, mensaje = self.app.db.cambiar_clave_admin(actual, nueva)
        except Exception as e:
            ok, mensaje = False, f"Error inesperado: {e}"
        if ok:
            self.entrada_clave_actual.delete(0, tk.END)
            self.entrada_clave_nueva.delete(0, tk.END)
            messagebox.showinfo("Contraseña actualizada", mensaje)
        else:
            messagebox.showerror("No se pudo cambiar", mensaje)

    def _eliminar_usuario(self):
        seleccion = self.arbol_usuarios.selection()
        if not seleccion:
            messagebox.showinfo("Selecciona una cuenta",
                                "Selecciona una cuenta para eliminar.")
            return
        valores = self.arbol_usuarios.item(seleccion[0], "values")
        if messagebox.askyesno("Confirmar eliminación",
                f"¿Seguro que quieres eliminar la cuenta «{valores[1]}»?\n\n"
                "Esa persona ya no podrá iniciar sesión con ese nombre\n"
                "(podrá registrarlo de nuevo). Sus marcas del ranking se\n"
                "conservan como registro histórico."):
            if self.app.db.eliminar_usuario(valores[0]):
                messagebox.showinfo("Eliminada",
                                    "Cuenta eliminada correctamente.")
                self._cargar_usuarios()
            else:
                messagebox.showerror("Error", "No se pudo eliminar la cuenta.")