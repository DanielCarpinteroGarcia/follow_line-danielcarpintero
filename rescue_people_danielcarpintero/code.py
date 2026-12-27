
import HAL
import WebGUI
import Frequency
import cv2
import time
import math

#Cargar el clasificador de caras de OpenCV
face_cascade = cv2.CascadeClassifier(
    "/resources/exercises/rescue_people/haarcascade_frontalface_default.xml"
)

if face_cascade.empty():
    raise RuntimeError("No se ha podido cargar el clasificador")

#Funcion para detectar caras en una imagen
def detectar_caras(img):

    resultado = img.copy()

    #Convertir a escala de grises
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    #Reducir el tamaño para mejorar el rendimiento
    gray = cv2.resize(gray, None, fx=0.5, fy=0.5)

    #Detectar caras
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(20, 20)
    )

    #Dibujar un rectangulo en cada deteccion
    for (x, y, w, h) in faces:
        x, y = x * 2, y * 2
        w, h = w * 2, h * 2

        cv2.rectangle(
            resultado,
            (x, y),
            (x + w, y + h),
            (0, 255, 0),
            2
        )

    return resultado, len(faces)

ALTURA = 3.0
DISTANCIA_MINIMA = 2.0

#Recorrido aproximado desde el barco
#hasta la zona donde se encuentran las personas
waypoints = [
    (-5, 0),
    (-20, -25),
    (-29, -40),
    (-23, -34),
    (-23, -46),
    (-35, -46),
    (-35, -34)
]

#Variables para controlar el recorrido
waypoint_index = 0
estado = "DESPEGANDO"

last_detection = 0
last_print = time.monotonic()

frontal_count = 0
ventral_count = 0

frontal_result = None
ventral_result = None

#Despegar el dron
HAL.takeoff(ALTURA)

print("Iniciando despegue...")

while True:
    Frequency.tick(5)

    #Obtener la posicion actual del dron
    position = HAL.get_position()
    x, y, z = position

    now = time.monotonic()

    if estado == "DESPEGANDO":

        #Esperar hasta que alcance altura de vuelo
        if HAL.get_landed_state() == 2 or z >= 2.8:
            estado = "BUSCANDO"
            print("Despegue completado")
            print("Comenzando busqueda autonoma")

    elif estado == "BUSCANDO":

        #Obtener el siguiente punto de destino
        target_x, target_y = waypoints[waypoint_index]

        #Mover el dron hacia el punto indicado
        HAL.set_cmd_pos(
            target_x,
            target_y,
            ALTURA,
            0.0
        )

        #Calcular distancia horizontal al objetivo
        distancia = math.sqrt(
            (target_x - x) ** 2 +
            (target_y - y) ** 2
        )

        #Comprobar si ha llegado al destino
        if distancia < DISTANCIA_MINIMA:

            print(
                "Punto alcanzado:",
                waypoint_index + 1
            )

            waypoint_index += 1

            #Comprobar si hemos terminado el recorrido
            if waypoint_index >= len(waypoints):
                estado = "FINALIZADO"
                print("Busqueda finalizada")

    elif estado == "FINALIZADO":

        #Mantener la ultima posicion
        target_x, target_y = waypoints[-1]

        HAL.set_cmd_pos(
            target_x,
            target_y,
            ALTURA,
            0.0
        )

    frontal = HAL.get_frontal_image()
    ventral = HAL.get_ventral_image()

    #Analizar las camaras cada segundo
    if now - last_detection >= 1:

        if frontal is not None:
            frontal_result, frontal_count = detectar_caras(
                frontal
            )

        if ventral is not None:
            ventral_result, ventral_count = detectar_caras(
                ventral
            )

        if frontal_count > 0 or ventral_count > 0:
            print(
                "Posibles caras detectadas:",
                frontal_count + ventral_count
            )
            print("Posicion del dron:", position)

        last_detection = now

    #Mostrar las imagenes de las camaras
    if frontal_result is not None:
        WebGUI.showImage(frontal_result)

    if ventral_result is not None:
        WebGUI.showLeftImage(ventral_result)

    if now - last_print >= 10:

        print("----------------------")
        print("Estado:", estado)
        print("Posicion:", position)

        if estado == "BUSCANDO":
            print(
                "Destino:",
                waypoints[waypoint_index]
            )

            print(
                "Punto:",
                waypoint_index + 1,
                "de",
                len(waypoints)
            )

        print("Caras frontal:", frontal_count)
        print("Caras inferior:", ventral_count)

        last_print = now
