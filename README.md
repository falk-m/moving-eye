# Eye

![Aufbau](images/IMG_20261211_135850107.jpg)

![Aufbau mit Kugel](images/IMG_20261211_141817935_HDR.jpg)

![Video von Ball der Bewegung folgt](images/VID_20261211_174719068.mp4)

[Video](images/VID_20261211_174719068.mp4)

## Componenten

- Motoren
  - https://www.berrybase.de/waveshare-sm24240-zweiphasen-schrittmotor-1.80-schrittwinkel-1.7a-pro-phase
- Motor Head
  - https://www.berrybase.de/waveshare-stepper-motor-hat-2x-drv8825-1-32-mikroschritte-raspberry-pi-jetson-nano-kompatibel
  - https://www.waveshare.com/wiki/Stepper_Motor_HAT
- Camera
  - https://www.berrybase.de/en/raspberry-pi-noir-camera-module-8mp-v2
- Ball
  - https://www.amazon.de/dp/B0DMYMQ2B2
- Lager
  - https://www.amazon.de/dp/B0D5M88ST8

## Bilderfassung

- Es ist einstellbar, ob die Kamera Gesichter oder Personen erfassen soll, im folgenen Objekt genannt.
- Die Kamera soll ein Objekt anwisieren und die Pupille entsprechend immer auf dieses objekt richten. 
  - Dem zu folge bewegt sich die Popuille, wenn sich das Objekt bewegt.
- Bewegt sich das Objekt über eine Definierte Zeitraum nicht, oder Verschwindet aus dem Bild, soll anderes Objekt gefunden und verfolgt werden.

### Parameter und Konstanten

- x_max, y_max: Größe des Bildes in Pixel
- x,y: Position des zentrum des getrackten objektes auf dem Bild
- has_preview: boolean. Wenn das Script per SSh ausgeführt wird und am Pi kein Bildschirm ist, soll keine Preview generiert werden
- debug: (boolean), Beim debugging sollen die x und y koordinaten auf der Konsole permanent ausgegeben werden

### Python Pakete

- für die Kamera wird "Picamera2" verwendet
- "cv2" wird verwendet für Personen oder Gesichtserkennung

## Motoren

- der Treiber befindet sich im 1/32-Mikroschrittmodus
- **9 Umdrehungen beider Motoren in gleicher Geschwindigkeit drehen die Kugel einmal um 360 Grad**
- drehen beide Motoren in der gleichen Beschwindigkeit 
  - in die gleiche Richtung, dann drehen Sie die Kugel horizontal
  - in entgegengesetzte Richtung, dann drehen sie die Kugel vertikal
- Aug die Kugel ist ein Lunkt aufgemalt (Pupille)
- durch Richtung und Geschwindigkeit beider Motoren kann die Pupille auf der x und y Achse bewegt werden

### Ausrichtung

| Richtung Motor A | Richtung Motor B | Bewegung der Kugel |
| ---------------- | ---------------- | ------------------ |
| Uhrzeigersinn    | gegen Urhzeiger  | nach unten         |
| gegen Urhzeiger  | Uhrzeigersinn    | nach oben          |
| Uhrzeigersinn    | Uhrzeigersinn    | nach links         |
| gegen Urhzeiger  | gegen Urhzeiger  | nach rechts        |

## Steuerung

- Die Motoren sollen im Stillstand automatisch deaktiviert werden.
- D0 bis D5 auf dem Waveshare Stepper Motor HAT stehen alle auf 1 (ON), daher befindet sich der Treiber im 1/32-Mikroschrittmodus
- Die Kamera erfasst wie beschrieben ein Objet und verfolgt es.
  - Dabei werden die x,y koordinaten des zentrum des Objektes aus dem 
- Über die Motoren wird die Kugel so bewegt, dass die Pupille auf das Objekt zeigt 
