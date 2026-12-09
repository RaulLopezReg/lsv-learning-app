# -*- coding: utf-8 -*-
"""
Banco de pruebas del reconocedor LSV: mide la exactitud POR LETRA.

Genera variantes de las 27 poses de referencia con tres niveles de
augmentación y evalúa el modelo cargado:

  * "entrenamiento"  -> réplica de la augmentación del entrenamiento
                        original (ruido 0.02, rotación ±0.35).
  * "realista"       -> variación que imita una mano real vista por
                        MediaPipe: jitter por dedo (longitud y ángulo),
                        rotación ±0.55, ruido, shear sutil.
  * "extrema"        -> margen de seguridad del reconocedor.

Uso:
    python banco_letras.py [--modo realista] [--muestras 200] [--json salida]
"""

import argparse
import json
import os
import sys

# Raíz del proyecto (este archivo vive en <proyecto>/scripts/)
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import numpy as np  # noqa: E402

from reconocimiento.poses_lsv import obtener_puntos_letra  # noqa: E402
from utilidades.constantes import ALFABETO_LSV  # noqa: E402

# Articulación MF de cada dedo (pulgar, índice, medio, anular, meñique)
MCPS = [1, 5, 9, 13, 17]
# Índice del punto MCF de cada dedo (dentro del dedo, tras el MCP)
PUNTA_POR_DEDO = [4, 8, 12, 16, 20]


def rotar(puntos, angulo):
    """Rota (x, y) alrededor de la muñeca (z intacto)."""
    r = np.array(puntos, dtype=float)
    c, s = np.cos(angulo), np.sin(angulo)
    r[:, :2] = (np.array([[c, -s], [s, c]]) @ r[:, :2].T).T
    return r


def jitter_por_dedo(puntos, rng, escala_max=0.15, angulo_max=0.22):
    """Varía la longitud y dirección de cada dedo alrededor de su MCP.

    Simula la variabilidad real de proporciones y ángulos articulares
    entre manos (el entrenamiento original NO incluía nada de esto).
    """
    r = np.array(puntos, dtype=float)
    for mcp, punta in zip(MCPS, PUNTA_POR_DEDO):
        escala = rng.uniform(1 - escala_max, 1 + escala_max)
        ang = rng.uniform(-angulo_max, angulo_max)
        c, s = np.cos(ang), np.sin(ang)
        for j in range(mcp + 1, punta + 1):
            v = (r[j, :2] - r[mcp, :2]) * escala
            r[j, 0] = r[mcp, 0] + c * v[0] - s * v[1]
            r[j, 1] = r[mcp, 1] + s * v[0] + c * v[1]
            r[j, 2] = r[mcp, 2] + (r[j, 2] - r[mcp, 2]) * escala
    return r


def shear(puntos, rng, maximo=0.07):
    """Cizalla sutil en (x, y): simula perspectiva de cámara."""
    r = np.array(puntos, dtype=float)
    s1, s2 = rng.uniform(-maximo, maximo), rng.uniform(-maximo, maximo)
    x, y = r[:, 0].copy(), r[:, 1].copy()
    r[:, 0] = x + s1 * y
    r[:, 1] = y + s2 * x
    return r


def generar_variante(base, rng, modo):
    """Produce una variante de la pose según el nivel de augmentación."""
    v = np.array(base, dtype=float)
    if modo == "entrenamiento":
        rot = rng.uniform(-0.35, 0.35)
        v = rotar(v, rot)
        v = v + rng.normal(0, 0.02, v.shape)
    elif modo == "realista":
        v = jitter_por_dedo(v, rng)
        v = rotar(v, rng.uniform(-0.55, 0.55))
        v = shear(v, rng)
        v = v + rng.normal(0, 0.02, v.shape)
    else:  # extrema
        v = jitter_por_dedo(v, rng, escala_max=0.20, angulo_max=0.30)
        v = rotar(v, rng.uniform(-0.70, 0.70))
        v = shear(v, rng, maximo=0.10)
        v = v + rng.normal(0, 0.03, v.shape)
    return v


