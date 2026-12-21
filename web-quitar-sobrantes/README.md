# Web - Quitar sobrantes

![Web - Quitar sobrantes](screenshot.png)

App en Python (tkinter) para limpiar paginas web locales: quita todo el JavaScript, elimina los elementos indicados en `removal_rules.json` y borra el parametro `tppabs` de los enlaces. Genera una copia limpia en una carpeta de salida sin tocar la original.

## Que hace

- Quita todas las etiquetas `<script>` (externas e inline) y todas las etiquetas `<meta>`.
- Quita atributos de evento JavaScript (`onclick`, `onload`, `onerror`, etc.).
- Quita URLs `javascript:` / `vbscript:` en atributos (`href`, `src`, `action`, etc.).
- Elimina los elementos que coinciden con los **selectores CSS** de `removal_rules.json` (`categories.*.selectors` y `global_attributes.selectors`).
- Elimina pequenos bloques de texto que contengan las **keywords** de `text_based_removal` (de forma conservadora para no borrar la pagina entera).
- Quita el parametro `tppabs` de las URLs en atributos (`href`, `src`, `action`, `formaction`, `poster`, `data`, `cite`, etc.) y el atributo `tppabs="..."` de cualquier etiqueta (con variantes `tppabs[...]`).
- Copia a la salida todos los archivos; los HTML/HTM/XHTML/SDHTML se procesan y se regeneran siempre. Los `*.js` **no se copian**. El resto de archivos se copia tal cual, pero **si ya existe en destino no se vuelve a copiar** (se omite).
- La casilla **"Conservar páginas previas"** hace que los HTML que ya existan en la salida **no se regeneren** (se conserva la versión anterior); se recuerda entre sesiones.
- La casilla **"Omitir archivos sin extensión"** hace que los archivos sin extensión (p. ej. `LICENSE`, `.htaccess`) no se copien; se recuerda entre sesiones.

## Requisitos

- Python 3.10+ (probado con 3.13).
- Dependencias: `beautifulsoup4`, `tkinterdnd2` (DnD), `lxml` + `cssselect` (aceleran la eliminacion por selectores CSS; si faltan se usa BeautifulSoup, mas lento). Instalar con `instalar-dependencias.bat` o `pip install -r requirements.txt`.

## Uso

1. Ejecuta `web_quitar_sobrantes.exe` (o `web_quitar_sobrantes.py` con Python).
2. Indica la **carpeta de entrada** (la web a limpiar) y la **carpeta de salida**.
   - Puedes arrastrar carpetas a los cuadros o usar **Examinar**.
   - Entrada y salida deben ser carpetas distintas y no anidadas.
3. Pulsa **Iniciar**. Usa **Pausar/Reanudar** y **Parar** segun necesites.
4. La barra y el registro muestran el progreso; al terminar veras el resumen (HTML limpiados, copiados, scripts/selectores/textos/tppabs eliminados y errores).

## Notas

- `removal_rules.json` debe estar junto a la app (`web_quitar_sobrantes.py` / `.exe`).
- Los ajustes (carpetas de entrada/salida y tamaño/posición de la ventana) se guardan en `settings.json`, junto a la app.
- El archivo de log `web_quitar_sobrantes.log` registra los pasos importantes con fecha y hora: inicio, reglas cargadas, cada archivo procesado/copiado/omitido y el resumen final (se reinicia en cada apertura).
- Se conserva la codificacion original cuando es posible; si no, se escribe en UTF-8 y se ajusta el `<meta charset>`.
- La limpieza de `text_based_removal` es deliberadamente conservadora: solo actua sobre bloques pequenos que contienen las palabras clave, para evitar eliminar contenido principal.
