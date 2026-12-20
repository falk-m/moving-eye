#!/usr/bin/env python3
"""
Moving Eye Tracker v11 - Raspberry Pi 3B, Picamera2 & Waveshare Stepper Motor HAT
----------------------------------------------------------------------------------
Neuerungen in v11 (Feinabstimmung der Geschwindigkeit):
1. ANPASSBARE UND ANGENEHMERE GESCHWINDIGKEIT:
   - In v10 war die Spin-Wait Frequenz bei 40 µs (12,5 kHz) extrem aggressiv.
   - In v11 ist `STEP_HALF_INTERVAL = 0.00010` (100 µs High / 100 µs Low = 5,0 kHz) als Standard gesetzt.
   - Das Auge bewegt sich dadurch flüssig, präzise und nicht mehr hektisch.
   - Sie können den Wert im Kopfbereich (`STEP_HALF_INTERVAL`) ganz einfach feineinstellen!
2. REDUZIERTE MAXIMAL-BURSTS (`steps_to_take` bis max. 200 Schritte):
   - Verhindert abrupte große Sprünge und sorgt für harmonischere Verfolgung.
3. Beibehaltene v10-Funktionen:
   - Hochpräzises `time.perf_counter()` Timing.
   - `INVERT_TILT = True` (Korrektes Oben/Unten-Tracking).
   - Absolute Positionierung (`current_eye_steps_pan` & `tilt`).
"""

import math
import os
import sys
import threading
import time
import cv2
import numpy as np
import RPi.GPIO as GPIO

# Try importing Picamera2
try:
    from picamera2 import Picamera2
    HAS_PICAMERA2 = True
except ImportError:
    HAS_PICAMERA2 = False
    print("Hinweis: Picamera2 nicht gefunden. Fallback auf cv2.VideoCapture.")

# ==========================================
# 1. KONFIGURATION & PARAMETER
# ==========================================

# GESCHWINDIGKEITS-EINSTELLUNG (Puls-Halbzeit):
# - 0.00004 (40 µs)  = Extrem schnell (v10)
# - 0.00010 (100 µs) = Ausgewogen, flüssig & präzise (v11 Standard)
# - 0.00015 (150 µs) = Etwas ruhiger / langsamer
STEP_HALF_INTERVAL = 0.00010  # 100 Mikrosekunden

# KINEMATIK & ÜBERSETZUNG:
MOTOR_REVS_PER_360_SPHERE = 9.0  # 9 Motorumdrehungen = 360° Kugelrotation

# MIKROSCHRITT-FAKTOR DES MOTOR HATS:
# DIP-Schalter D0..D5 = 1 -> 1/32 Mikroschritt (Faktor = 32)
# DIP-Schalter D0..D5 = 0 -> Vollschritt (Faktor = 1)
MICROSTEP_FACTOR = 32

# RICHTUNGS-INVERTIERUNG:
INVERT_PAN = False   # Horizontale Richtung (Rechts/Links)
INVERT_TILT = True   # Vertikale Richtung (Oben/Unten)

# KAMERA-MONTAGEMODUS:
# "FIXED": Kamera steht fest im Raum (auf dem Tisch/Gehäuse) und blickt auf die Person.
# "MOBILE": Kamera ist DIREKT auf der beweglichen Augenkugel montiert.
CAMERA_MOUNT_MODE = "FIXED"

# DEBUG-MODUS & SSH PREVIEW:
DEBUG = True
SHOW_PREVIEW = False

# Erkennungsmodus: "FACE" (Gesichter) oder "PERSON" (Personen)
DETECTION_MODE = "FACE"

# Bildauflösung (x_max, y_max)
X_MAX = 640
Y_MAX = 480
CENTER_X = X_MAX // 2
CENTER_Y = Y_MAX // 2

# Kamera Sichtfeld (FOV in Grad)
CAMERA_FOV_H = 62.0  # Horizontales Sichtfeld der Pi Camera v2
CAMERA_FOV_V = 47.0  # Vertikales Sichtfeld

# Hardware-Pins (Waveshare Stepper Motor HAT)
MOTOR_A_DIR = 13
MOTOR_A_STEP = 19
MOTOR_A_ENABLE = 12

MOTOR_B_DIR = 24
MOTOR_B_STEP = 18
MOTOR_B_ENABLE = 4

DIR_CW = GPIO.HIGH
DIR_CCW = GPIO.LOW

