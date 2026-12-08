// TA Final - Módulo 2: arreglo Halbach rotatorio para el transporte de microbots
// Motor DC JGB37-520 con encoder + puente H L298N, control PID de velocidad
// y sensor de campo magnético analógico (A0).
//
// Integración: el script de integración (PsychoPy/Python) envía por serial la velocidad
// de trabajo cuando el marker F del Módulo 3 alcanza el umbral:
//   "300" -> el arreglo gira a 300 rpm (5.00 Hz, frecuencia de step-out elegida)
//   "0"   -> detiene el motor
// También se puede usar solo, escribiendo la velocidad en el Monitor Serial (115200 baud).

// --- Conexiones de Hardware ---
// Puente H L298N
const int enA = 9;   // Pin PWM
const int in1 = 8;   // Dirección 1
const int in2 = 7;   // Dirección 2

// Encoder JGB37-520
const int encA = 2;  // Cable Amarillo (Interrupción)
const int encB = 3;  // Cable Verde

// --- Sensor Magnético Analógico ---
const int sensorPin = A0;
const float VCC = 5.0;
const float Sensitivity = 1.5; // mV/G
float vNull = 0.0;

// --- Parámetros de Medición ---
volatile long pulseCount = 0;
unsigned long lastTime = 0;

const int interval = 50;  // Tiempo de muestreo del PID (50 ms)
const float ppr = 11.0;
const float MAX_RPM_TEORICA = 350.0;
const float gearRatio = (600.0 * 10.0) / MAX_RPM_TEORICA;
const float maxVoltage = 12.0;

// --- Rango Operativo ---
const float minRPM = (8.0 / maxVoltage) * MAX_RPM_TEORICA; // ~233.3 RPM
const float maxRPM = MAX_RPM_TEORICA;                      // 350.0 RPM

// ====================================================================
// CONSTANTES PID
// ====================================================================
float Kp = 0.2562;
float Ki = 12.8122;
float Kd = 0.0013;
// ====================================================================

// Variables del Controlador PID
float setpoint_rpm = 0.0;
float error_previo = 0.0;
float integral = 0.0;

// ISR: Conteo de pulsos
void countPulses() {
  if (digitalRead(encB) > 0) {
    pulseCount++;
  } else {
    pulseCount--;
  }
}

void setup() {
  Serial.begin(115200); // Mantenemos 115200 para no retrasar el PID

  // Configuración de pines de motor
  pinMode(enA, OUTPUT);
  pinMode(in1, OUTPUT);
  pinMode(in2, OUTPUT);

  // Configuración de encoder
  pinMode(encA, INPUT_PULLUP);
  pinMode(encB, INPUT_PULLUP);

  digitalWrite(in1, HIGH);
  digitalWrite(in2, LOW);
  analogWrite(enA, 0);

  attachInterrupt(digitalPinToInterrupt(encA), countPulses, RISING);

  // --- Calibración del Sensor de Campo ---
  Serial.println("Calibrando sensor de campo magnético...");
  long sum = 0;
  for (int i = 0; i < 20; i++) {
    sum += analogRead(sensorPin);
    delay(20); // El delay en el setup es seguro
  }
  float avgRaw = sum / 20.0;
  vNull = (avgRaw * VCC) / 1023.0;

  // --- Mensajes de Inicio ---
  Serial.println("=========================================");
  Serial.println("      CONTROL PID Y SENSOR ACTIVOS       ");
  Serial.println("=========================================");
  Serial.print("Vnull Sensor Calibrado: ");
  Serial.print(vNull, 3);
  Serial.println(" V");
  Serial.print("Rango Seguro Motor: ");
  Serial.print(minRPM, 1);
  Serial.print(" a ");
  Serial.print(maxRPM, 1);
  Serial.println(" RPM");
  Serial.println(">> Ingresa una velocidad en RPM para arrancar.");
  Serial.println(">> Ingresa '0' para detener el motor.");
  Serial.println("Formato: SP(RPM) | Real(RPM) | Volt(V) | Campo(mT)");
  Serial.println("-----------------------------------------");
}

void loop() {
  // 1. LECTURA DEL SETPOINT POR MONITOR SERIAL (o desde el script de integración)
  if (Serial.available() > 0) {
    float input = Serial.parseFloat();

    // Limpiar el buffer de saltos de línea
    while (Serial.available() > 0) { Serial.read(); }

    if (input == 0.0) {
      setpoint_rpm = 0.0;
      Serial.println("\n[!] PARADA SOLICITADA. Motor detenido.\n");
    }
    else if (input >= minRPM && input <= maxRPM) {
      setpoint_rpm = input;
      Serial.print("\n[>>] NUEVO SETPOINT ACEPTADO: ");
      Serial.print(setpoint_rpm);
      Serial.println(" RPM\n");
    }
    else {
      Serial.println("\n[ERROR] Velocidad fuera de rango. El PID podría volverse inestable.");
    }
  }

  // 2. EJECUCIÓN DEL CONTROLADOR PID Y LECTURA DEL SENSOR CADA 50ms
  unsigned long currentTime = millis();
  if (currentTime - lastTime >= interval) {

    // A. Leer Velocidad Real
    float rpm_interno = (abs(pulseCount) * 60000.0) / (ppr * interval);
    float rpm_real = rpm_interno / gearRatio;
    pulseCount = 0;

    // B. Leer Sensor de Campo Magnético
    int rawValue = analogRead(sensorPin);
    float vOut = (rawValue * VCC) / 1023.0;
    float gauss = (vOut - vNull) / (Sensitivity / 1000.0);
    float milliTesla = gauss / 10.0;       // 1 mT = 10 Gauss

    // C. Algoritmo de Control
    if (setpoint_rpm == 0.0) {
      // Apagado seguro: resetear variables de memoria del PID
      analogWrite(enA, 0);
      integral = 0.0;
      error_previo = 0.0;
    }
    else {
      float error = setpoint_rpm - rpm_real;
      float dt = interval / 1000.0;

      float P = Kp * error;

      integral += error * dt;              // Término Integral (con Anti-Windup básico)
      float I = Ki * integral;

      float derivativa = (error - error_previo) / dt;
      float D = Kd * derivativa;

      float control_voltage = P + I + D;   // Salida del PID en Voltios

      // Saturación del actuador (Limitar entre 0V y 12V)
      if (control_voltage > maxVoltage) {
        control_voltage = maxVoltage;
        integral -= error * dt;            // Anti-windup clamping
      }
      else if (control_voltage < 0.0) {
        control_voltage = 0.0;
      }

      int pwmOutput = (control_voltage / maxVoltage) * 255.0;
      analogWrite(enA, pwmOutput);

      error_previo = error;

      // D. Telemetría del controlador y del sensor
      Serial.print("SP: ");
      Serial.print(setpoint_rpm, 1);
      Serial.print(" \t|\tReal: ");
      Serial.print(rpm_real, 1);
      Serial.print(" \t|\tU(v): ");
      Serial.print(control_voltage, 2);
      Serial.print(" \t|\tmT: ");
      Serial.println(milliTesla, 3);
    }

    lastTime = currentTime;
  }
}
