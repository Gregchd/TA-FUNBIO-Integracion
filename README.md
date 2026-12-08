# TA Final – Fundamentos y Aplicaciones de Biomecatrónica (1MTR58)

**Control de exoesqueletos, microbots en fluidos biológicos y procesamiento de bioseñales**
PUCP · Semestre 2026-2 · Sección 06M3 · Equipo N.° 2

Sistema biomecatrónico que integra tres módulos. Mientras el usuario hace una rutina de fortalecimiento del codo en el exoesqueleto EduExo (Módulo 1), el EMG del bíceps se monitorea con BITalino (Módulo 3). Cuando el marker de fatiga F alcanza el umbral del usuario, la rutina se detiene y se activa el arreglo Halbach rotatorio a la frecuencia de step-out (Módulo 2).

```
            ┌──────────────────────────┐
     ┌─────►│ Módulo 3 (Monitoreo de F)│──┐
     │      └──────────────────────────┘  │       ┌─────────────┐  Falso   ┌──────────────────────────┐
 ────┤                                    ├──────►│ ¿F < F_umbral?│────────►│ Módulo 2 (Frec. step-out)│
     │      ┌──────────────────────────┐  │       └──────┬──────┘          └──────────────────────────┘
     └─────►│ Módulo 1 (Rutina EduExo) │──┘              │ Verdadero
            └──────────────────────────┘                 │
     ▲                                                   │
     └───────────────────────────────────────────────────┘
```

## Estructura

```
TA-FUNBIO-Integracion/
├── modulo1_exoesqueleto/
│   ├── Modo_Resistencia/Modo_Resistencia.ino   EduExo en modo resistencia (Arduino Nano)
│   └── simulacion_referencia.py                Simulación de referencia de la ley de control
├── modulo2_halbach/
│   └── Modulo2_StepOut/Modulo2_StepOut.ino     Arreglo Halbach: PID de velocidad del motor DC
├── modulo3_biosenales/
│   ├── m3_common.py                            Lectura OpenSignals, filtros, marker F, detector, Arduinos
│   ├── psychopy_umbral_builder.py              Code components de PsychoPy Builder (1.ª parte)
│   ├── m3_umbral.py                            Marker F por trial, F reposo y umbral (Tabla 6)
│   ├── m3_tiempo_real.py                       Monitoreo en vivo por LSL (versión consola)
│   ├── m3_integracion.py                       Curvas de F en el tiempo durante el Módulo 1
│   ├── flowcharts.py                           Flowcharts del informe
│   └── generar_datos_prueba.py                 Registros EMG de prueba (formato OpenSignals)
├── integracion/
│   ├── psychopy_integracion.py                 Integración de los 3 módulos en PsychoPy (Coder)
│   └── psychopy_integracion_builder.py         Misma integración como Code component de Builder
├── requirements.txt
└── README.md
```

## Hardware

| Módulo | Placa | Conexiones |
|---|---|---|
| 1. EduExo | Arduino Nano | Servo D9 · galga + AD620 A0 · sensor de ángulo A1 · LED D13 |
| 2. Halbach | Arduino | L298N (ENA D9, IN1 D8, IN2 D7) · encoder JGB37-520 (D2, D3) · sensor Hall A0 |
| 3. Bioseñales | BITalino (r)evolution | EMG del bíceps en A1, 1000 Hz → OpenSignals → LSL |

Los módulos 1 y 2 usan placas distintas (los dos ocupan D9 y A0), así que la integración abre dos puertos seriales.

## Protocolo serial

| Destino | Comando | Efecto |
|---|---|---|
| Módulo 1 | `1` / `0` | Inicia / detiene la rutina de resistencia |
| Módulo 1 | `+` / `-` | Sube / baja la resistencia F_RES (±10 cuentas) |
| Módulo 2 | `233`–`350` | Velocidad del arreglo en rpm (integración: `300` = 5.00 Hz) |
| Módulo 2 | `0` | Detiene el motor |

## Instalación

Se recomienda el Python de PsychoPy (ya trae numpy, scipy, matplotlib y pyserial):

```
"C:\Program Files\PsychoPy\python.exe" -m pip install pylsl
```

pylsl necesita la librería liblsl: si no la encuentra, descargarla de https://github.com/sccn/liblsl/releases.

## Uso

**1. Cargar los Arduinos:** `Modo_Resistencia.ino` en el Nano del EduExo y `Modulo2_StepOut.ino` en el Arduino del arreglo Halbach. Antes de cargar, completar en `Modo_Resistencia.ino` los límites del servo (L4) y la calibración del sensor de ángulo.

**2. Primera parte del Módulo 3 (umbral):** en PsychoPy Builder, armar el Flow `Instrucciones → loop trials {Reposo 5 s → Contracción 10 s → Borg}` y pegar los bloques de `psychopy_umbral_builder.py`. Con los registros en `modulo3_biosenales/datos_m3/`:

```
cd modulo3_biosenales
python m3_umbral.py          # → resultados/tabla6_umbral.csv y figuras/fig_F_por_trial.png
```

**3. Integración de los tres módulos:** con OpenSignals transmitiendo por LSL y los dos Arduinos conectados, abrir `integracion/psychopy_integracion.py` en PsychoPy Coder. Ajustar `PUERTO_M1` y `PUERTO_M2` y ejecutar. Al iniciar se escribe el integrante (debe estar en la tabla del umbral). La pantalla muestra F frente a U. Cuando F ≥ U en 3 actualizaciones seguidas (0.75 s), se envía `0` al Módulo 1 y `300` al Módulo 2. Los datos se guardan en `integracion/resultados/`.

Versión de consola, sin ventana:

```
cd modulo3_biosenales
python m3_tiempo_real.py --integrante "Integrante 1" --puerto-m1 COM5 --puerto-m2 COM6
```

## Pruebas sin equipo

`generar_datos_prueba.py` crea registros de EMG en el mismo formato TXT de OpenSignals, para desarrollar y probar el procesamiento sin el BITalino:

```
cd modulo3_biosenales
python generar_datos_prueba.py            # → datos_m3/Integrante_k_umbral.txt y _modulo1.txt
python m3_umbral.py
python m3_integracion.py                  # → figuras/fig_F_tiempo_modulo1.png
python m3_tiempo_real.py --integrante "Integrante 1" --archivo datos_m3/Integrante_1_modulo1.txt
```

En `psychopy_integracion.py`, la fuente `archivo` reproduce estos registros en tiempo real sin abrir los puertos seriales.

## Parámetros principales

| Parámetro | Valor | Dónde |
|---|---|---|
| Filtro EMG | Butterworth 20–450 Hz (orden 4) + notch 60 Hz | `m3_common.py` |
| Marker F | RMS del EMG filtrado | `m3_common.py` |
| Umbral | U = 1.3 · media(F₁, F₂, F₃) | `m3_common.FACTOR_UMBRAL` |
| Ventana / actualización en vivo | 2 s / 0.25 s, 3 confirmaciones | `m3_common.py` |
| Resistencia inicial | F_RES = 40 cuentas ADC, K = 0.01 | `Modo_Resistencia.ino` |
| Frecuencia del Módulo 2 | 300 rpm = 5.00 Hz | `m3_common.RPM_STEP_OUT` |

## Integrantes

- Mayli Alejandra Tafur Gutierrez
- Mayckold Jesús Montes Clemente
- Gregory Sebastian Chahuayla Damas
