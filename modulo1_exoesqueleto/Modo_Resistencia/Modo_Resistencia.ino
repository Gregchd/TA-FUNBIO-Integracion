// TA Final - Módulo 1: Control del EduExo en MODO RESISTENCIA (pHRI)
// Basado en L5_3_Modo_Transparente (control de admitancia).
//
// Idea: en modo transparente el servo "se quita del camino" con toda la fuerza
// medida. En modo resistencia el servo solo cede la parte de la fuerza que
// SUPERA un umbral F_RES. Si el usuario empuja con menos de F_RES, el servo se
// queda quieto (bloquea); si empuja con más, avanza lento. Así el usuario
// siempre trabaja contra una carga opuesta a su movimiento (flexión o extensión).
//
// Retroalimentación:
//   - Lazo cerrado de fuerza (galga + AD620, A0) y de ángulo (sensor de ángulo, A1).
//   - Detección de dirección del movimiento con la velocidad angular.
//   - Conteo de repeticiones, pico de fuerza y duración de cada repetición
//     (indicadores de fatiga) por el Monitor Serial.
//   - LED (pin 13) parpadea al completar cada repetición.
//
// Monitor Serial a 115200 baud:
//   1 = activar   0 = detener   + = más resistencia   - = menos resistencia
//
// ANTES DE CARGAR: completar SERVO_MIN/MAX/INITIAL (L4), CONTROL_DIRECTION (L5)
// y la calibración del sensor de ángulo (ANG_ADC_A/B, ANG_DEG_A/B).

#include <Servo.h>

// ---------------- Pines ----------------
const int FORCE_PIN = A0;   // salida del AD620 (galga)
const int ANGLE_PIN = A1;   // sensor de ángulo del codo
const int SERVO_PIN = 9;
const int LED_PIN = 13;

Servo motor;

// ---------------- Límites del servo (de L4) ----------------
const int SERVO_MIN = 75;
const int SERVO_MAX = 105;
const int SERVO_INITIAL = 90;

// Aumentar el comando produce flexión (verificado en L5, Sección 5)
const int CONTROL_DIRECTION = 1;

// ---------------- Calibración del sensor de ángulo ----------------
// El ángulo se expresa en la misma escala del servo (90° = posición de control).
// Mover el servo a SERVO_MIN y a SERVO_MAX y anotar la lectura ADC de cada uno.
const float ANG_ADC_A = 300;  const float ANG_DEG_A = SERVO_MIN;
const float ANG_ADC_B = 700;  const float ANG_DEG_B = SERVO_MAX;

// ---------------- Parámetros del modo resistencia ----------------
const float K = 0.01;              // ganancia de admitancia, grados/(cuenta·s)
float F_RES = 40;                  // umbral de resistencia en cuentas ADC (empezar BAJO)
const float F_RES_STEP = 10;       // paso al subir/bajar con + / -
const float F_RES_MAX = 200;       // tope de seguridad
const float MAX_ADC_ABS = 400;     // parada de emergencia por fuerza excesiva

const float VEL_DEADBAND = 5.0;    // grados/s, por debajo = "quieto"
const float ANG_FLEX_TH = 100;     // grados: flexión completa (90 + 10)
const float ANG_EXT_TH = 80;       // grados: extensión completa (90 - 10)

// ---------------- Variables ----------------
float adcZero = 0;
float adcFiltered = 0;
float servoCommand = SERVO_INITIAL;
bool controlEnabled = false;
unsigned long previousTime = 0;

float angle = 0, anglePrev = 0, velFiltered = 0;
int movDir = 0;                    // 1 = flexión, -1 = extensión, 0 = quieto

// Repeticiones y fatiga
int reps = 0;
bool reachedFlex = false;
unsigned long repStart = 0;
float peakForce = 0;
unsigned long ledUntil = 0;

float readAverage(int pin, int samples) {
  long sum = 0;
  for (int i = 0; i < samples; i++) {
    sum += analogRead(pin);
    delay(2);
  }
  return (float)sum / samples;
}

float adcToDeg(float adc) {
  return ANG_DEG_A + (adc - ANG_ADC_A) * (ANG_DEG_B - ANG_DEG_A) / (ANG_ADC_B - ANG_ADC_A);
}

void stopMotor(const char* msg) {
  motor.detach();
  controlEnabled = false;
  Serial.println(msg);
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  pinMode(LED_PIN, OUTPUT);

  Serial.println("Mantenga el brazo relajado. Midiendo el cero...");
  delay(3000);
  adcZero = readAverage(FORCE_PIN, 100);
  angle = anglePrev = adcToDeg(readAverage(ANGLE_PIN, 20));

  Serial.print("adcZero = "); Serial.println(adcZero, 1);
  Serial.println("1 = activar | 0 = detener | + / - = ajustar resistencia");
  previousTime = millis();
}

