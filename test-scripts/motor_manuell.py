import curses
import time

import RPi.GPIO as GPIO


# BCM-Pinbelegung des Waveshare Stepper Motor HAT
MOTOR_X_DIR = 13
MOTOR_X_STEP = 19
MOTOR_X_ENABLE = 12

MOTOR_Y_DIR = 24
MOTOR_Y_STEP = 18
MOTOR_Y_ENABLE = 4

# Drehrichtung bei Bedarf an die Montage anpassen.
HORIZONTAL_DIRECTION = 1
VERTICAL_DIRECTION = 1
INVERT_MOTOR_2 = False

# Der HAT steht ab Werk auf 1/32-Mikroschritten (6400 Impulse/Umdrehung).
MAX_STEP_RATE = 500
ACCELERATION = 2000
INITIAL_KEY_REPEAT_DELAY = 0.6
KEY_RELEASE_TIMEOUT = 0.15
STEP_PULSE_WIDTH = 0.00001
POLL_INTERVAL_MS = 1

# Waveshare Rev2.1: HIGH aktiviert den Treiber; ältere Revisionen benötigen LOW.
MOTOR_ENABLE_ACTIVE_LEVEL = GPIO.HIGH
MOTOR_ENABLE_INACTIVE_LEVEL = (
    GPIO.LOW if MOTOR_ENABLE_ACTIVE_LEVEL == GPIO.HIGH else GPIO.HIGH
)


def setup():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    pins = [
        MOTOR_X_DIR,
        MOTOR_X_STEP,
        MOTOR_X_ENABLE,
        MOTOR_Y_DIR,
        MOTOR_Y_STEP,
        MOTOR_Y_ENABLE,
    ]
    for pin in pins:
        GPIO.setup(pin, GPIO.OUT)

    GPIO.output(MOTOR_X_STEP, GPIO.LOW)
    GPIO.output(MOTOR_Y_STEP, GPIO.LOW)
    GPIO.output(MOTOR_X_ENABLE, MOTOR_ENABLE_ACTIVE_LEVEL)
    GPIO.output(MOTOR_Y_ENABLE, MOTOR_ENABLE_ACTIVE_LEVEL)


def step_motors(horizontal, vertical):
    horizontal *= HORIZONTAL_DIRECTION
    vertical *= VERTICAL_DIRECTION

    motor_x = horizontal + vertical
    motor_y = horizontal - vertical
    if INVERT_MOTOR_2:
        motor_y = -motor_y

    if motor_x:
        GPIO.output(MOTOR_X_DIR, GPIO.HIGH if motor_x > 0 else GPIO.LOW)
    if motor_y:
        GPIO.output(MOTOR_Y_DIR, GPIO.HIGH if motor_y > 0 else GPIO.LOW)

    if motor_x:
        GPIO.output(MOTOR_X_STEP, GPIO.HIGH)
    if motor_y:
        GPIO.output(MOTOR_Y_STEP, GPIO.HIGH)
    time.sleep(STEP_PULSE_WIDTH)
    if motor_x:
        GPIO.output(MOTOR_X_STEP, GPIO.LOW)
    if motor_y:
        GPIO.output(MOTOR_Y_STEP, GPIO.LOW)


def control_with_arrows(screen):
    screen.clear()
    screen.addstr(0, 0, "Kugelsteuerung mit den Pfeiltasten")
    screen.addstr(2, 0, "Pfeiltaste druecken oder gedrueckt halten.")
    screen.addstr(3, 0, "Mit Q oder Esc beenden.")
    screen.refresh()
    screen.timeout(POLL_INTERVAL_MS)

    movements = {
        curses.KEY_LEFT: (-1, 0),
        curses.KEY_RIGHT: (1, 0),
        curses.KEY_UP: (0, -1),
        curses.KEY_DOWN: (0, 1),
    }

    desired_direction = (0, 0)
    direction = (0, 0)
    last_key_time = 0.0
    key_repeat_detected = False
    step_rate = 0.0
    next_step_time = 0.0
    previous_time = time.monotonic()

    while True:
        key = screen.getch()
        now = time.monotonic()
        if key in (ord("q"), ord("Q"), 27):
            break
        if key in movements:
            new_direction = movements[key]
            if (
                new_direction == desired_direction
                and now - last_key_time <= INITIAL_KEY_REPEAT_DELAY
            ):
                key_repeat_detected = True
            elif now - last_key_time > KEY_RELEASE_TIMEOUT:
                key_repeat_detected = False
            desired_direction = new_direction
            last_key_time = now

        repeat_timeout = (
            KEY_RELEASE_TIMEOUT if key_repeat_detected else INITIAL_KEY_REPEAT_DELAY
        )
        if now - last_key_time > repeat_timeout:
            desired_direction = (0, 0)
            key_repeat_detected = False

        elapsed = now - previous_time
        previous_time = now

        if desired_direction != direction:
            target_rate = 0
        else:
            target_rate = MAX_STEP_RATE if direction != (0, 0) else 0

        if step_rate < target_rate:
            step_rate = min(target_rate, step_rate + ACCELERATION * elapsed)
        elif step_rate > target_rate:
            step_rate = max(target_rate, step_rate - ACCELERATION * elapsed)

        if step_rate == 0 and direction != desired_direction:
            direction = desired_direction
            next_step_time = now

        if direction != (0, 0) and step_rate > 0 and now >= next_step_time:
            step_motors(*direction)
            next_step_time = now + 1 / step_rate


def cleanup():
    GPIO.output(MOTOR_X_ENABLE, MOTOR_ENABLE_INACTIVE_LEVEL)
    GPIO.output(MOTOR_Y_ENABLE, MOTOR_ENABLE_INACTIVE_LEVEL)
    GPIO.cleanup()


if __name__ == "__main__":
    setup()
    try:
        curses.wrapper(control_with_arrows)
    except KeyboardInterrupt:
        print("\nProgramm abgebrochen.")
    finally:
        cleanup()