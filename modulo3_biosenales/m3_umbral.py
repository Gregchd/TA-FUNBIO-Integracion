#!/usr/bin/env python3
"""Primera parte del Módulo 3: marker F por trial, F reposo y umbral por integrante.

Uso:  python m3_umbral.py --carpeta datos_m3
Lee   <carpeta>/<Integrante>_umbral.txt   (OpenSignals, EMG en A1, I1 = 1 durante la contracción)
Crea  resultados/tabla6_umbral.csv, resultados/F_por_trial.csv y figuras/fig_F_por_trial.png
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

import m3_common as c


def analizar_umbral(path: Path) -> dict:
    datos, meta = c.leer_opensignals(path)
    fs = float(meta.get("sampling rate", c.FS))
    emg = c.filtrar_emg(datos["EMG"], fs)
    rec = int(c.VENTANA_TRIAL_RECORTE_S * fs)

    F, F_rep = [], []
    inicio_prev = 0
    for ini, fin in c.segmentos(datos["I1"]):
        # Marker F: RMS del EMG filtrado en la contracción, sin el primer ni el último segundo
        F.append(c.rms(emg[ini + rec:fin - rec]))
        # Reposo: los 3 s centrales del periodo de reposo anterior a la contracción
        rep = emg[max(inicio_prev, ini - 4 * int(fs)):ini - int(fs)]
        F_rep.append(c.rms(rep))
        inicio_prev = fin
    F = np.array(F)

    U = c.FACTOR_UMBRAL * F[:c.TRIALS_BASE].mean()
    sobre = np.flatnonzero(F >= U)
    n_umbral = int(sobre[0] + 1) if sobre.size else None
    return {
        "integrante": path.stem.replace("_umbral", "").replace("_", " "),
        "F": F,
        "F_reposo": float(np.mean(F_rep)),
        "U": float(U),
        "n_umbral": n_umbral,
        "n_trials": len(F),
    }


def figura(resultados: list[dict], salida: Path):
    import matplotlib.pyplot as plt

    BLUE, INK, MUTED, RED = "#257de0", "#1f1f1f", "#6b6b6b", "#d03b3b"
    plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.edgecolor": "#c8c8c8",
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": INK})
    n = len(resultados)
    fig, axes = plt.subplots(1, n, figsize=(4.2 * n, 3.6), sharey=True)
    axes = np.atleast_1d(axes)
    ymax = max(r["F"].max() for r in resultados) * 1000 * 1.15
    for ax, r in zip(axes, resultados):
        k = np.arange(1, r["n_trials"] + 1)
        F_uv = r["F"] * 1000
        ax.plot(k, F_uv, color=BLUE, lw=2, marker="o", ms=5, zorder=3)
        ax.axhline(r["U"] * 1000, color=MUTED, ls="--", lw=1)
        ax.text(1, r["U"] * 1000, f"U = {r['U']*1000:.0f} µV", va="bottom", color=MUTED, fontsize=9)
        ax.axhline(r["F_reposo"] * 1000, color=MUTED, ls=":", lw=1)
        ax.text(1, r["F_reposo"] * 1000, f"reposo = {r['F_reposo']*1000:.0f} µV", va="bottom",
                color=MUTED, fontsize=9)
        if r["n_umbral"]:
            i = r["n_umbral"] - 1
            ax.plot(k[i], F_uv[i], "o", ms=10, mfc="none", mec=INK, mew=1.5, zorder=4)
            ax.annotate(f"trial {r['n_umbral']}", (k[i], F_uv[i]), xytext=(-10, 12),
                        textcoords="offset points", ha="right", fontsize=9, color=INK)
        ax.set_title(r["integrante"], fontsize=11, color=INK, loc="left")
        ax.set_xlabel("N.° de trial")
        ax.set_xticks(k[::2])
        ax.set_ylim(0, ymax)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#ececec", lw=0.8)
    axes[0].set_ylabel("Marker F = RMS del EMG (µV)")
    fig.tight_layout()
    salida.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(salida, dpi=200, bbox_inches="tight")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--carpeta", type=Path, default=Path("datos_m3"))
    args = ap.parse_args()

    resultados = [analizar_umbral(p) for p in sorted(args.carpeta.glob("*_umbral.txt"))]
    if not resultados:
        raise SystemExit(f"No hay archivos *_umbral.txt en {args.carpeta}")

    Path("resultados").mkdir(exist_ok=True)
    with open("resultados/tabla6_umbral.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Integrante", "F reposo (uV)", "F umbral (uV)", "N trials hasta umbral",
                    "Trials totales"])
        for r in resultados:
            w.writerow([r["integrante"], f"{r['F_reposo']*1000:.1f}", f"{r['U']*1000:.1f}",
                        r["n_umbral"], r["n_trials"]])
    with open("resultados/F_por_trial.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Integrante", "Trial", "F (uV)"])
        for r in resultados:
            for k, F in enumerate(r["F"], 1):
                w.writerow([r["integrante"], k, f"{F*1000:.1f}"])

    for r in resultados:
        print(f"{r['integrante']}: F reposo = {r['F_reposo']*1000:.1f} uV | "
              f"U = {r['U']*1000:.1f} uV | umbral en trial {r['n_umbral']} de {r['n_trials']}")
    figura(resultados, Path("figuras/fig_F_por_trial.png"))


if __name__ == "__main__":
    main()
