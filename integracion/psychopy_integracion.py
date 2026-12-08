#!/usr/bin/env python
"""Módulo 3, segunda parte: integración con los módulos 1 y 2 en PsychoPy (Coder).

Mientras el integrante hace la rutina del Módulo 1 (EduExo en modo resistencia), PsychoPy:
  1. lee el EMG del bíceps por LSL desde OpenSignals (BITalino, canal A1),
  2. calcula F = RMS de los últimos 2 s cada 0.25 s con el mismo filtro del umbral,
  3. muestra en pantalla F frente al umbral U del integrante,
  4. si F < U sigue el ciclo Módulo 1 + Módulo 3; si F >= U en 3 actualizaciones seguidas,
     envía '0' al Arduino del EduExo (fin de la rutina del Módulo 1) y la velocidad de
     step-out (300 rpm) al Arduino del arreglo Halbach (activa el Módulo 2).

Requisitos: OpenSignals con LSL activado; ../modulo3_biosenales/resultados/tabla6_umbral.csv
(salida de m3_umbral.py, primera parte).
Para probar sin equipo: elegir la fuente "archivo", que reproduce un registro TXT de OpenSignals.
Esc: termina el experimento en cualquier momento (se detienen ambos motores).
"""

import csv
import os
import sys

import numpy as np
from psychopy import core, data, event, gui, visual

AQUI = os.path.dirname(os.path.abspath(__file__))
M3 = os.path.join(AQUI, "..", "modulo3_biosenales")
sys.path.insert(0, M3)
import m3_common as c  # noqa: E402

# ----------------------------- Configuración -----------------------------
FUENTE = "lsl"                    # "lsl" (BITalino en vivo) o "archivo" (prueba sin equipo)
ARCHIVO_PRUEBA = os.path.join(M3, "datos_m3", "{}_modulo1.txt")
STREAM_LSL = "OpenSignals"
EMG_IDX = 1                       # columna del EMG (mV) en el stream LSL
PUERTO_M1 = "COM5"                # Arduino del EduExo (Modo_Resistencia.ino); "" = sin serial
PUERTO_M2 = "COM6"                # Arduino del arreglo Halbach (Modulo2_StepOut.ino); "" = sin serial
RPM_MODULO2 = c.RPM_STEP_OUT      # 300 rpm = 5.00 Hz
DURACION_MAX_S = 600              # tope de seguridad de la rutina
TABLA_UMBRAL = os.path.join(M3, "resultados", "tabla6_umbral.csv")

os.chdir(AQUI)
os.makedirs("resultados", exist_ok=True)