# Regelungs- & Geschwindigkeits-Einstellungen
DEADBAND_PIXELS = 15          # Toleranzfenster um Bildmitte in Pixeln
MAX_STATIONARY_SEC = 3.0      # Zeit (Sekunden) bis Zielwechsel bei Stillstand

# Umrechnung: Mikroschritte pro Pixel Abweichung
STEPS_PER_DEGREE = (MOTOR_REVS_PER_360_SPHERE * 200.0 * MICROSTEP_FACTOR) / 360.0  # 160 Mikroschritte/Grad
DEGREES_PER_PIXEL_H = CAMERA_FOV_H / X_MAX                                           # ~0.0968 Grad/Pixel
DEGREES_PER_PIXEL_V = CAMERA_FOV_V / Y_MAX                                           # ~0.0979 Grad/Pixel
STEPS_PER_PIXEL_H = STEPS_PER_DEGREE * DEGREES_PER_PIXEL_H                           # ~15.5 Mikroschritte/Pixel
STEPS_PER_PIXEL_V = STEPS_PER_DEGREE * DEGREES_PER_PIXEL_V                           # ~15.7 Mikroschritte/Pixel

# Globale Thread-Variablen
target_x = CENTER_X
target_y = CENTER_Y
target_active = False

# Aktuell geschätzte Ausrichtung der Augenkugel in Mikroschritten
current_eye_steps_pan = 0
current_eye_steps_tilt = 0

lock = threading.Lock()
running = True


# ==========================================
# HELFER: HAAR-CASCADE SICHER LADEN
# ==========================================
def load_face_cascade():
    cascade_file = 'haarcascade_frontalface_default.xml'
    possible_paths = []

    if hasattr(cv2, 'data') and hasattr(cv2.data, 'haarcascades'):
        possible_paths.append(os.path.join(cv2.data.haarcascades, cascade_file))

    possible_paths.extend([
        f"/usr/share/opencv4/haarcascades/{cascade_file}",
        f"/usr/share/opencv/haarcascades/{cascade_file}",
        f"/usr/local/share/opencv4/haarcascades/{cascade_file}",
        cascade_file
    ])

    for path in possible_paths:
        if os.path.exists(path):
            cascade = cv2.CascadeClassifier(path)
            if not cascade.empty():
                print(f"Gesichtserkennungsmodell geladen von: {path}")
                return cascade

    cascade = cv2.CascadeClassifier(cascade_file)
    if not cascade.empty():
        return cascade

    print(f"FEHLER: '{cascade_file}' konnte in keinem Systempfad gefunden werden!")
    print("Bitte installieren Sie die OpenCV-Datendateien mit: sudo apt install opencv-data")
    sys.exit(1)


