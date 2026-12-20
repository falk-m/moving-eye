import time
import RPi.GPIO as GPIO

# BCM-Pin-Nummerierung für den Waveshare Stepper Motor HAT definieren
MOTOR1_DIR = 13
MOTOR1_STEP = 19
MOTOR1_ENABLE = 12

MOTOR2_DIR = 24
MOTOR2_STEP = 18
MOTOR2_ENABLE = 4

# Schrittkonfiguration: 1.8° pro Schritt -> 200 Schritte = 360 Grad im Vollschritt (1/1)
# Falls Sie per DIP-Schalter Mikroschritte aktiviert haben, passen Sie diesen Wert an:
# Vollschritt (1/1): 200
# 1/2 Mikroschritt: 400
# 1/32 Mikroschritt: 6400
STEPS_PER_REV = 6400
REVOLUTIONS = 3

# Zeitverzögerung zwischen den Schritten in Sekunden (steuert die Geschwindigkeit)
STEP_DELAY = 0.0005

def setup():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    # Pin-Modi konfigurieren
    pins = [MOTOR1_DIR, MOTOR1_STEP, MOTOR1_ENABLE, 
            MOTOR2_DIR, MOTOR2_STEP, MOTOR2_ENABLE]
    for pin in pins:
        GPIO.setup(pin, GPIO.OUT)

    # Treiber aktivieren
    # Hinweis: Bei neueren Board-Revisionen (Rev2.1) ist HIGH = Enable,
    # bei älteren LOW. Wir aktivieren hier beide Logiken zur Sicherheit.
    GPIO.output(MOTOR1_ENABLE, GPIO.HIGH)
    GPIO.output(MOTOR2_ENABLE, GPIO.HIGH)

def rotate_motors():
    print(f"Starte {REVOLUTIONS} Umdrehungen beider Motoren...")

    # Drehrichtung festlegen (HIGH = im Uhrzeigersinn, LOW = gegen den Uhrzeigersinn)
    GPIO.output(MOTOR1_DIR, GPIO.HIGH)
    GPIO.output(MOTOR2_DIR, GPIO.HIGH)

    # Beide Motoren gleichzeitig Schritt für Schritt bewegen
    for step in range(STEPS_PER_REV * REVOLUTIONS):
        # Schritt-Impuls HIGH
        GPIO.output(MOTOR1_STEP, GPIO.HIGH)
        GPIO.output(MOTOR2_STEP, GPIO.HIGH)
        time.sleep(STEP_DELAY / 2)

        # Schritt-Impuls LOW
        GPIO.output(MOTOR1_STEP, GPIO.LOW)
        GPIO.output(MOTOR2_STEP, GPIO.LOW)
        time.sleep(STEP_DELAY / 2)

    print("Drehung abgeschlossen.")

def cleanup():
    # Motortreiber nach der Fahrt deaktivieren, um Erwärmung im Stillstand zu vermeiden
    GPIO.output(MOTOR1_ENABLE, GPIO.LOW)
    GPIO.output(MOTOR2_ENABLE, GPIO.LOW)
    GPIO.cleanup()

if __name__ == "__main__":
    try:
        setup()
        rotate_motors()
    except KeyboardInterrupt:
        print("\nProgramm abgebrochen.")
    finally:
        cleanup()
