"""Funciones comunes del Módulo 3: lectura OpenSignals, filtrado del EMG y marker F (RMS)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, iirnotch, sosfiltfilt, filtfilt, sosfilt, sosfilt_zi

FS = 1000.0
ADC_LEVELS = 1024.0
VCC = 3.3
EMG_GAIN = 1000.0

# Parámetros del marker F y del umbral
VENTANA_TRIAL_RECORTE_S = 1.0   # se descarta 1 s al inicio y al final de cada contracción
FACTOR_UMBRAL = 1.30            # U = 1.30 · media(F de los 3 primeros trials)
TRIALS_BASE = 3
VENTANA_RT_S = 2.0              # ventana del RMS en tiempo real (Módulo 1)
PASO_RT_S = 0.25                # cada cuánto se actualiza F en tiempo real
CONFIRMACIONES = 3              # actualizaciones seguidas sobre U para activar el Módulo 2


def emg_adc_to_mv(adc):
    """Función de transferencia del sensor EMG de BITalino (r)evolution."""
    return ((np.asarray(adc, dtype=float) / ADC_LEVELS) - 0.5) * VCC / EMG_GAIN * 1000.0


def emg_mv_to_adc(mv):
    adc = ((np.asarray(mv, dtype=float) / 1000.0) * EMG_GAIN / VCC + 0.5) * ADC_LEVELS
    return np.clip(np.round(adc), 0, ADC_LEVELS - 1).astype(int)


def leer_opensignals(path: Path) -> tuple[dict[str, np.ndarray], dict]:
    """Lee un TXT de OpenSignals y devuelve las columnas por nombre y la cabecera."""
    meta = {}
    with Path(path).open(encoding="utf-8-sig") as f:
        for line in f:
            if line.startswith("# {"):
                meta = next(iter(json.loads(line[2:]).values()))
                break
    data = np.loadtxt(path, comments="#", ndmin=2)
    cols = meta.get("column", ["nSeq", "I1", "I2", "O1", "O2", "A1"])
    out = {c: data[:, i] for i, c in enumerate(cols)}
    out["EMG"] = emg_adc_to_mv(out["A1"])
    return out, meta


def diseno_filtro(fs: float = FS):
    """Pasa banda 20–450 Hz (Butterworth orden 4) + notch 60 Hz."""
    sos = butter(4, [20 / (fs / 2), 450 / (fs / 2)], btype="band", output="sos")
    b, a = iirnotch(60 / (fs / 2), Q=30)
    return sos, (b, a)


def filtrar_emg(x, fs: float = FS) -> np.ndarray:
    """Filtrado fuera de línea (fase cero)."""
    sos, (b, a) = diseno_filtro(fs)
    x = np.asarray(x, dtype=float)
    x = x - x.mean()
    return filtfilt(b, a, sosfiltfilt(sos, x))


class FiltroEnLinea:
    """El mismo filtro, aplicado muestra a muestra en tiempo real (causal)."""

    def __init__(self, fs: float = FS):
        self.sos, (b, a) = diseno_filtro(fs)
        self.sos_notch = np.array([[*b, *a]])
        self.zi = None
        self.zn = None
        self.offset = None

    def __call__(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        if self.offset is None:
            self.offset = x.mean()
            self.zi = sosfilt_zi(self.sos) * 0
            self.zn = sosfilt_zi(self.sos_notch) * 0
        y, self.zi = sosfilt(self.sos, x - self.offset, zi=self.zi)
        y, self.zn = sosfilt(self.sos_notch, y, zi=self.zn)
        return y


def rms(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(np.sqrt(np.mean(x ** 2))) if x.size else float("nan")


def segmentos(marker) -> list[tuple[int, int]]:
    """Índices (inicio, fin) de los tramos con marcador = 1."""
    m = np.asarray(marker) >= 0.5
    d = np.diff(m.astype(int), prepend=0, append=0)
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


class DetectorUmbral:
    """Calcula F = RMS de los últimos 2 s cada 0.25 s y activa el Módulo 2 cuando
    F >= U en CONFIRMACIONES actualizaciones seguidas."""

    def __init__(self, umbral: float, fs: float = FS):
        self.U = umbral
        self.fs = fs
        self.n_vent = int(VENTANA_RT_S * fs)
        self.n_paso = int(PASO_RT_S * fs)
        self.buffer = np.zeros(0)
        self.n_total = 0
        self.proxima = self.n_vent     # n.° de muestra de la próxima evaluación
        self.contador = 0
        self.activado = False
        self.t_activacion = None
        self.historial = []            # (t, F)

    def actualizar(self, x_filtrado: np.ndarray) -> bool:
        """Recibe muestras filtradas en bloques de cualquier tamaño; evalúa F cada
        n_paso muestras exactas. Devuelve True en el instante en que se activa."""
        se_activo = False
        x = np.asarray(x_filtrado, dtype=float)
        self.buffer = np.concatenate([self.buffer, x])[-(self.n_vent + len(x)):]
        self.n_total += len(x)
        while self.proxima <= self.n_total:
            fin = len(self.buffer) - (self.n_total - self.proxima)   # índice local del fin de la ventana
            F = rms(self.buffer[fin - self.n_vent:fin])
            t = self.proxima / self.fs
            self.proxima += self.n_paso
            self.historial.append((t, F))
            self.contador = self.contador + 1 if F >= self.U else 0
            if not self.activado and self.contador >= CONFIRMACIONES:
                self.activado, self.t_activacion, se_activo = True, t, True
        return se_activo


# ---------------------------------------------------------------------------
# Comunicación con los Arduinos de los módulos 1 y 2
# ---------------------------------------------------------------------------
# Módulo 1 (EduExo, Modo_Resistencia.ino): '1' inicia la rutina, '0' la detiene.
# Módulo 2 (Halbach, Modulo2_StepOut.ino): recibe la velocidad en RPM (233–350); '0' detiene.
# Se usa 300 rpm (5.00 Hz): la mayor velocidad en la que las esferas de 1 mm en agua
# completaron sus órbitas; a 350 rpm (5.83 Hz) perdieron el seguimiento (step-out).
RPM_STEP_OUT = 300


class Arduinos:
    """Abre los puertos seriales de los módulos 1 y 2. Un puerto vacío ('') se omite,
    lo que permite probar la integración sin alguno de los dos montajes."""

    def __init__(self, puerto_m1: str = "", puerto_m2: str = "", baud: int = 115200):
        import time
        self.m1 = self.m2 = None
        if puerto_m1 or puerto_m2:
            import serial
            if puerto_m1:
                self.m1 = serial.Serial(puerto_m1, baud, timeout=0.1)
            if puerto_m2:
                self.m2 = serial.Serial(puerto_m2, baud, timeout=0.1)
            time.sleep(2.0)            # los Arduino se reinician al abrir el puerto

    @staticmethod
    def _enviar(puerto, texto: str):
        if puerto is not None:
            puerto.write(f"{texto}\n".encode())

    def iniciar_modulo1(self):
        self._enviar(self.m1, "1")

    def detener_modulo1(self):
        self._enviar(self.m1, "0")

    def activar_modulo2(self, rpm: float = RPM_STEP_OUT):
        self._enviar(self.m2, f"{rpm:.0f}")

    def detener_modulo2(self):
        self._enviar(self.m2, "0")

    def cerrar(self):
        for p in (self.m1, self.m2):
            if p is not None:
                p.close()
