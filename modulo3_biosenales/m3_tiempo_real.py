#!/usr/bin/env python3
"""Segunda parte del Módulo 3: monitorea F durante la rutina del Módulo 1 y activa el Módulo 2.

En vivo:     python m3_tiempo_real.py --integrante "Integrante 1" --puerto-m1 COM5 --puerto-m2 COM6
             (OpenSignals con el BITalino y LSL activado; Arduino del EduExo en --puerto-m1 y
              Arduino del arreglo Halbach en --puerto-m2)
Sin equipo:  python m3_tiempo_real.py --integrante "Integrante 1" --archivo datos_m3/Integrante_1_modulo1.txt
             (reproduce un registro por bloques, igual que si llegara por LSL)

El umbral U de cada integrante se lee de resultados/tabla6_umbral.csv (salida de m3_umbral.py).
Lógica de integración (diagrama de los 3 módulos): mientras F < U se repite el ciclo
Módulo 1 (rutina) + Módulo 3 (monitoreo de F). Cuando F < U es falso, se detiene la rutina
y se activa el Módulo 2 (frecuencia step-out).
Comandos: Módulo 1 '1' inicia / '0' detiene; Módulo 2 recibe la velocidad (300 rpm = 5.00 Hz).
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import numpy as np

import m3_common as c


def leer_umbral(integrante: str, tabla: Path = Path("resultados/tabla6_umbral.csv")) -> float:
    with tabla.open(encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            if fila["Integrante"] == integrante:
                return float(fila["F umbral (uV)"]) / 1000.0     # a mV
    raise SystemExit(f"{integrante!r} no está en {tabla}")


def procesar_archivo(path: Path, U: float) -> tuple[c.DetectorUmbral, dict]:
    """Reproduce un registro en bloques de 0.25 s con el mismo filtro causal que en vivo."""
    datos, meta = c.leer_opensignals(path)
    fs = float(meta.get("sampling rate", c.FS))
    filtro, det = c.FiltroEnLinea(fs), c.DetectorUmbral(U, fs)
    paso = int(c.PASO_RT_S * fs)
    for i in range(0, len(datos["EMG"]), paso):
        det.actualizar(filtro(datos["EMG"][i:i + paso]))
    return det, datos


def en_vivo(U: float, puerto_m1: str, puerto_m2: str, stream: str, emg_idx: int, duracion: float):
    from pylsl import StreamInlet, resolve_byprop

    arduinos = c.Arduinos(puerto_m1, puerto_m2)
    arduinos.iniciar_modulo1()              # Módulo 1: rutina en modo resistencia

    info = resolve_byprop("name", stream, timeout=8)
    if not info:
        raise SystemExit("No se encontró el stream LSL de OpenSignals.")
    inlet = StreamInlet(info[0])
    fs = info[0].nominal_srate() or c.FS
    filtro, det = c.FiltroEnLinea(fs), c.DetectorUmbral(U, fs)
    print(f"Monitoreando EMG (fs = {fs:g} Hz). U = {U*1000:.1f} uV")

    t0 = time.monotonic()
    while time.monotonic() - t0 < duracion:
        chunk, _ = inlet.pull_chunk(timeout=0.1, max_samples=1024)
        if not chunk:
            continue
        emg_mv = np.asarray(chunk)[:, emg_idx]        # OpenSignals envía el EMG en mV
        if det.historial:
            t, F = det.historial[-1]
            print(f"\rt = {t:6.1f} s   F = {F*1000:6.1f} uV   U = {U*1000:.1f} uV", end="")
        # ¿F < U?  Verdadero: sigue el ciclo Módulo 1 + Módulo 3.  Falso: Módulo 2.
        if det.actualizar(filtro(emg_mv)):
            print(f"\nt = {det.t_activacion:.2f} s  F < U es FALSO -> fin del Módulo 1, se activa el Módulo 2")
            arduinos.detener_modulo1()       # fin de la rutina del Módulo 1
            arduinos.activar_modulo2()       # Módulo 2 a 300 rpm (frecuencia step-out)
            break
    if not det.activado:
        arduinos.detener_modulo1()
    arduinos.cerrar()
    return det


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--integrante", required=True)
    ap.add_argument("--archivo", type=Path)
    ap.add_argument("--puerto-m1", default="", help="Arduino del EduExo (Módulo 1)")
    ap.add_argument("--puerto-m2", default="", help="Arduino del arreglo Halbach (Módulo 2)")
    ap.add_argument("--stream", default="OpenSignals")
    ap.add_argument("--emg-idx", type=int, default=1)
    ap.add_argument("--duracion", type=float, default=300)
    args = ap.parse_args()

    U = leer_umbral(args.integrante)
    if args.archivo:
        det, _ = procesar_archivo(args.archivo, U)
    else:
        det = en_vivo(U, args.puerto_m1, args.puerto_m2, args.stream, args.emg_idx, args.duracion)
    print(f"\n{args.integrante}: U = {U*1000:.1f} uV, Módulo 2 activado en t = {det.t_activacion} s")


if __name__ == "__main__":
    main()
