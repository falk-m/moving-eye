from picamera2 import Picamera2
from time import sleep

kamera = Picamera2()
kamera.start()
sleep(2) # Kamera und Belichtung einschwingen lassen
kamera.capture_file("bild.jpg")
kamera.stop()