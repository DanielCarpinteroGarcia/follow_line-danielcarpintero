import WebGUI
import HAL
import Frequency
import cv2
import numpy as np
import math
import time

# Mantenemos la ruta y la altura de la prueba de 13 puntos
ALTURA = 3.0
DISTANCIA_MINIMA = 2.0
RADIO_ZONA = 2.5
waypoints = [
    (8, -6), (20, -15), (32, -22), (40, -22),
    (40, -28), (35, -28), (30, -28),
    (30, -34), (35, -34), (40, -34),
    (40, -40), (35, -40), (30, -40)
]

ruta_xml = "/resources/exercises/rescue_people/haarcascade_frontalface_default.xml"
detector = cv2.CascadeClassifier(ruta_xml)
if detector.empty():
    raise RuntimeError("No se ha podido cargar el clasificador de caras")

kernel = np.ones((3, 3), np.uint8)
registros = []


def buscar_caras(imagen):
    # El mar tiene mas azul que rojo. Comprobamos el orden de los canales.
    diferencia = imagen[:, :, 2].astype(np.int16) - imagen[:, :, 0]
    if np.median(diferencia[::8, ::8]) > 0:
        diferencia = -diferencia
        imagen = cv2.cvtColor(imagen, cv2.COLOR_RGB2BGR)

    # El color solo selecciona recortes para analizar con Haar
    mascara = (diferencia > 6).astype(np.uint8)
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, kernel)
    regiones = cv2.connectedComponentsWithStats(mascara)[2]
    gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
    alto, ancho = gris.shape
    resultados = []

    for region in regiones[1:]:
        x, y, w, h, area = map(int, region)
        if area < 80 or min(w, h) < 9 or area > 0.30 * alto * ancho:
            continue

        cx, cy = x + w / 2, y + h / 2
        escala = 82.0 / max(w, h)
        giro = None

        # Giramos solo el recorte de la posible cabeza
        for angulo in range(0, 360, 20):
            matriz = cv2.getRotationMatrix2D((cx, cy), angulo, escala)
            matriz[:, 2] += [64 - cx, 64 - cy]
            recorte = cv2.warpAffine(
                gris, matriz, (128, 128), borderMode=cv2.BORDER_REPLICATE
            )
            caras = detector.detectMultiScale(
                recorte, scaleFactor=1.05, minNeighbors=6,
                minSize=(34, 34), maxSize=(108, 108)
            )

            # Solo aceptamos caras centradas en la zona de color
            for u, v, a, b in caras:
                if abs(u + a / 2 - 64) < 20 and abs(v + b / 2 - 64) < 20:
                    giro = angulo
                    break
            if giro is not None:
                break

        # La caja de color ya esta en las coordenadas de la imagen original
        resultados.append((x, y, w, h, giro))
    return resultados


def registrar_zona(px, py, distancia_centro, usadas):
    # Guardamos la posicion del dron cuando la cara esta mas centrada.
    # Son zonas de observacion aproximadas, no coordenadas GPS exactas.
    cerca = None
    minimo = RADIO_ZONA
    for i, zona in enumerate(registros):
        if i in usadas:
            continue
        d = math.hypot(px - zona[0], py - zona[1])
        if d < minimo:
            minimo = d
            cerca = i

    if cerca is None:
        cerca = len(registros)
        registros.append((px, py, distancia_centro))
        print(f"Nueva zona {cerca + 1} | X={px:.2f} Y={py:.2f}")
    elif distancia_centro < registros[cerca][2]:
        registros[cerca] = (px, py, distancia_centro)

    usadas.add(cerca)
    return cerca + 1


def analizar(imagen, px, py):
    salida = imagen.copy()
    alto, ancho = imagen.shape[:2]
    usadas = set()
    for x, y, w, h, giro in buscar_caras(imagen):
        if giro is None:
            color = (0, 255, 255)
            texto = "CANDIDATA"
        else:
            color = (0, 255, 0)
            distancia = math.hypot((x + w / 2) / ancho - 0.5,
                                   (y + h / 2) / alto - 0.5)
            numero = registrar_zona(px, py, distancia, usadas)
            texto = f"CARA Z{numero}"
        cv2.rectangle(salida, (x, y), (x + w - 1, y + h - 1), color, 3)
        cv2.putText(salida, texto, (max(0, min(x, ancho - 105)), max(18, y - 5)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2, cv2.LINE_AA)
    return salida


# Inicio de la mision
estado = "DESPEGANDO"
punto = 0
anterior = None
ultima_salida = None
ultimo_informe = 0.0
HAL.takeoff(ALTURA)

while True:
    Frequency.tick(5)
    posicion = HAL.get_position()
    if posicion is None:
        continue
    px, py, pz = map(float, posicion)

    if estado == "DESPEGANDO" and pz >= ALTURA - 0.4:
        estado = "BUSCANDO"

    if estado == "BUSCANDO":
        tx, ty = waypoints[punto]
        HAL.set_cmd_pos(tx, ty, ALTURA, 0.0)
        if math.hypot(tx - px, ty - py) < DISTANCIA_MINIMA:
            punto += 1
            print("Punto alcanzado:", punto, "de", len(waypoints))
            if punto == len(waypoints):
                estado = "REGRESANDO"
                print("Regresando. Seguimos detectando dentro de la zona.")

    elif estado == "REGRESANDO":
        HAL.set_cmd_pos(0.0, 0.0, ALTURA, 0.0)
        if math.hypot(px, py) < DISTANCIA_MINIMA:
            estado = "ATERRIZANDO"
            HAL.land()

    elif estado == "ATERRIZANDO" and HAL.get_landed_state() == 1:
        estado = "FINALIZADO"
        print("Fin de la mision. Zonas registradas:", len(registros))
        for i, (x, y, _) in enumerate(registros, 1):
            print(f"Zona {i} | X={x:.2f} Y={y:.2f}")

    if estado == "FINALIZADO":
        continue

    # Solo detectamos en la camara inferior. La frontal se muestra como referencia.
    frontal = HAL.get_frontal_image()
    if frontal is not None:
        WebGUI.showImage(frontal)

    inferior = HAL.get_ventral_image()
    en_zona = 25 <= px <= 50 and -44 <= py <= -18
    activo = en_zona and estado in ("BUSCANDO", "REGRESANDO")
    if inferior is not None:
        if activo:
            # Si se repite el fotograma, mantenemos su recuadro sin volver a contar
            if anterior is None or not np.array_equal(inferior, anterior):
                anterior = inferior.copy()
                ultima_salida = analizar(anterior, px, py)
            vista = ultima_salida.copy()
        else:
            anterior = None
            vista = inferior.copy()

        aviso = "HAAR ON" if activo else "HAAR OFF"
        cv2.putText(vista, f"{aviso} | Zonas {len(registros)}", (6, vista.shape[0] - 9),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
        WebGUI.showLeftImage(vista)

    ahora = time.monotonic()
    if ahora - ultimo_informe >= 10:
        print(f"{estado} | X={px:.2f} Y={py:.2f} Z={pz:.2f} | Zonas: {len(registros)}")
        ultimo_informe = ahora