# ==========================================
# 2. MOTOR-THREAD (Harmonische Kinematik)
# ==========================================
def motor_control_thread():
    """
    Steuert die Motoren mit angepasstem Spin-Wait Timing für eine
    flüssige, ruhige und dennoch präzise Augenbewegung.
    """
    global current_eye_steps_pan, current_eye_steps_tilt

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    pins = [MOTOR_A_DIR, MOTOR_A_STEP, MOTOR_A_ENABLE,
            MOTOR_B_DIR, MOTOR_B_STEP, MOTOR_B_ENABLE]
    for p in pins:
        GPIO.setup(p, GPIO.OUT)

    GPIO.output(MOTOR_A_ENABLE, GPIO.LOW)
    GPIO.output(MOTOR_B_ENABLE, GPIO.LOW)

    try:
        while running:
            with lock:
                curr_x = target_x
                curr_y = target_y
                active = target_active

            if active:
                dx = curr_x - CENTER_X  # >0: rechts, <0: links
                dy = curr_y - CENTER_Y  # >0: unten, <0: oben

                if CAMERA_MOUNT_MODE.upper() == "FIXED":
                    # Feststehende Kamera:
                    target_steps_pan = int(-dx * STEPS_PER_PIXEL_H) if not INVERT_PAN else int(dx * STEPS_PER_PIXEL_H)
                    target_steps_tilt = int(-dy * STEPS_PER_PIXEL_V) if not INVERT_TILT else int(dy * STEPS_PER_PIXEL_V)

                    err_pan = target_steps_pan - current_eye_steps_pan
                    err_tilt = target_steps_tilt - current_eye_steps_tilt

                    deadband_steps_h = int(DEADBAND_PIXELS * STEPS_PER_PIXEL_H)
                    deadband_steps_v = int(DEADBAND_PIXELS * STEPS_PER_PIXEL_V)

                    sh = 0
                    if err_pan > deadband_steps_h:
                        sh = 1
                    elif err_pan < -deadband_steps_h:
                        sh = -1

                    sv = 0
                    if err_tilt > deadband_steps_v:
                        sv = 1
                    elif err_tilt < -deadband_steps_v:
                        sv = -1

                else:
                    # Mitdrehende Kamera:
                    sh = 0
                    if dx < -DEADBAND_PIXELS:
                        sh = 1 if not INVERT_PAN else -1
                    elif dx > DEADBAND_PIXELS:
                        sh = -1 if not INVERT_PAN else 1

                    sv = 0
                    if dy > DEADBAND_PIXELS:
                        sv = 1 if not INVERT_TILT else -1
                    elif dy < -DEADBAND_PIXELS:
                        sv = -1 if not INVERT_TILT else 1

                # Differenzielle Motor-Kommandos
                cmd_a = sh + sv
                cmd_b = sh - sv

                if cmd_a != 0 or cmd_b != 0:
                    # Ausgewogene Schrittanzahl pro Regelzyklus (max 200 steps)
                    if CAMERA_MOUNT_MODE.upper() == "FIXED":
                        steps_to_take = max(15, min(200, int(max(abs(err_pan), abs(err_tilt)) * 0.4)))
                    else:
                        steps_to_take = max(15, min(200, int(max(abs(dx), abs(dy)) * STEPS_PER_PIXEL_H * 0.3)))

                    # Motoren aktivieren
                    GPIO.output(MOTOR_A_ENABLE, GPIO.HIGH)
                    GPIO.output(MOTOR_B_ENABLE, GPIO.HIGH)

                    GPIO.output(MOTOR_A_DIR, DIR_CW if cmd_a > 0 else DIR_CCW)
                    GPIO.output(MOTOR_B_DIR, DIR_CW if cmd_b > 0 else DIR_CCW)

                    steps_executed_a = 0
                    steps_executed_b = 0

                    # PRÄZISIONSTIMING BURST (perf_counter)
                    for _ in range(steps_to_take):
                        if not running:
                            break

                        # HIGH-Impuls
                        if cmd_a != 0:
                            GPIO.output(MOTOR_A_STEP, GPIO.HIGH)
                            steps_executed_a += 1 if cmd_a > 0 else -1
                        if cmd_b != 0:
                            GPIO.output(MOTOR_B_STEP, GPIO.HIGH)
                            steps_executed_b += 1 if cmd_b > 0 else -1

                        t_target = time.perf_counter() + STEP_HALF_INTERVAL
                        while time.perf_counter() < t_target:
                            pass

                        # LOW-Impuls
                        if cmd_a != 0:
                            GPIO.output(MOTOR_A_STEP, GPIO.LOW)
                        if cmd_b != 0:
                            GPIO.output(MOTOR_B_STEP, GPIO.LOW)

                        t_target = time.perf_counter() + STEP_HALF_INTERVAL
                        while time.perf_counter() < t_target:
                            pass

                    # Positionstracking aktualisieren
                    delta_pan = (steps_executed_a + steps_executed_b) / 2.0
                    delta_tilt = (steps_executed_a - steps_executed_b) / 2.0
                    current_eye_steps_pan += int(delta_pan)
                    current_eye_steps_tilt += int(delta_tilt)

                else:
                    GPIO.output(MOTOR_A_ENABLE, GPIO.LOW)
                    GPIO.output(MOTOR_B_ENABLE, GPIO.LOW)
                    time.sleep(0.005)
            else:
                GPIO.output(MOTOR_A_ENABLE, GPIO.LOW)
                GPIO.output(MOTOR_B_ENABLE, GPIO.LOW)
                time.sleep(0.01)

    finally:
        GPIO.output(MOTOR_A_ENABLE, GPIO.LOW)
        GPIO.output(MOTOR_B_ENABLE, GPIO.LOW)
        GPIO.cleanup()


# ==========================================
# 3. BILDERFASSUNG & OBJEKTERKENNUNG
# ==========================================
def get_distance(p1, p2):
    return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)


