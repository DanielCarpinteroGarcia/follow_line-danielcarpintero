import HAL
import WebGUI
import Frequency
import cv2
import time

#Cargar el clasificador de caras de OpenCV
face_cascade = cv2.CascadeClassifier(
    "/resources/exercises/rescue_people/haarcascade_frontalface_default.xml"
)

#Comprobar que el clasificador se ha cargado
if face_cascade.empty():
    raise RuntimeError("No se ha podido cargar el clasificador de caras")

#Funcion para detectar caras en una imagen
def detectar_caras(img):

    #Copiar la imagen para dibujar sobre ella
    resultado = img.copy()

    #Convertir la imagen a escala de grises
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    #Reducir el tamaño para mejorar el rendimiento
    gray = cv2.resize(gray, None, fx=0.5, fy=0.5)

    #Detectar caras mediante Haar Cascade
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(20, 20)
    )

    #Dibujar un rectangulo alrededor de cada cara
    for (x, y, w, h) in faces:

        #Recuperar las coordenadas originales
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


#Despegar el dron a 3 metros
HAL.takeoff(3)

#Variables para mostrar informacion
last_detection = 0
last_print = time.monotonic()

frontal_count = 0
ventral_count = 0

frontal_result = None
ventral_result = None

while True:
    Frequency.tick(5)

    #Obtener imagenes de las camaras
    frontal = HAL.get_frontal_image()
    ventral = HAL.get_ventral_image()

    now = time.monotonic()

    #Analizar las camaras cada segundo
    #para no sobrecargar el simulador
    if now - last_detection >= 1:

        if frontal is not None:
            frontal_result, frontal_count = detectar_caras(frontal)

        if ventral is not None:
            ventral_result, ventral_count = detectar_caras(ventral)

        last_detection = now

    #Mostrar imagenes con las detecciones
    if frontal_result is not None:
        WebGUI.showImage(frontal_result)

    if ventral_result is not None:
        WebGUI.showLeftImage(ventral_result)

    #Mostrar informacion cada 5 segundos
    if now - last_print >= 5:

        print("Posicion del dron:", HAL.get_position())
        print("Caras en camara frontal:", frontal_count)
        print("Caras en camara inferior:", ventral_count)

        last_print = now
