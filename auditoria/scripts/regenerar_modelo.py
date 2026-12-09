# -*- coding: utf-8 -*-
"""Regenera modelos/clasificador_lsv.pkl y modelos/escalador_lsv.pkl.

Uso:
    python scripts/regenerar_modelo.py

Por qué existe este script:
    * El modelo entregado originalmente se guardó con n_jobs=-1 dentro del
      propio pickle. Con esa configuración, cada predict_proba() del bucle
      de la interfaz (unas 25 veces por segundo) despachaba trabajo a
      través de joblib.Parallel (procesos loky según la versión de
      scikit-learn) y esperaba el resultado SIN límite de tiempo; si un
      trabajador se estancaba, la ventana quedaba en "No responde".
    * La app ya se protege al cargar el modelo (fuerza n_jobs=1 y predice
      con un promedio directo de árboles que no pasa por joblib), pero este
      script permite regenerar el .pkl para que el propio archivo traiga
      n_jobs=1 de fábrica.
    * Tras la ronda de correcciones (reconocedor v2) reentrena también
      cuando cambian las poses (reconocimiento/poses_lsv.py) o los rasgos
      (extraer_rasgos): el entrenamiento usa las 27 poses vigentes con
      augmentación realista (700 variantes/letra) y guarda junto a cada
      .pkl su resumen SHA-256 de integridad. Tarda ~65 s.

La app detecta por sí sola un modelo obsoleto o alterado (valida alfabeto,
dimensión de rasgos y resumen) y reentrena automáticamente; este script es
la vía manual y explícita para el mantenedor.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reconocimiento.reconocedor_lsv import ReconocedorLSV


def main():
    print("Regenerando el modelo del reconocedor LSV (n_jobs=1)...")
    inicio = time.time()

    reconocedor = ReconocedorLSV()
    # Reentrenar y guardar con la configuración corregida
    reconocedor._entrenar_con_datos_sinteticos()

    n_jobs = getattr(reconocedor.clasificador, "n_jobs", "?")
    clases = len(reconocedor.clasificador.classes_)
    print(f"n_jobs del clasificador guardado: {n_jobs}")
    print(f"Letras del modelo: {clases}")
    print(f"Listo en {time.time() - inicio:.1f} s")


if __name__ == "__main__":
    main()