void loop() {
  // -------- Comandos del usuario --------
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "1" && !controlEnabled) {
      servoCommand = SERVO_INITIAL;
      motor.attach(SERVO_PIN);
      motor.write((int)servoCommand);
      controlEnabled = true;
      reps = 0; reachedFlex = false; peakForce = 0; repStart = millis();
      Serial.println("Modo resistencia activado.");
    } else if (cmd == "0") {
      stopMotor("Motor desactivado.");
    } else if (cmd == "+") {
      F_RES = min(F_RES + F_RES_STEP, F_RES_MAX);
      Serial.print("F_RES = "); Serial.println(F_RES);
    } else if (cmd == "-") {
      F_RES = max(F_RES - F_RES_STEP, 0.0f);
      Serial.print("F_RES = "); Serial.println(F_RES);
    }
  }

  // -------- Lazo a ~50 Hz --------
  unsigned long now = millis();
  unsigned long elapsed = now - previousTime;
  if (elapsed < 20) return;
  float dt = elapsed / 1000.0;
  previousTime = now;

  // Fuerza (galga)
  float adcRaw = readAverage(FORCE_PIN, 5);
  float adcCorrected = adcRaw - adcZero;
  adcFiltered = 0.3 * adcCorrected + 0.7 * adcFiltered;

  // Ángulo y velocidad (sensor de ángulo)
  angle = adcToDeg(readAverage(ANGLE_PIN, 3));
  float vel = (angle - anglePrev) / dt;
  anglePrev = angle;
  velFiltered = 0.2 * vel + 0.8 * velFiltered;

  // Dirección del movimiento
  if (velFiltered > VEL_DEADBAND) movDir = 1;          // flexión
  else if (velFiltered < -VEL_DEADBAND) movDir = -1;   // extensión
  else movDir = 0;                                     // quieto

  float forceNet = 0;

  if (controlEnabled) {
    // Seguridad
    if (abs(adcCorrected) > MAX_ADC_ABS || adcRaw < 5 || adcRaw > 1018) {
      stopMotor("CONTROL DETENIDO: LIMITE");
      return;
    }

    // ---- Ley de control en modo resistencia ----
    // Solo la fuerza que excede F_RES mueve al servo, en la dirección del empuje.
    // Por debajo de F_RES el servo mantiene su posición => se opone al movimiento.
    if (adcFiltered > F_RES)       forceNet = adcFiltered - F_RES;   // empuje de flexión
    else if (adcFiltered < -F_RES) forceNet = adcFiltered + F_RES;   // empuje de extensión
    else                           forceNet = 0;                     // bloqueo

    servoCommand += CONTROL_DIRECTION * K * forceNet * dt;
    servoCommand = constrain(servoCommand, SERVO_MIN, SERVO_MAX);
    motor.write((int)round(servoCommand));

    // ---- Retroalimentación: repeticiones y fatiga ----
    if (abs(adcFiltered) > peakForce) peakForce = abs(adcFiltered);
    if (!reachedFlex && angle > ANG_FLEX_TH) reachedFlex = true;
    if (reachedFlex && angle < ANG_EXT_TH) {
      reps++;
      reachedFlex = false;
      Serial.print("REP "); Serial.print(reps);
      Serial.print(" | duracion(s) = "); Serial.print((now - repStart) / 1000.0, 2);
      Serial.print(" | pico fuerza(ADC) = "); Serial.println(peakForce, 0);
      repStart = now;
      peakForce = 0;
      ledUntil = now + 150;
    }
  }

  // LED de repetición completada
  digitalWrite(LED_PIN, now < ledUntil);

  // -------- Datos para Serial Plotter / registro --------
  Serial.print("t_ms:");      Serial.print(now);
  Serial.print("\tAngulo:");  Serial.print(angle, 1);
  Serial.print("\tFuerza:");  Serial.print(adcFiltered, 1);
  Serial.print("\tF_RES:");   Serial.print(F_RES, 0);
  Serial.print("\tFneta:");   Serial.print(forceNet, 1);
  Serial.print("\tComando:"); Serial.print(servoCommand, 1);
  Serial.print("\tDir:");     Serial.print(movDir * 20);   // escalado para verlo
  Serial.print("\tReps:");    Serial.println(reps);
}
