#!/usr/bin/env python3
"""Segunda parte: curva de F en el tiempo durante el Módulo 1, por integrante, con el instante del umbral.

Uso:  python m3_integracion.py --carpeta datos_m3
Crea  resultados/tabla_integracion.csv y figuras/fig_F_tiempo_modulo1.png
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

import m3_common as c
from m3_tiempo_real import leer_umbral, procesar_archivo


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--carpeta", type=Path, default=Path("datos_m3"))
    args = ap.parse_args()

    res = []
    for p in sorted(args.carpeta.glob("*_modulo1.txt")):
        nombre = p.stem.replace("_modulo1", "").replace("_", " ")
        U = leer_umbral(nombre)
        det, datos = procesar_archivo(p, U)
        t, F = np.array(det.historial).T
        emg = c.filtrar_emg(datos["EMG"])
        o1 = np.flatnonzero(datos["O1"] >= 0.5)
        res.append(dict(nombre=nombre, U=U, t=t, F=F, emg=emg, t_act=det.t_activacion,
                        t_o1=o1[0] / c.FS if o1.size else None))

    Path("resultados").mkdir(exist_ok=True)
    with open("resultados/tabla_integracion.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Integrante", "U (uV)", "t umbral (s)", "F max antes (uV)", "F media despues (uV)"])
        for r in res:
            antes = r["F"][r["t"] <= r["t_act"]] if r["t_act"] else r["F"]
            despues = r["F"][r["t"] > r["t_act"]] if r["t_act"] else np.array([np.nan])
            w.writerow([r["nombre"], f"{r['U']*1000:.1f}", r["t_act"], f"{antes.max()*1000:.1f}",
                        f"{np.nanmean(despues)*1000:.1f}"])
            print(f"{r['nombre']}: U = {r['U']*1000:.1f} uV | t umbral = {r['t_act']} s "
                  f"(O1 en el archivo: {r['t_o1']} s)")

    import matplotlib.pyplot as plt
    BLUE, LBLUE, INK, MUTED = "#257de0", "#cce3fd", "#1f1f1f", "#6b6b6b"
    plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.edgecolor": "#c8c8c8",
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": INK})
    fig, axes = plt.subplots(len(res), 1, figsize=(10, 2.6 * len(res)), sharex=True)
    axes = np.atleast_1d(axes)
    for ax, r in zip(axes, res):
        tt = np.arange(len(r["emg"])) / c.FS
        ax.plot(r["t"], r["F"] * 1000, color=BLUE, lw=2, zorder=3)
        ax.axhline(r["U"] * 1000, color=MUTED, ls="--", lw=1)
        ax.text(tt[-1], r["U"] * 1000, f" U = {r['U']*1000:.0f} µV", va="center", color=MUTED, fontsize=9)
        if r["t_act"]:
            ax.axvspan(r["t_act"], tt[-1], color="#f2f2f2", zorder=0)
            ax.axvline(r["t_act"], color=INK, lw=1.2)
            ax.text(r["t_act"] + 2, r["U"] * 1000 * 1.45,
                    f"t = {r['t_act']:.1f} s\nse activa el Módulo 2", color=INK, fontsize=9, va="top")
        ax.set_ylim(0, r["U"] * 1000 * 1.6)
        ax.set_ylabel("F (µV)")
        ax.set_title(r["nombre"], loc="left", fontsize=11, color=INK)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#ececec", lw=0.8)
    axes[-1].set_xlabel("Tiempo (s)")
    axes[-1].set_xlim(0, tt[-1])
    fig.tight_layout()
    Path("figuras").mkdir(exist_ok=True)
    fig.savefig("figuras/fig_F_tiempo_modulo1.png", dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
