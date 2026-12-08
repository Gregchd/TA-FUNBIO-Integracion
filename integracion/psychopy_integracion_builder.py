# ======================================================================
# Integración de los 3 módulos - PsychoPy Builder: Code component "monitor"
#
# Flow de Builder:  Inicio  ->  Modulo1_Monitoreo  ->  Modulo2_Activo
#   Inicio            : Text "Colócate el EduExo a 90°. ESPACIO para iniciar" + Keyboard (space)
#   Modulo1_Monitoreo : sin duración fija; Text "txt_F", Polygon "barra" (rectángulo),
#                       Polygon "linea_U" (línea horizontal) y el Code component "monitor"
#   Modulo2_Activo    : Text "txt_fin" con $mensaje_fin (set every repeat) + Keyboard (space)
# Guardar el .psyexp en la carpeta integracion/ del repositorio.
# Copiar cada bloque en la pestaña indicada del Code component.
# ======================================================================

# ---------------------- monitor: "Begin Experiment" ----------------------
import csv
import os
import sys
import numpy as np
from pylsl import StreamInlet, resolve_byprop

M3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'modulo3_biosenales')
sys.path.insert(0, M3)
import m3_common as c

INTEGRANTE = expInfo['participant']               # escribir "Integrante 1", "Integrante 2", ...
with open(os.path.join(M3, 'resultados', 'tabla6_umbral.csv'), encoding='utf-8') as f:
    U = next(float(r['F umbral (uV)']) / 1000 for r in csv.DictReader(f)
             if r['Integrante'] == INTEGRANTE)     # umbral en mV

info_lsl = resolve_byprop('name', 'OpenSignals', timeout=8)
if not info_lsl:
    core.quit()
inlet = StreamInlet(info_lsl[0], max_buflen=30)
FS = info_lsl[0].nominal_srate() or 1000
EMG_IDX = 1

# Módulo 1: Arduino del EduExo / Módulo 2: Arduino del arreglo Halbach
arduinos = c.Arduinos(puerto_m1='COM5', puerto_m2='COM6')
RPM_MODULO2 = c.RPM_STEP_OUT                       # 300 rpm = 5.00 Hz

# ---------------------- monitor: "Begin Routine" ----------------------
filtro = c.FiltroEnLinea(FS)
detector = c.DetectorUmbral(U, FS)
n_reg = 0
inlet.pull_chunk(timeout=0.0, max_samples=20000)   # descarta lo acumulado
arduinos.iniciar_modulo1()                         # Módulo 1: rutina de resistencia
ESCALA = 0.55 / (1.5 * U)                          # barra de 0.55 de alto = 1.5 · U
linea_U.pos = (0, -0.30 + U * ESCALA)

# ---------------------- monitor: "Each Frame" ----------------------
chunk, _ = inlet.pull_chunk(timeout=0.0, max_samples=4096)
if chunk:
    emg = np.asarray(chunk)[:, EMG_IDX]            # EMG del bíceps en mV
    activado = detector.actualizar(filtro(emg))
    for t_F, F in detector.historial[n_reg:]:      # guarda cada actualización de F
        thisExp.addData('t_s', round(t_F, 2))
        thisExp.addData('F_uV', round(F * 1000, 1))
        thisExp.addData('F_menor_U', int(F < U))
        thisExp.nextEntry()
    n_reg = len(detector.historial)
    if activado:                                   # ¿F < U? FALSO 3 veces seguidas
        continueRoutine = False                    # sale del ciclo Módulo 1 + Módulo 3

F_act = detector.historial[-1][1] if detector.historial else 0.0
alto = max(0.001, min(F_act * ESCALA, 0.55))
barra.size = (0.12, alto)
barra.pos = (0, -0.30 + alto / 2)
barra.fillColor = '#257de0' if F_act < U else '#f47230'
txt_F.text = f"F = {F_act*1000:.1f} µV   (U = {U*1000:.0f} µV)   ¿F < U? {'VERDADERO' if F_act < U else 'FALSO'}"

# ---------------------- monitor: "End Routine" ----------------------
arduinos.detener_modulo1()                         # fin de la rutina del Módulo 1
if detector.activado:
    arduinos.activar_modulo2(RPM_MODULO2)          # Módulo 2 a la frecuencia step-out
    thisExp.addData('t_umbral_s', detector.t_activacion)
    mensaje_fin = (f"Umbral alcanzado a los {detector.t_activacion:.1f} s\n"
                   f"Módulo 2 activo: arreglo Halbach a {RPM_MODULO2} rpm\n\n"
                   "ESPACIO para detener")
else:
    mensaje_fin = "Rutina terminada sin alcanzar el umbral"

# ---------------------- monitor: "End Experiment" ----------------------
arduinos.detener_modulo2()
arduinos.cerrar()
inlet.close_stream()
