#!/usr/bin/env python3
"""DATOS DE PRUEBA (sintéticos) para desarrollar el Módulo 3 sin el BITalino. NO van en el informe.

Genera, por integrante, dos archivos con el mismo formato TXT de OpenSignals (EMG del bíceps en A1, 1000 Hz):
  <Integrante>_umbral.txt   Primera parte: trials de reposo 5 s + contracción isométrica 10 s
                            (I1 = 1) + escala de Borg 3 s, hasta llegar a la fatiga.
  <Integrante>_modulo1.txt  Segunda parte: rutina del Módulo 1 (flexión/extensión contra el EduExo).
                            El detector en línea (el mismo de m3_tiempo_real.py) pone O1 = 1 cuando
                            F deja de ser < U; ahí termina la rutina del Módulo 1 (I1 = 0) y se activa
                            el Módulo 2 (frecuencia step-out), como en el diagrama de integración.

El EMG se sintetiza como ruido de banda limitada modulado en amplitud. Con la fatiga sube la
amplitud y el espectro se desplaza a frecuencias bajas, como en un EMG real.

Uso:  python generar_datos_prueba.py --salida datos_m3
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi

import m3_common as c
from m3_umbral import analizar_umbral

FS = int(c.FS)

# Parámetros fisiológicos por integrante (amplitudes RMS en mV)
INTEGRANTES = [
    dict(nombre="Integrante_1", A0=0.105, reposo=0.011, crec=0.030, trials=16, seed=11),
    dict(nombre="Integrante_2", A0=0.135, reposo=0.013, crec=0.024, trials=18, seed=22),
    dict(nombre="Integrante_3", A0=0.085, reposo=0.009, crec=0.036, trials=14, seed=33),
]


class SintetizadorEMG:
    """Ruido blanco filtrado en dos bandas; la fatiga pasa energía de la banda alta a la baja."""

    def __init__(self, rng):
        self.rng = rng
        self.sos_hi = butter(4, [60 / (FS / 2), 400 / (FS / 2)], btype="band", output="sos")
        self.sos_lo = butter(4, [20 / (FS / 2), 120 / (FS / 2)], btype="band", output="sos")
        self.z_hi = sosfilt_zi(self.sos_hi) * 0
        self.z_lo = sosfilt_zi(self.sos_lo) * 0
        # ganancias para que cada banda tenga varianza unitaria
        w = rng.standard_normal(200_000)
        self.g_hi = 1 / sosfilt(self.sos_hi, w).std()
        self.g_lo = 1 / sosfilt(self.sos_lo, w).std()
        self.n = 0

    def __call__(self, amp: np.ndarray, fatiga: np.ndarray, ruido: float) -> np.ndarray:
        n = len(amp)
        hi, self.z_hi = sosfilt(self.sos_hi, self.rng.standard_normal(n), zi=self.z_hi)
        lo, self.z_lo = sosfilt(self.sos_lo, self.rng.standard_normal(n), zi=self.z_lo)
        w_lo = 0.35 + 0.45 * fatiga
        w_hi = np.sqrt(1 - w_lo ** 2)
        musculo = amp * (w_hi * hi * self.g_hi + w_lo * lo * self.g_lo)
        t = (self.n + np.arange(n)) / FS
        self.n += n
        interferencia = 0.004 * np.sin(2 * np.pi * 60 * t)
        return musculo + ruido * self.rng.standard_normal(n) + interferencia


def envolvente(n_on: int, n_total: int, a_on: float, a_off: float, rampa: int = 300) -> np.ndarray:
    """Amplitud a_off, sube a a_on en el tramo [0, n_on) con rampas suaves."""
    a = np.full(n_total, a_off)
    r = np.minimum(1, np.minimum(np.arange(n_on), n_on - 1 - np.arange(n_on)) / rampa)
    a[:n_on] = a_off + (a_on - a_off) * r
    return a


def escribir_txt(path: Path, nombre: str, i1, o1, a1, comentario: str):
    meta = {"00:00:00:00:00:00": {
        "position": 0, "device": "bitalino_rev", "device name": "SIMULADO",
        "device connection": "SINTETICO", "sampling rate": FS,
        "resolution": [4, 1, 1, 1, 1, 10], "firmware version": 1282,
        "comments": comentario, "date": datetime.now().strftime("%Y-%m-%d"),
        "time": datetime.now().strftime("%H:%M:%S.000"), "channels": [1],
        "sensor": ["EMGBITREV"], "label": ["A1"], "column": ["nSeq", "I1", "I2", "O1", "O2", "A1"],
        "subject": nombre, "DATOS": "SINTETICOS - SOLO PARA PRUEBAS",
    }}
    nseq = np.arange(len(a1)) % 16
    z = np.zeros(len(a1), dtype=int)
    tabla = np.column_stack([nseq, i1, z, o1, z, a1]).astype(int)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# OpenSignals Text File Format. Version 1\n")
        f.write("# " + json.dumps(meta, ensure_ascii=False) + "\n# EndOfHeader\n")
        np.savetxt(f, tabla, fmt="%d", delimiter="\t")


def sesion_umbral(p: dict, rng) -> tuple[np.ndarray, np.ndarray]:
    syn = SintetizadorEMG(rng)
    rep, con, borg = 5 * FS, 10 * FS, 3 * FS
    emg, i1 = [], []
    for k in range(p["trials"]):
        a_trial = p["A0"] * (1 + p["crec"] * k) * (1 + 0.04 * rng.standard_normal())
        fat = min(1.0, k / p["trials"])
        # reposo
        emg.append(syn(np.full(rep, p["reposo"]), np.zeros(rep), 0.002)); i1.append(np.zeros(rep))
        # contracción (con fluctuación lenta de la fuerza)
        a = envolvente(con, con, a_trial, p["reposo"])
        a *= 1 + 0.06 * np.sin(2 * np.pi * rng.uniform(0.2, 0.5) * np.arange(con) / FS)
        emg.append(syn(a, np.full(con, fat), 0.002)); i1.append(np.ones(con))
        # escala de Borg
        emg.append(syn(np.full(borg, p["reposo"] * 1.3), np.zeros(borg), 0.002)); i1.append(np.zeros(borg))
    emg.append(syn(np.full(rep, p["reposo"]), np.zeros(rep), 0.002)); i1.append(np.zeros(rep))
    return np.concatenate(emg), np.concatenate(i1)


def sesion_modulo1(p: dict, U: float, rng, duracion_s: int = 240):
    # (si F no llega a U, la rutina dura duracion_s completos)
    """Rutina del Módulo 1 con el detector en línea; devuelve emg, I1, O1 y t de activación."""
    syn = SintetizadorEMG(rng)
    filtro = c.FiltroEnLinea(FS)
    det = c.DetectorUmbral(U, FS)
    n = duracion_s * FS
    t = np.arange(n) / FS

    # fases: 5 s de reposo, luego flexión / extensión con duración creciente por la fatiga
    fase = np.zeros(n)                 # 1 = flexión (bíceps activo), -1 = extensión
    i, dur = 5 * FS, 11.0
    while i < n:
        for s in (1, -1):
            m = int(dur * FS)
            fase[i:i + m] = s
            i += m
        dur *= 1.06
    rutina = (t >= 5).astype(int)

    emg = np.zeros(n)
    o1 = np.zeros(n, dtype=int)
    bloque = int(c.PASO_RT_S * FS)
    for j in range(0, n, bloque):
        sl = slice(j, j + bloque)
        tt = t[sl]
        fat = np.clip((tt - 5) / (duracion_s - 5), 0, 1)
        a_flex = p["A0"] * (0.92 + p["fat_m1"] * fat)
        amp = np.where(fase[sl] == 1, a_flex, np.where(fase[sl] == -1, 0.22 * p["A0"], p["reposo"]))
        if det.activado:                # rutina detenida: el brazo queda en reposo
            amp = np.full(len(tt), p["reposo"])
            rutina[sl] = 0
        x = syn(amp, fat, 0.002)
        emg[sl] = x
        if det.activado:
            o1[sl] = 1
        det.actualizar(filtro(x))
    return emg, rutina, o1, det.t_activacion


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--salida", type=Path, default=Path("datos_m3"))
    args = ap.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)

    for p in INTEGRANTES:
        rng = np.random.default_rng(p["seed"])
        emg, i1 = sesion_umbral(p, rng)
        ruta = args.salida / f"{p['nombre']}_umbral.txt"
        escribir_txt(ruta, p["nombre"], i1, np.zeros_like(i1), c.emg_mv_to_adc(emg),
                     "SINTETICO - Modulo 3 parte 1: I1=1 contraccion isometrica")
        r = analizar_umbral(ruta)                       # mismo análisis que el informe
        p["fat_m1"] = 0.55 + 0.1 * (p["seed"] % 3)
        emg2, i1b, o1, t_act = sesion_modulo1(p, r["U"], rng)
        escribir_txt(args.salida / f"{p['nombre']}_modulo1.txt", p["nombre"], i1b, o1,
                     c.emg_mv_to_adc(emg2),
                     "SINTETICO - Modulo 3 parte 2: I1=rutina Modulo 1, O1=Modulo 2 activo")
        print(f"{p['nombre']}: U = {r['U']*1000:.1f} uV (trial {r['n_umbral']}), "
              f"Modulo 2 activado en t = {t_act} s")


if __name__ == "__main__":
    main()
