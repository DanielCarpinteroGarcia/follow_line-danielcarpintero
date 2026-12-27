import HAL
import WebGUI
import Frequency
import time

#Despegar el dron a 3 metros de altura
HAL.takeoff(3)

last_print = time.monotonic()

while True:
    Frequency.tick(10)

    #Obtener imagenes de las camaras
    frontal = HAL.get_frontal_image()
    ventral = HAL.get_ventral_image()

    #Mostrar las imagenes
    if frontal is not None:
        WebGUI.showImage(frontal)

    if ventral is not None:
        WebGUI.showLeftImage(ventral)

    #Mostrar posicion y estado del dron
    now = time.monotonic()

    if now - last_print >= 3:
        print("Posicion:", HAL.get_position())
        print("Estado de vuelo:", HAL.get_landed_state())
        last_print = now