def main():
    global target_x, target_y, target_active, running

    print(f"=== Moving Eye Tracker v11 Gestartet ===")
    print(f"Impuls-Timing: {STEP_HALF_INTERVAL*1e6:.0f} µs (5,0 kHz -> Ausgewogene Geschwindigkeit)")
    print(f"Vertikal-Korrektur: INVERT_TILT = {INVERT_TILT}")
    print(f"Horizontale Ausrichtung: INVERT_PAN = {INVERT_PAN}")
    print(f"Montage-Modus: {CAMERA_MOUNT_MODE}")

    if DETECTION_MODE.upper() == "FACE":
        face_cascade = load_face_cascade()
    else:
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    if HAS_PICAMERA2:
        print("Initialisiere Picamera2...")
        picam2 = Picamera2()
        config = picam2.create_preview_configuration(main={"size": (X_MAX, Y_MAX)})
        picam2.configure(config)
        picam2.start()
    else:
        print("Verwende OpenCV VideoCapture Fallback...")
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, X_MAX)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Y_MAX)

    current_target_pos = None
    last_motion_time = time.time()
    last_pos_check = None

    try:
        while running:
            if HAS_PICAMERA2:
                frame = picam2.capture_array()
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
            else:
                ret, frame = cap.read()
                if not ret:
                    break

            detected_objects = []

            if DETECTION_MODE.upper() == "FACE":
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
                )
                for (x, y, w, h) in faces:
                    cx = x + w // 2
                    cy = y + h // 2
                    detected_objects.append((cx, cy, (x, y, w, h)))
            else:
                boxes, _ = hog.detectMultiScale(
                    frame, winStride=(8, 8), padding=(4, 4), scale=1.05
                )
                for (x, y, w, h) in boxes:
                    cx = x + w // 2
                    cy = y + h // 2
                    detected_objects.append((cx, cy, (x, y, w, h)))

            if detected_objects:
                if current_target_pos is None:
                    best = min(detected_objects, key=lambda obj: get_distance((obj[0], obj[1]), (CENTER_X, CENTER_Y)))
                    current_target_pos = (best[0], best[1])
                    last_pos_check = current_target_pos
                    last_motion_time = time.time()
                else:
                    best = min(detected_objects, key=lambda obj: get_distance((obj[0], obj[1]), current_target_pos))
                    new_pos = (best[0], best[1])

                    if get_distance(new_pos, last_pos_check) > 15:
                        last_motion_time = time.time()
                        last_pos_check = new_pos

                    if time.monotonic() - last_motion_time > MAX_STATIONARY_SEC:
                        others = [obj for obj in detected_objects if (obj[0], obj[1]) != current_target_pos]
                        if others:
                            best = min(others, key=lambda obj: get_distance((obj[0], obj[1]), current_target_pos))
                        last_motion_time = time.time()

                    current_target_pos = (best[0], best[1])
            else:
                current_target_pos = None

            with lock:
                if current_target_pos is not None:
                    target_x, target_y = current_target_pos
                    target_active = True
                else:
                    target_active = False

            if DEBUG:
                if current_target_pos is not None:
                    print(f"[DEBUG] Target (x, y): ({target_x:3d}, {target_y:3d}) | Abweichung (dx, dy): ({target_x - CENTER_X:+4d}, {target_y - CENTER_Y:+4d}) | Eye Pan/Tilt steps: ({current_eye_steps_pan}, {current_eye_steps_tilt})")
                else:
                    print("[DEBUG] Kein Objekt erkannt.")

            if SHOW_PREVIEW:
                for (cx, cy, (x, y, w, h)) in detected_objects:
                    is_target = (current_target_pos is not None and (cx, cy) == current_target_pos)
                    color = (0, 255, 0) if is_target else (255, 0, 0)
                    label = "Pupille" if is_target else "Objekt"
                    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                    cv2.circle(frame, (cx, cy), 5, color, -1)
                    cv2.putText(frame, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

                cv2.circle(frame, (CENTER_X, CENTER_Y), DEADBAND_PIXELS, (0, 255, 255), 1)
                cv2.imshow("Moving Eye Tracker v11", frame)

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

    finally:
        running = False
        if not HAS_PICAMERA2 and 'cap' in locals():
            cap.release()
        if SHOW_PREVIEW:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    t = threading.Thread(target=motor_control_thread, daemon=True)
    t.start()

    try:
        main()
    except KeyboardInterrupt:
        print("\nSkript beendet.")
    finally:
        running = False
        time.sleep(0.2)