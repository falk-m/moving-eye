#!/usr/bin/env python3
"""
Test-Skript: 20 Motorumdrehungen in 3 Sekunden
----------------------------------------------
Führt 20 vollständige Umdrehungen der Schrittmotoren innerhalb von 3,0 Sekunden aus.
Unterstützt sowohl den 1/32-Mikroschrittmodus (DIP D0..D5 = 1) als auch Vollschritt (DIP D0..D5 = 0).
"""

import time
import RPi.GPIO as GPIO

# ==========================================
# 1. KONFIGURATION & EINSTELLUNGEN
# ==========================================

# MIKROSCHRITT-EINSTELLUNG:
# Setzen Sie 32, wenn DIP-Schalter D0..D5 auf 1 stehen (1/32 Mikroschritte).
# Setzen Sie 1, wenn DIP-Schalter D0..D5 auf 0 stehen (Vollschritt).
MICROSTEPPING = 32

# ZIELEINSTELLUNGEN:
REVOLUTIONS = 8          # Anzahl der gewünschten Umdrehungen
TARGET_TIME = 5.0         # Zielzeit in Sekunden

# HARDWARE PARAMETER (Waveshare Stepper HAT)
STEPS_PER_REV = 200       # 1,8° pro Schritt (SM24240 Motor)

# Motor A (Motor 1)
MOTOR_A_DIR = 13
MOTOR_A_STEP = 19
MOTOR_A_ENABLE = 12

# Motor B (Motor 2)
MOTOR_B_DIR = 24
MOTOR_B_STEP = 18
MOTOR_B_ENABLE = 4


def setup():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    pins = [MOTOR_A_DIR, MOTOR_A_STEP, MOTOR_A_ENABLE,
            MOTOR_B_DIR, MOTOR_B_STEP, MOTOR_B_ENABLE]
    for pin in pins:
        GPIO.setup(pin, GPIO.OUT)

    # Motortreiber aktivieren (ENABLE auf HIGH)
    GPIO.output(MOTOR_A_ENABLE, GPIO.HIGH)
    GPIO.output(MOTOR_B_ENABLE, GPIO.HIGH)


def run_test():
    total_steps = REVOLUTIONS * STEPS_PER_REV * MICROSTEPPING
    step_interval = TARGET_TIME / total_steps
    half_interval = step_interval / 2.0

    print(f"=== Test-Start: {REVOLUTIONS} Umdrehungen in {TARGET_TIME} Sekunden ===")
    print(f"Mikroschritt-Faktor: {MICROSTEPPING}x (DIP D0..D5 = {'1' if MICROSTEPPING == 32 else '0'})")
    print(f"Erforderliche Schritte gesamt: {total_steps:,} Schritte")
    print(f"Frequenz: {total_steps / TARGET_TIME:,.1f} Hz")
    print(f"Impuls-Halbzeit: {half_interval * 1e6:.2f} µs")
    print("Starte Rotation...")

    # Drehrichtung setzen (beide CW)
    GPIO.output(MOTOR_A_DIR, GPIO.HIGH)
    GPIO.output(MOTOR_B_DIR, GPIO.HIGH)

    start_time = time.perf_counter()

    # Präzisions-Schleife für hochfrequente Impulsausgabe
    for step in range(total_steps):
        # HIGH Impuls
        GPIO.output(MOTOR_A_STEP, GPIO.HIGH)
        GPIO.output(MOTOR_B_STEP, GPIO.HIGH)
        t_target = time.perf_counter() + half_interval
        while time.perf_counter() < t_target:
            pass

        # LOW Impuls
        GPIO.output(MOTOR_A_STEP, GPIO.LOW)
        GPIO.output(MOTOR_B_STEP, GPIO.LOW)
        t_target = time.perf_counter() + half_interval
        while time.perf_counter() < t_target:
            pass

    elapsed = time.perf_counter() - start_time
    print(f"Fertig! Gemessene Gesamtdauer: {elapsed:.4f} Sekunden.")
    rpm = (REVOLUTIONS / elapsed) * 60.0
    print(f"Erreichte Drehzahl: {rpm:.1f} U/min (RPM)")


def cleanup():
    # Treiber wieder deaktivieren (Fiepschutz / Strom sparen)
    GPIO.output(MOTOR_A_ENABLE, GPIO.LOW)
    GPIO.output(MOTOR_B_ENABLE, GPIO.LOW)
    GPIO.cleanup()


if __name__ == "__main__":
    try:
        setup()
        run_test()
    finally:
        cleanup()