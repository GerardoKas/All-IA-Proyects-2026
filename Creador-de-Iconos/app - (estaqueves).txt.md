Esta aplicación es un **editor y generador de iconos web** creado en Python utilizando el framework **Flask** y la librería de procesamiento de imágenes **Pillow (PIL)**.

Su función principal es permitir al usuario subir una imagen y personalizarla para exportarla como un icono listo para usar en aplicaciones o sitios web.

Sus características principales son:

* **Subida de imágenes (`/api/upload`):** Permite cargar una imagen cualquiera, la convierte a formato RGBA (con soporte de transparencia) y la guarda temporalmente para trabajar con ella.


* **Personalización y edición (`render_icon`):** Permite ajustar varios parámetros visuales sobre el lienzo del icono:
* **Tamaño (`size`):** Redimensiona el icono entre 16x16 y 1024x1024 píxeles.


* **Relleno/Margen (`padding`):** Añade un margen interno alrededor de la imagen (hasta un 45% del tamaño del lienzo).


* **Color de fondo (`bg`):** Permite elegir un color de fondo en formato hexadecimal o dejarlo transparente.


* **Bordes redondeados (`radius`):** Redondea las esquinas del icono (desde 0% hasta 50%, lo que lo convierte en un círculo completo).


* **Zoom y posición (`zoom`, `offset_x`, `offset_y`):** Permite acercar/alejar la imagen original y desplazarla horizontal o verticalmente para encuadrarla bien.




* **Vista previa en tiempo real (`/api/preview`):** Genera y devuelve una imagen PNG al vuelo con los ajustes actuales para que la interfaz web (`index.html`) pueda mostrar los cambios al instante.


* **Exportación (`/api/export`):** Permite descargar el resultado final en dos formatos:


* **PNG:** En el tamaño exacto elegido por el usuario (por ejemplo, `icon-256x256.png`).


* **ICO:** Genera un archivo `icon.ico` multiresolución (incluyendo tamaños estándar de 16x16, 24x24, 32x32, 48x48, 64x64, 128x128 y 256x256 píxeles), ideal para *favicons* de páginas web o iconos de programas en Windows.