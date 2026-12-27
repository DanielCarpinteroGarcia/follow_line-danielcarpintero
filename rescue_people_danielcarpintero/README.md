# Rescue People

**Daniel Carpintero García · Robótica · Máster en Sistemas Inteligentes · Universitat Jaume I**

El objetivo de esta práctica es que un dron despegue desde una plataforma, busque a las personas que se encuentran en el mar y guarde una ubicación aproximada de cada detección para facilitar un rescate posterior.

En la ejecución documentada, el dron **alcanzó los 13 puntos de la ruta, registró tres zonas con detecciones faciales e inició el regreso a la plataforma**. Una de las principales dificultades fue detectar las caras cuando aparecían giradas en la cámara inferior.

[Código de la práctica](./code.py) · [Capturas de las pruebas](./capturas/) · [Resultados](#resultados-y-rendimiento)

## Cómo ejecutar la práctica

He utilizado Unibotics con el simulador Gazebo y el backend de robótica en local. Las pruebas se realizaron en Windows con Docker Desktop y WSL 2.

### 1. Iniciar el backend

Con Docker Desktop en ejecución y configurado para utilizar contenedores Linux, abre PowerShell. La primera vez, descarga la imagen del backend.

```powershell
docker pull jderobot/robotics-backend:latest
```

Para iniciar el contenedor, ejecuta el siguiente comando.

```powershell
docker run --rm -it -p 6080-6090:6080-6090 -p 7163:7163 jderobot/robotics-backend:latest
```

Deja abierta la terminal durante la práctica. Cuando aparezca el mensaje `Listening on port 7163 for clients`, el backend estará esperando la conexión.

### 2. Abrir el ejercicio en Unibotics

1. Accede a [Unibotics](https://unibotics.org/) y abre el ejercicio **Rescue People** de la sección de drones.
2. Selecciona la conexión **Local ROS2 (Robotics Backend)** y conecta el simulador.
3. Espera a que se cargue el escenario con el dron sobre la plataforma.
4. Copia el contenido de [code.py](./code.py) en el editor de Python del ejercicio. El archivo de la raíz del repositorio corresponde a la práctica Follow Line.
5. Inicia la ejecución. El dron despegará y comenzará el recorrido automáticamente.

El código utiliza `HAL` para controlar el dron y leer sus sensores, `WebGUI` para mostrar las cámaras y `Frequency` para regular el bucle. El procesamiento de imágenes se realiza con OpenCV y NumPy dentro del entorno del ejercicio.

### 3. Comprobar la ejecución

El panel izquierdo muestra la cámara inferior con el resultado del detector. El derecho muestra la cámara frontal como referencia. En la consola se puede seguir la posición del dron, el avance de la ruta y las zonas registradas.

| Indicador | Significado |
|---|---|
| `HAAR OFF` | La detección está desactivada en esa posición o fase del vuelo. |
| `HAAR ON` | El detector está activo. Puede seguir habiendo cero zonas registradas. |
| `CANDIDATA` en amarillo | La región ha pasado el filtro de color y tamaño, pero Haar no ha confirmado una cara centrada en ella. |
| `CARA Z1` en verde | El detector ha encontrado una cara y la ha asociado a la zona 1. |
| `Zonas 3` | Se han acumulado tres zonas durante la ejecución. |

Para repetir la prueba desde las mismas condiciones, detén la ejecución y reinicia el escenario con el dron en la plataforma. Si la conexión se queda en `Connecting`, comprueba que el contenedor sigue activo mediante `docker ps` y que has seleccionado la conexión local.

## Cómo funciona el programa

### Navegación autónoma

El programa divide la misión en cinco estados. En cada iteración obtiene la posición del dron con `HAL.get_position()` y decide qué orden enviar según el estado actual.

| Estado | Acción y condición de cambio |
|---|---|
| `DESPEGANDO` | Solicita una altura de 3 m con `HAL.takeoff()`. Cuando la lectura de Z alcanza 2,6 m, empieza la navegación. |
| `BUSCANDO` | Envía el siguiente destino mediante `HAL.set_cmd_pos()`. Avanza al punto siguiente cuando la distancia horizontal al objetivo es inferior a 2 m. |
| `REGRESANDO` | Tras alcanzar el punto 13, dirige el dron hacia el origen local `(0, 0)`. La detección sigue activa mientras permanece en la zona de búsqueda. |
| `ATERRIZANDO` | A menos de 2 m del origen, llama a `HAL.land()` y espera la confirmación de aterrizaje. |
| `FINALIZADO` | Cuando `HAL.get_landed_state()` devuelve 1, imprime el resumen de zonas y sus coordenadas. |

La ruta está definida en metros respecto al punto de partida. Durante las pruebas ajusté los destinos observando en Gazebo por dónde pasaba el dron. Los primeros puntos sirven para aproximarse y los siguientes forman un recorrido en zigzag.

| Puntos | Destinos en orden de vuelo, en metros |
|---|---|
| 1–4 | `(8, -6)` → `(20, -15)` → `(32, -22)` → `(40, -22)` |
| 5–7 | `(40, -28)` → `(35, -28)` → `(30, -28)` |
| 8–10 | `(30, -34)` → `(35, -34)` → `(40, -34)` |
| 11–13 | `(40, -40)` → `(35, -40)` → `(30, -40)` |

Para decidir cuándo cambiar de destino se calcula la distancia horizontal con `math.hypot(tx - px, ty - py)`. De esta forma el dron puede continuar sin tener que coincidir exactamente con cada coordenada. La orientación se mantiene en 0 radianes, por lo que puede desplazarse lateralmente al cambiar de pasada.

La detección se activa cuando el dron está buscando o regresando y se encuentra entre **25 y 50 m en X** y entre **−44 y −18 m en Y**. Estos límites se aplican al detector. Los puntos de la ruta determinan por dónde vuela.

### Detección de caras

En las primeras pruebas aparecían recuadros sobre el agua y, en cambio, algunas caras se quedaban sin marcar incluso cuando el dron pasaba por encima. Para resolver ambos problemas dividí la detección en dos pasos. Primero selecciono regiones que se diferencian del mar y después compruebo si contienen una cara.

#### 1. Selección de regiones candidatas

La función `buscar_caras()` utiliza la imagen de la cámara inferior. En este escenario, el azul suele predominar en el agua. El programa comprueba el orden de los canales tomando una muestra de la imagen y calcula la diferencia entre el rojo y el azul.

Los píxeles en los que el rojo supera al azul en más de 6 unidades pasan a formar parte de una máscara. Después se aplica una apertura morfológica con un elemento de 3 × 3 píxeles para eliminar pequeños grupos aislados.

Con `cv2.connectedComponentsWithStats()` se agrupan los píxeles conectados. Se descartan las regiones de menos de 80 píxeles de área, las que tienen algún lado inferior a 9 píxeles y las que ocupan más del 30 % de la imagen. Las regiones restantes pasan al detector facial.

#### 2. Comprobación con Haar Cascade

El clasificador que proporciona el ejercicio se carga una sola vez al iniciar el programa.

```text
/resources/exercises/rescue_people/haarcascade_frontalface_default.xml
```

El problema de aplicar el clasificador directamente es que las personas pueden aparecer en cualquier orientación. Por ejemplo, en la última captura la cabeza está inclinada y la cara aparece casi boca abajo. Para comprobarla, el programa gira el recorte sin cambiar la orientación del dron.

Para cada región candidata se realizan los siguientes pasos.

1. Se calcula su centro y se ajusta la escala para que su lado mayor mida aproximadamente 82 píxeles.
2. Se genera un recorte en escala de grises de 128 × 128 píxeles, centrado en la región.
3. Se prueban giros de 0° a 340° en intervalos de 20°, con un máximo de 18 orientaciones.
4. Se aplica `detectMultiScale()` con `scaleFactor=1.05`, `minNeighbors=6` y tamaños de cara entre 34 × 34 y 108 × 108 píxeles.
5. Se acepta la detección si el centro de la cara queda a menos de 20 píxeles del centro del recorte en cada eje. En ese momento se dejan de probar ángulos para esa región.

La función `analizar()` dibuja el rectángulo sobre la región de la imagen original. Así se puede ver dónde estaba la cabeza y cómo estaba orientada cuando el dron pasó por encima.

### Registro de las ubicaciones

Una misma persona puede aparecer en varios fotogramas consecutivos. Si se añadiera un registro por cada recuadro verde, el resultado dependería del tiempo que el dron permaneciera sobre ella.

Para reducir las repeticiones, `registrar_zona()` compara la posición horizontal del dron con las posiciones guardadas en la lista `registros`.

- Si hay una zona disponible a menos de **2,5 m**, se reutiliza la más cercana.
- Si la cara se ve más centrada que en la observación anterior de esa zona, se actualizan sus coordenadas con la posición actual del dron.
- Si no hay una zona cercana disponible, se crea una nueva y se imprime su posición.
- Dos detecciones del mismo fotograma no pueden utilizar el mismo registro.

Por ejemplo, las primeras posiciones registradas para Z1 y Z2 estaban separadas unos 3,90 m. Como esta distancia supera el radio de agrupación, ambas observaciones se guardaron en zonas distintas.

Las coordenadas se conservan en memoria durante la ejecución y se muestran en la consola. Representan la posición local del dron al observar una cara. Si la cara aparece en un extremo de la imagen, la persona puede estar desplazada respecto a esa posición. Por eso se da preferencia a las observaciones más centradas.

## Evolución de la práctica

Las primeras seis capturas corresponden a versiones intermedias. Permiten ver los cambios realizados antes de llegar al recorrido de 13 puntos.

| Prueba | Qué comprobé y qué cambié |
|---|---|
| [01 · Cámaras](./capturas/01_camaras.png) | Comprobé la imagen de ambas cámaras y la lectura de la posición inicial sobre la plataforma. |
| [02 · Despegue](./capturas/02_despegue.png) | Verifiqué que el dron se elevaba y que la lectura de altura se estabilizaba alrededor de 3 m. |
| [03 · Detector sin desplazamiento](./capturas/03_detector_caras_sin_movimiento.png) | Probé el clasificador con el dron sobre la plataforma. En esa prueba ambas cámaras mostraban cero caras. |
| [04 · Primera navegación](./capturas/04_navegacion.png) | Añadí una ruta inicial de siete puntos. El primer destino era `(-5, 0)`. |
| [05 · Zona de búsqueda](./capturas/05_zona_busqueda.png) | El dron se alejaba de la plataforma hacia valores negativos de X y no llegaba a las personas. Revisé el sentido del desplazamiento. |
| [06 · Revisión del despegue](./capturas/06_correcion_direccion.png) | Al probar la ruta corregida, la consola seguía mostrando `DESPEGANDO` con Z próxima a 3 m. Ajusté la condición que permite pasar al estado de búsqueda. |

Una vez corregido el recorrido, quedaban dos problemas de visión. En una versión el detector marcaba zonas de mar antes de llegar a las personas. Al endurecer la comprobación, conseguí que aparecieran candidatas, pero el dron podía terminar la ruta sin confirmar ninguna.

En la versión actual el color permite descartar gran parte del agua y Haar comprueba cada recorte en distintas orientaciones. Una detección válida basta para registrar la zona. La agrupación espacial se encarga después de reducir las repeticiones.

## Ejemplos de la ejecución final

### 1. Llegada a la zona de búsqueda

En Gazebo ya aparecen varias personas y en la cámara frontal se ve una de ellas. Sin embargo, la cámara inferior todavía muestra agua. El indicador `HAAR ON | Zonas 0` permite comprobar que el detector está activo y que aún no ha registrado ninguna zona.

<img src="./capturas/07_deteccion_persona.png" alt="Dron en la zona de búsqueda con la cámara inferior sobre el agua y cero zonas registradas" width="510">

### 2. Primera detección

Después de alcanzar el punto 9, la cara entra por la derecha de la cámara inferior. Aparece el recuadro verde `CARA Z1` y la consola muestra la posición de la primera observación.

<img src="./capturas/08_cara_01.png" alt="Primera cara marcada en verde en el lateral derecho de la cámara inferior" width="510">

### 3. Segunda detección

Tras alcanzar el punto 10, se observa otra cara cerca del borde superior izquierdo. La etiqueta cambia a `CARA Z2` y el contador aumenta a dos zonas.

<img src="./capturas/09_cara_02.png" alt="Segunda zona registrada con la cara cerca del borde superior izquierdo" width="510">

### 4. Cara girada y comienzo del regreso

La tercera cara aparece inclinada. El recuadro verde muestra `CARA Z3`. En la parte inferior de la consola también se ve que el dron ha alcanzado el punto 13 de 13 y ha iniciado el regreso.

<img src="./capturas/10_cara_03.png" alt="Cara inclinada de la zona 3 y consola con el último punto alcanzado y el inicio del regreso" width="510">

## Resultados y rendimiento

Los siguientes datos corresponden a la ejecución de las capturas 07 a 10. Las posiciones son las que imprimió el programa al crear cada zona por primera vez. Pueden actualizarse si se obtiene una observación más centrada.

| Zona | X local (m) | Y local (m) | Momento del registro |
|---|---:|---:|---|
| Z1 | 34,63 | −33,70 | Entre los puntos 9 y 10 |
| Z2 | 38,52 | −33,92 | Entre los puntos 10 y 11 |
| Z3 | 32,62 | −39,88 | Entre los puntos 12 y 13 |

| Indicador | Resultado observado |
|---|---|
| Puntos de navegación alcanzados | 13 de 13 |
| Zonas registradas al iniciar el regreso | 3 |
| Altura durante las pasadas mostradas | Aproximadamente 3 m |
| Detección de una cara inclinada | Visible en la captura 10 |
| Última fase documentada | Inicio del regreso a la base |

### Coste del procesamiento

Probar 18 giros sobre toda la imagen en cada iteración habría supuesto repetir el análisis de grandes zonas de agua. Para reducir ese trabajo, el programa gira únicamente recortes de 128 × 128 píxeles. Si la máscara no encuentra regiones válidas, se evita por completo la llamada al clasificador.

Además, si la cámara devuelve exactamente la misma imagen, se reutiliza el resultado anterior. El bucle tiene una frecuencia objetivo de 5 Hz mediante `Frequency.tick(5)`. La cantidad de imágenes nuevas analizadas por segundo depende de la cámara y del tiempo de procesamiento.

### Alcance de los resultados

Completar los 13 puntos demuestra que el dron ha seguido la ruta programada. La separación entre pasadas puede dejar áreas fuera del campo de visión de la cámara. Las tres zonas registradas tampoco permiten calcular qué porcentaje de las personas del escenario se ha localizado.

El radio de agrupación introduce otro margen de error. Dos personas cercanas podrían acabar en una misma zona al observarlas en momentos distintos. También podría registrarse una misma persona dos veces si las posiciones del dron están suficientemente separadas.

Para medir mejor el rendimiento, se podría repetir el vuelo varias veces, anotar la duración de cada misión y comparar las ubicaciones obtenidas con las posiciones reales de las personas en Gazebo. Para comprobar el aterrizaje, hay que dejar la simulación en marcha hasta que la consola muestre `Fin de la mision. Zonas registradas` y el listado de coordenadas.

## Conclusión

La parte que más ajustes necesitó fue conseguir que el dron reconociera una cara durante el tiempo que permanecía en la imagen. Al principio, corregir la trayectoria permitió llegar hasta las personas, pero algunas caras seguían pasando por la cámara sin que apareciera ningún recuadro.

El cambio que mejor se aprecia en la última prueba es la detección de la cara girada. Al seleccionar primero las regiones por color y probar distintas orientaciones, el programa consiguió marcarla y registrar una tercera zona antes de regresar. La siguiente mejora sería utilizar la posición de la cara dentro de la imagen y la geometría de la cámara para estimar con más precisión dónde se encuentra cada persona.

## Referencias

- [Robotics Academy · Rescue People](https://jderobot.github.io/RoboticsAcademy/exercises/Drones/rescue_people). Objetivo de la práctica, funciones de control del dron y acceso a las cámaras.
- [OpenCV · Face Detection using Haar Cascades](https://docs.opencv.org/4.5.5/d2/d99/tutorial_js_face_detection.html). Funcionamiento del clasificador en cascada y parámetros de detección.
