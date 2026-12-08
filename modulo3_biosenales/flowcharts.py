"""Dibuja los flowcharts de las Figuras 5 y 6 del Módulo 3."""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

INK, MUTED = "#1f1f1f", "#6b6b6b"
COL = {"io": "#e8f1fc", "proc": "#ffffff", "dec": "#fff4e5", "term": "#eeeeee",
       "m1": "#c9e6f5", "m2": "#cdeecf", "m3": "#f1d3ee"}
W, H = 3.4, 0.62
plt.rcParams.update({"font.family": "Arial", "font.size": 9})


def caja(ax, x, y, texto, tipo="proc", w=W, h=H):
    if tipo == "dec":
        ax.add_patch(Polygon([(x - w / 2, y), (x, y + h * 0.8), (x + w / 2, y), (x, y - h * 0.8)],
                             fc=COL[tipo], ec=INK, lw=1))
    else:
        r = 0.3 if tipo == "term" else 0.06
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                    fc=COL[tipo], ec=INK, lw=1))
    ax.text(x, y, texto, ha="center", va="center", color=INK, fontsize=8.6)


def flecha(ax, a, b, texto=None, desv=None):
    pts = [a] + (desv or []) + [b]
    for p, q in zip(pts[:-2], pts[1:-1]):
        ax.plot([p[0], q[0]], [p[1], q[1]], color=INK, lw=1)
    ax.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle="-|>", color=INK, lw=1))
    if texto:
        m = pts[1] if desv else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ax.text(m[0] + 0.15, m[1] + 0.12, texto, color=MUTED, fontsize=8.5)


def lienzo(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off")
    return fig, ax


# ---------------- Figura 5: adquisición y determinación del umbral ----------------
fig, ax = lienzo(8, 11)
x = 3.2
pasos = [
    (10.4, "Inicio", "term"),
    (9.5, "OpenSignals: BITalino, EMG bíceps en A1\n1000 Hz, transmisión por LSL", "io"),
    (8.6, "PsychoPy Builder: Code component\nresuelve el stream LSL (pylsl)", "io"),
    (7.7, "Rutina Instrucciones", "proc"),
    (6.8, "Rutina Reposo (5 s): cruz de fijación\nse guarda el EMG de reposo", "proc"),
    (5.9, "Rutina Contracción (10 s): codo a 90°\ncon mancuerna, I1 = 1", "proc"),
    (5.0, "F_k = RMS del EMG filtrado (20–450 Hz)\nsin el 1.er y último segundo", "proc"),
    (4.1, "Rutina Borg (3 s): esfuerzo percibido 0–10", "proc"),
]
for y, t, tipo in pasos:
    caja(ax, x, y, t, tipo)
for (y1, *_), (y2, *_) in zip(pasos, pasos[1:]):
    flecha(ax, (x, y1 - H / 2), (x, y2 + H / 2))
caja(ax, x, 3.0, "¿Borg ≥ 7 o k = 20?", "dec", w=3.0, h=0.75)
flecha(ax, (x, 4.1 - H / 2), (x, 3.0 + 0.6))
flecha(ax, (x + 1.5, 3.0), (x + W / 2, 6.8), "No (k = k + 1)", desv=[(6.2, 3.0), (6.2, 6.8)])
caja(ax, x, 1.9, "F_reposo = media del reposo\nU = 1.3 · media(F_1, F_2, F_3)\nN = primer trial con F_k ≥ U", "proc", h=0.8)
flecha(ax, (x, 3.0 - 0.6), (x, 1.9 + 0.4), "Sí")
caja(ax, x, 0.8, "Guardar F por trial y tabla del umbral (CSV) · Fin", "term")
flecha(ax, (x, 1.9 - 0.4), (x, 0.8 + H / 2))
ax.text(6.25, 4.9, "loop trials", rotation=90, color=MUTED, fontsize=8.5, va="center")
fig.savefig("figuras/fig5_flowchart_umbral.png", dpi=200, bbox_inches="tight")

# ---------------- Figura 6: integración condicional ----------------
fig, ax = lienzo(9, 9.4)
x = 3.4
caja(ax, x, 8.9, "Inicio", "term")
caja(ax, x, 8.0, "Cargar U del integrante (tabla del umbral)\nconectar LSL (BITalino) y serial (Arduino)", "io", w=3.8)
caja(ax, x, 7.0, "Enviar '1' al Arduino:\nMódulo 1 inicia la rutina de resistencia", "m1", w=3.8)
caja(ax, x, 6.0, "Módulo 3: leer bloque de EMG (0.25 s)\nfiltrar 20–450 Hz + notch 60 Hz", "m3", w=3.8)
caja(ax, x, 5.0, "F = RMS de los últimos 2 s", "m3", w=3.8)
caja(ax, x, 3.85, "¿F < U?", "dec", w=2.6, h=0.75)
caja(ax, x, 2.7, "contador = contador + 1", "proc", w=3.0)
caja(ax, x, 1.75, "¿contador ≥ 3?", "dec", w=2.6, h=0.7)
caja(ax, x, 0.6, "Enviar '0' (fin Módulo 1) y '2' al Arduino:\nse activa el Módulo 2 (frecuencia step-out) · Fin", "m2", w=4.4, h=0.75)
for y1, y2 in [(8.9, 8.0), (8.0, 7.0), (7.0, 6.0), (6.0, 5.0)]:
    flecha(ax, (x, y1 - H / 2), (x, y2 + H / 2))
flecha(ax, (x, 5.0 - H / 2), (x, 3.85 + 0.6))
flecha(ax, (x, 3.85 - 0.6), (x, 2.7 + H / 2), "Falso")
flecha(ax, (x, 2.7 - H / 2), (x, 1.75 + 0.56))
flecha(ax, (x, 1.75 - 0.56), (x, 0.6 + 0.375), "Sí")
flecha(ax, (x + 1.3, 3.85), (x + 1.9, 6.0), desv=[(7.3, 3.85), (7.3, 6.0)])
ax.text(x + 1.45, 3.95, "Verdadero (contador = 0):\nel Módulo 1 sigue la rutina", color=MUTED, fontsize=8.5, va="bottom")
flecha(ax, (x + 1.3, 1.75), (x + 1.9, 6.0), "No", desv=[(7.9, 1.75), (7.9, 6.0)])
fig.savefig("figuras/fig6_flowchart_integracion.png", dpi=200, bbox_inches="tight")