def leer_umbral(integrante):
    with open(TABLA_UMBRAL, encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            if fila["Integrante"] == integrante:
                return float(fila["F umbral (uV)"]) / 1000.0          # µV -> mV
    raise SystemExit(f"{integrante!r} no está en {TABLA_UMBRAL}")


class FuenteLSL:
    """EMG en vivo desde OpenSignals por Lab Streaming Layer."""

    def __init__(self):
        from pylsl import StreamInlet, resolve_byprop
        info = resolve_byprop("name", STREAM_LSL, timeout=8)
        if not info:
            raise SystemExit("No se encontró el stream LSL de OpenSignals.")
        self.inlet = StreamInlet(info[0], max_buflen=30)
        self.fs = info[0].nominal_srate() or c.FS

    def leer(self):
        chunk, _ = self.inlet.pull_chunk(timeout=0.0, max_samples=4096)
        return np.asarray(chunk)[:, EMG_IDX] if chunk else np.zeros(0)

    def cerrar(self):
        self.inlet.close_stream()


class FuenteArchivo:
    """Reproduce un TXT de OpenSignals al ritmo del reloj, como si llegara por LSL."""

    def __init__(self, ruta):
        datos, meta = c.leer_opensignals(ruta)
        self.emg = datos["EMG"]
        self.fs = float(meta.get("sampling rate", c.FS))
        self.reloj = core.Clock()
        self.i = 0

    def leer(self):
        fin = min(int(self.reloj.getTime() * self.fs), len(self.emg))
        x, self.i = self.emg[self.i:fin], fin
        return x

    def cerrar(self):
        pass


# ----------------------------- Diálogo inicial -----------------------------
info = {"Integrante": "Integrante 1", "Fuente": ["lsl", "archivo"]}
if FUENTE == "archivo":
    info["Fuente"] = ["archivo", "lsl"]
dlg = gui.DlgFromDict(info, title="Módulo 3 - Integración", order=["Integrante", "Fuente"])
if not dlg.OK:
    core.quit()
integrante = info["Integrante"]
U = leer_umbral(integrante)

exp = data.ExperimentHandler(
    name="M3_integracion", extraInfo={"integrante": integrante, "U_uV": round(U * 1000, 1)},
    dataFileName=os.path.join("resultados", f"integracion_{integrante.replace(' ', '_')}"))

# ----------------------------- Pantalla -----------------------------
win = visual.Window(size=(1100, 700), color="black", units="height", fullscr=False)
txt_titulo = visual.TextStim(win, text="", pos=(0, 0.40), height=0.045, color="white")
txt_estado = visual.TextStim(win, text="", pos=(0, 0.32), height=0.035, color="#7DD3FC")
txt_valor = visual.TextStim(win, text="", pos=(0, -0.38), height=0.04, color="white")
BAR_X, BAR_Y0, BAR_H, BAR_W = 0.0, -0.30, 0.55, 0.12
ESCALA = BAR_H / (1.5 * U)            # la barra llena equivale a 1.5 · U
marco = visual.Rect(win, width=BAR_W, height=BAR_H, pos=(BAR_X, BAR_Y0 + BAR_H / 2),
                    lineColor="#CBD5E1", fillColor=None, lineWidth=2)
barra = visual.Rect(win, width=BAR_W, height=0.001, pos=(BAR_X, BAR_Y0), fillColor="#257de0",
                    lineColor=None)
linea_U = visual.Line(win, start=(BAR_X - 0.12, BAR_Y0 + U * ESCALA),
                      end=(BAR_X + 0.12, BAR_Y0 + U * ESCALA), lineColor="#f47230", lineWidth=3)
txt_U = visual.TextStim(win, text=f"U = {U*1000:.0f} µV", pos=(BAR_X + 0.22, BAR_Y0 + U * ESCALA),
                        height=0.03, color="#f47230")

# ----------------------------- Instrucciones -----------------------------
txt_titulo.text = f"{integrante}: rutina del Módulo 1 con monitoreo EMG"
txt_estado.text = "Colócate el EduExo a 90°. Presiona ESPACIO para iniciar."
txt_titulo.draw(); txt_estado.draw(); win.flip()
if "escape" in event.waitKeys(keyList=["space", "escape"]):
    win.close(); core.quit()

fuente = FuenteLSL() if info["Fuente"] == "lsl" else FuenteArchivo(ARCHIVO_PRUEBA.format(integrante.replace(" ", "_")))
en_vivo = info["Fuente"] == "lsl"
arduinos = c.Arduinos(PUERTO_M1 if en_vivo else "", PUERTO_M2 if en_vivo else "")
filtro = c.FiltroEnLinea(fuente.fs)
detector = c.DetectorUmbral(U, fuente.fs)

fuente.leer()                          # descarta lo acumulado antes de iniciar
arduinos.iniciar_modulo1()             # Módulo 1: inicia la rutina de resistencia
reloj = core.Clock()
n_registros = 0
salir_por_esc = False

# ----------------------------- Bucle principal -----------------------------
while reloj.getTime() < DURACION_MAX_S:
    x = fuente.leer()
    if x.size:
        activado = detector.actualizar(filtro(x))
        # guardar las actualizaciones nuevas de F en el CSV de PsychoPy
        for t_F, F in detector.historial[n_registros:]:
            exp.addData("t_s", round(t_F, 2))
            exp.addData("F_uV", round(F * 1000, 1))
            exp.addData("F_menor_U", int(F < U))
            exp.nextEntry()
        n_registros = len(detector.historial)
        if activado:                   # F < U es FALSO en 3 actualizaciones seguidas
            break

    F_act = detector.historial[-1][1] if detector.historial else 0.0
    barra.height = max(0.001, min(F_act * ESCALA, BAR_H))
    barra.pos = (BAR_X, BAR_Y0 + barra.height / 2)
    barra.fillColor = "#257de0" if F_act < U else "#f47230"
    txt_titulo.text = "MÓDULO 1 EN EJECUCIÓN: flexiona y extiende el codo"
    txt_estado.text = f"t = {reloj.getTime():5.1f} s     ¿F < U?  {'VERDADERO' if F_act < U else 'FALSO'}"
    txt_valor.text = f"F = {F_act*1000:.1f} µV"
    for estim in (marco, barra, linea_U, txt_U, txt_titulo, txt_estado, txt_valor):
        estim.draw()
    win.flip()

    if event.getKeys(["escape"]):
        salir_por_esc = True
        break

# ----------------------------- Cambio de módulo -----------------------------
arduinos.detener_modulo1()             # fin de la rutina del Módulo 1
if detector.activado and not salir_por_esc:
    arduinos.activar_modulo2(RPM_MODULO2)   # Módulo 2: arreglo Halbach a la frecuencia step-out
    exp.extraInfo["t_umbral_s"] = detector.t_activacion
    txt_titulo.text = "UMBRAL ALCANZADO: MÓDULO 2 ACTIVO"
    txt_estado.text = (f"t = {detector.t_activacion:.1f} s: F ≥ U, fin del Módulo 1\n"
                       f"Arreglo Halbach girando a {RPM_MODULO2} rpm ({RPM_MODULO2/60:.2f} Hz)\n\n"
                       "Presiona ESPACIO para detener el Módulo 2")
    print(f"{integrante}: Módulo 2 activado en t = {detector.t_activacion:.2f} s")
    txt_titulo.draw(); txt_estado.draw(); win.flip()
    event.waitKeys(keyList=["space", "escape"])
    arduinos.detener_modulo2()
else:
    txt_titulo.text = "Rutina terminada sin alcanzar el umbral"
    txt_estado.text = ""
    txt_titulo.draw(); txt_estado.draw(); win.flip()
    core.wait(3.0)

fuente.cerrar()
arduinos.cerrar()
exp.saveAsWideText(exp.dataFileName + ".csv", delim=",")
exp.abort()                            # ya se guardó; evita un segundo guardado al salir
win.close()
core.quit()
