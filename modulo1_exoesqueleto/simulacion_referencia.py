# Simulación de REFERENCIA del modo resistencia (misma ley de control que Modo_Resistencia.ino).
# No son datos medidos: sirve para saber qué forma y qué valores esperar en el Serial Plotter.
import numpy as np
import matplotlib.pyplot as plt

# Parámetros iguales al .ino
SERVO_MIN, SERVO_MAX, SERVO_INITIAL = 75, 105, 90
K, F_RES, dt = 0.01, 40, 0.02
ANG_FLEX_TH, ANG_EXT_TH = 100, 80

# Usuario simulado: empuja en flexión hasta 100°, luego en extensión hasta 80°.
# El pico de fuerza baja de 200 a 120 cuentas (fatiga).
T = 150
t = np.arange(0, T, dt)
ang = np.zeros_like(t); F = np.zeros_like(t); Fnet = np.zeros_like(t)
cmd, Ff, Fuser, direction = SERVO_INITIAL, 0.0, 0.0, 1
Fuser_log = np.zeros_like(t)
reps, reached, rep_start, peak, rep_log = 0, False, 0.0, 0.0, []
for i, ti in enumerate(t):
    A = 200 - 80 * ti / T                          # amplitud que cae con la fatiga
    if direction == 1 and cmd >= ANG_FLEX_TH: direction = -1
    if direction == -1 and cmd <= ANG_EXT_TH: direction = 1
    Fuser += (direction * A - Fuser) * dt / 0.6    # el usuario sube su fuerza en ~0.6 s
    Fmeas = Fuser + np.random.normal(0, 4)         # ruido de la galga
    Ff = 0.3 * Fmeas + 0.7 * Ff                    # mismo filtro que el .ino
    if Ff > F_RES: fn = Ff - F_RES
    elif Ff < -F_RES: fn = Ff + F_RES
    else: fn = 0
    cmd = np.clip(cmd + K * fn * dt, SERVO_MIN, SERVO_MAX)
    ang[i], F[i], Fnet[i] = cmd, Ff, fn
    Fuser_log[i] = Fuser
    peak = max(peak, abs(Ff))
    if not reached and cmd > ANG_FLEX_TH - 0.5: reached = True
    if reached and cmd < ANG_EXT_TH + 0.5:
        reps += 1; reached = False
        rep_log.append((reps, ti - rep_start, peak)); rep_start, peak = ti, 0

print("Rep | duración (s) | pico fuerza (ADC)")
for r, d, p in rep_log: print(f"{r:3d} | {d:12.1f} | {p:8.0f}")

BLUE, ORANGE, INK, MUTED = "#257de0", "#f47230", "#1f1f1f", "#6b6b6b"
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.edgecolor": "#c8c8c8",
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED})
import os
os.makedirs("figuras", exist_ok=True)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6), sharex=True, gridspec_kw={"hspace": 0.15})
for a in (a1, a2):
    a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#ececec", lw=0.8)

a1.plot(t, ang, color=BLUE, lw=2)
a1.axhline(90, color=MUTED, ls="--", lw=1)
for y in (ANG_FLEX_TH, ANG_EXT_TH): a1.axhline(y, color=MUTED, ls=":", lw=1)
a1.text(T, 90, " 90° (inicio)", va="center", color=MUTED, fontsize=9)
a1.text(T, ANG_FLEX_TH, " flexión 100°", va="center", color=MUTED, fontsize=9)
a1.text(T, ANG_EXT_TH, " extensión 80°", va="center", color=MUTED, fontsize=9)
a1.set_ylabel("Ángulo del codo (°)"); a1.set_ylim(72, 108)

a2.axhspan(-F_RES, F_RES, color="#e6e6e6", lw=0)
a2.text(T, 0, f" ±{F_RES}: bloqueo\n (servo quieto)", va="center", color=MUTED, fontsize=9)
a2.plot(t, F, color=ORANGE, lw=1.6)
a2.axhline(0, color="#c8c8c8", lw=0.8)
a2.text(T, 150, " flexión (+)", va="center", color=MUTED, fontsize=9)
a2.text(T, -150, " extensión (−)", va="center", color=MUTED, fontsize=9)
a2.set_ylabel("Fuerza galga (cuentas ADC)"); a2.set_xlabel("Tiempo (s)")
a2.set_ylim(-230, 230); a2.set_xlim(0, T)
fig.savefig("figuras/referencia_modo_resistencia.png", dpi=200, bbox_inches="tight")

# ---------------- Figura 3: EMG de bíceps y tríceps (simulada) ----------------
rng = np.random.default_rng(1)
fatiga = 1 + 1.2 * t / T                                # la amplitud EMG sube con la fatiga
act_bic = np.clip(Fuser_log, 0, None) / 200 * 30 * fatiga + 3   # %MVC
act_tri = np.clip(-Fuser_log, 0, None) / 200 * 25 * fatiga + 3
raw_bic = rng.normal(0, 1, t.size) * act_bic
raw_tri = rng.normal(0, 1, t.size) * act_tri
def rms(x, win=25):                                     # ventana de 0.5 s
    return np.sqrt(np.convolve(x**2, np.ones(win) / win, mode="same"))
LBLUE, LORANGE = "#9dc8f7", "#f9b892"
fig, (b0, b1, b2) = plt.subplots(3, 1, figsize=(9, 7), sharex=True,
                                 gridspec_kw={"hspace": 0.18, "height_ratios": [1, 1.2, 1.2]})
for a in (b0, b1, b2):
    a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#ececec", lw=0.8)
b0.plot(t, ang, color=INK, lw=1.6); b0.axhline(90, color=MUTED, ls="--", lw=1)
b0.set_ylabel("Ángulo (°)"); b0.set_ylim(75, 105)
b1.plot(t, raw_bic, color=LBLUE, lw=0.5); b1.plot(t, rms(raw_bic), color=BLUE, lw=2)
b1.set_ylabel("Bíceps (%MVC)"); b1.text(T, 0, " cruda: claro\n RMS: oscuro",va="center", color=MUTED, fontsize=9)
b2.plot(t, raw_tri, color=LORANGE, lw=0.5); b2.plot(t, rms(raw_tri), color=ORANGE, lw=2)
b2.set_ylabel("Tríceps (%MVC)"); b2.set_xlabel("Tiempo (s)"); b2.set_xlim(0, T)
for a in (b1, b2): a.set_ylim(-160, 160)
fig.savefig("figuras/referencia_emg.png", dpi=200, bbox_inches="tight")
def pico_rms(x, sel): return rms(x)[sel].max()
for k, (a_, b_) in enumerate([(0, 40), (110, 150)]):
    sel = (t >= a_) & (t < b_)
    print(f"RMS pico {a_}-{b_}s: biceps {pico_rms(raw_bic, sel):.0f} %MVC, triceps {pico_rms(raw_tri, sel):.0f} %MVC")