def evaluar(reconocedor, modo, n_muestras, seed):
    """Evalúa el modelo en un nivel de augmentación.

    Devuelve dict con exactitud global, por letra y confusiones.
    """
    rng = np.random.default_rng(seed)
    correctas = {letra: 0 for letra in ALFABETO_LSV}
    total = {letra: 0 for letra in ALFABETO_LSV}
    confusiones = {}
    conf_bien, conf_mal = [], []
    peores = {letra: [] for letra in ALFABETO_LSV}

    for letra_verdad in ALFABETO_LSV:
        base = obtener_puntos_letra(letra_verdad)
        for _ in range(n_muestras):
            variante = generar_variante(base, rng, modo)
            predicha, confianza = reconocedor.predecir(variante)
            total[letra_verdad] += 1
            if predicha == letra_verdad:
                correctas[letra_verdad] += 1
                conf_bien.append(confianza)
            else:
                clave = f"{letra_verdad}->{predicha}"
                confusiones[clave] = confusiones.get(clave, 0) + 1
                conf_mal.append(confianza)
                peores[letra_verdad].append((predicha, confianza))

    exactitud = {letra: correctas[letra] / total[letra]
                 for letra in ALFABETO_LSV}
    global_ok = sum(correctas.values()) / sum(total.values())

    resumen = {
        "modo": modo,
        "muestras_por_letra": n_muestras,
        "exactitud_global": round(global_ok, 4),
        "letras_correctas": sum(1 for e in exactitud.values() if e == 1.0),
        "exactitud_por_letra": {k: round(v, 3) for k, v in exactitud.items()},
        "confusiones_principales": dict(sorted(
            confusiones.items(), key=lambda kv: -kv[1])[:12]),
        "confianza_media_correctas": round(
            float(np.mean(conf_bien)) if conf_bien else 0.0, 3),
        "confianza_media_errores": round(
            float(np.mean(conf_mal)) if conf_mal else 0.0, 3),
        "confusiones_totales": sum(confusiones.values()),
    }
    return resumen, peores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modo", default="todos",
                        choices=["todos", "entrenamiento", "realista",
                                 "extrema"])
    parser.add_argument("--muestras", type=int, default=200)
    parser.add_argument("--seed", type=int, default=2024)
    parser.add_argument("--json", default=None,
                        help="ruta opcional para guardar el resumen")
    args = parser.parse_args()

    from reconocimiento.reconocedor_lsv import ReconocedorLSV
    rec = ReconocedorLSV.__new__(ReconocedorLSV)  # sin precalentar detector
    rec.__init__()  # carga el modelo o entrena si falta

    modos = (["entrenamiento", "realista", "extrema"]
             if args.modo == "todos" else [args.modo])

    resumen_global = {"modelo": "actual", "resultados": []}
    for modo in modos:
        resumen, _ = evaluar(rec, modo, args.muestras, args.seed)
        resumen_global["resultados"].append(resumen)

        print(f"\n=== Modo: {modo.upper()} "
              f"({args.muestras} muestras/letra, seed {args.seed}) ===")
        print(f"Exactitud global: {resumen['exactitud_global']:.1%} "
              f"| Letras 100%: {resumen['letras_correctas']}/27 "
              f"| Errores: {resumen['confusiones_totales']}")
        erroneas = {k: v for k, v in
                    resumen["exactitud_por_letra"].items() if v < 1.0}
        if erroneas:
            print("Letras con fallos:")
            for letra, exc in sorted(erroneas.items(),
                                     key=lambda kv: kv[1]):
                print(f"   {letra}: {exc:.1%}")
        else:
            print("Todas las letras al 100%.")
        if resumen["confusiones_principales"]:
            print("Confusiones principales:")
            for par, n in resumen["confusiones_principales"].items():
                print(f"   {par}: {n}")
        print(f"Confianza media correctas: "
              f"{resumen['confianza_media_correctas']:.3f} | "
              f"errores: {resumen['confianza_media_errores']:.3f}")

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(resumen_global, f, ensure_ascii=False, indent=2)
        print(f"\nResumen guardado en: {args.json}")


if __name__ == "__main__":
    main()
