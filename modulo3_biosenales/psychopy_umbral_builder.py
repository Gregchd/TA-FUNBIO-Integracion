# ======================================================================
# Módulo 3 - PsychoPy Builder: código de los Code components
# Estructura del experimento (Flow de Builder):
#   Instrucciones -> [loop "trials", nReps = 20] { Reposo (5 s) -> Contraccion (10 s) -> Borg (3 s) }
# Copiar cada bloque en la pestaña indicada del Code component.
# Requisitos: OpenSignals con el BITalino conectado, EMG del bíceps en A1 y LSL activado.
# ======================================================================

# ---------------------- Rutina Instrucciones: "Begin Experiment" ----------------------
import numpy as np
from pylsl import StreamInlet, resolve_byprop
from scipy.signal import butter, sosfiltfilt, iirnotch, filtfilt

FS = 1000
info = resolve_byprop('name', 'OpenSignals', timeout=8)
if not info:
    core.quit()                                   # sin BITalino no se puede seguir
inlet = StreamInlet(info[0], max_buflen=30)
SOS = butter(4, [20 / (FS / 2), 450 / (FS / 2)], btype='band', output='sos')
B_N, A_N = iirnotch(60 / (FS / 2), 30)
EMG_IDX = 1                                       # columna del EMG en el stream LSL

def leer_emg():
    """Vacía el buffer de LSL y devuelve el EMG en mV."""
    datos, _ = inlet.pull_chunk(timeout=0.0, max_samples=20000)
    return np.asarray(datos)[:, EMG_IDX] if datos else np.zeros(0)

def marker_F(x):
    """F = RMS del EMG filtrado, sin el primer ni el último segundo."""
    x = filtfilt(B_N, A_N, sosfiltfilt(SOS, x - x.mean()))
    return float(np.sqrt(np.mean(x[FS:-FS] ** 2)))

F_trials, F_reposo = [], []

# ---------------------- Rutina Reposo: "Begin Routine" ----------------------
leer_emg()                                        # descarta lo acumulado antes del reposo
# Texto en pantalla: "+" (cruz de fijación), duración 5 s

# ---------------------- Rutina Reposo: "End Routine" ----------------------
x_rep = leer_emg()
if x_rep.size > 3 * FS:
    F_reposo.append(marker_F(x_rep))

# ---------------------- Rutina Contraccion: "Begin Routine" ----------------------
leer_emg()
# Texto: "FLEXIONA EL CODO A 90° Y SOSTÉN LA MANCUERNA", duración 10 s
# Si OpenSignals graba en paralelo, I1 = 1 durante esta rutina (marcador de la contracción)

# ---------------------- Rutina Contraccion: "End Routine" ----------------------
x_con = leer_emg()
F_k = marker_F(x_con)
F_trials.append(F_k)
thisExp.addData('F_uV', round(F_k * 1000, 1))
thisExp.addData('F_reposo_uV', round(F_reposo[-1] * 1000, 1) if F_reposo else None)

# ---------------------- Rutina Borg: "End Routine" ----------------------
# Componente Slider "borg" (0 a 10), duración 3 s o hasta responder
borg_val = borg.getRating()
thisExp.addData('borg', borg_val)
if (borg_val is not None and borg_val >= 7) or trials.thisN + 1 >= 20:
    trials.finished = True                        # fatiga alcanzada: termina el loop

# ---------------------- Rutina Instrucciones: "End Experiment" ----------------------
F = np.array(F_trials)
U = 1.3 * F[:3].mean()
N = int(np.argmax(F >= U) + 1) if (F >= U).any() else None
thisExp.addData('F_reposo_media_uV', round(np.mean(F_reposo) * 1000, 1))
thisExp.addData('F_umbral_uV', round(U * 1000, 1))
thisExp.addData('N_trials_umbral', N)
inlet.close_stream()
