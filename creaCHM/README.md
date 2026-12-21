# creaCHM

Genera archivos de ayuda **CHM** (HTML Help) a partir de una carpeta con documentos HTML e imágenes, usando HTML Help Workshop (`hhc.exe`).

![creaCHM](screenshot.png)

## Características

- Interfaz gráfica (tkinter) y modo línea de comandos.
- Árbol jerárquico en el índice (TOC) según la estructura de carpetas; las carpetas se muestran con su nombre y no son enlazables (evita que `hhc` duplique el nombre del primer archivo hijo).
- Selección de archivos HTML a incluir/excluir con listas.
- Índice alfabético (`.hhk`), tema inicial configurable e idioma (`Language=` en el `.hhp`).
- Opciones: sin títulos (usar nombre de archivo), verbose, solo proyecto, eliminar enlaces `<a>` y/o JavaScript, y quitar atributos `target` de los enlaces (`target="_blank"` no funciona en el visor CHM; activo por defecto, desactivable con `--conservar-target`).
- Sanitización opcional: copia el sitio a una carpeta de staging (`_creachm_build`) y limpia enlaces/scripts antes de compilar.
- Escape correcto de XML/INI en títulos y rutas; detección de charset (`charset=` del HTML) para no corromper acentos.
- Validación de rutas UNC (entrada y salida), aviso de nombres no representables en CP1252 y código de retorno real de `hhc.exe` (devuelve 1 en éxito).
- Drag & drop de carpetas/archivos HTML (requiere `tkinterdnd2`; sin él la app funciona igual) y menú contextual en las listas.
- Tamaño y posición configurables de la ventana del visor CHM (por defecto 640×480 en la esquina superior izquierda), guardados en `config.json`.
- `config.json` y `creachm.log` se guardan en la carpeta de la aplicación.

## Requisitos

- Python 3.x (tkinter incluido).
- HTML Help Workshop (`hhc.exe`) para compilar; sin él solo se genera el proyecto `.hhp/.hhc/.hhk`.
- `tkinterdnd2` (opcional) para drag & drop: ver `instalar-dependencias.bat`.

## Instalación de dependencias

Ejecutar `instalar-dependencias.bat` o:

```
pip install -r requirements.txt
```

## Uso

### Ejecutable

Doble clic en `creaCHM.exe`. El launcher extrae `creachm.py` a `%TEMP%\creaCHM`, busca `pythonw.exe`/`python.exe` en el PATH y ejecuta la GUI. `config.json` y `creachm.log` se guardan junto al EXE (variable `CREACHM_APP_DIR`). El icono de la app es `creaCHM.ico` (se embebe con `/win32icon` al compilar).

### Interfaz gráfica

```
python creachm.py
```

1. Pulse **Cargar** tras elegir la carpeta HTML (o arrastre la carpeta a la ventana).
2. Mueva archivos entre **Incluidos** y **Excluidos** si lo desea (clic derecho para más opciones).
3. Elija la salida `.chm`, título, idioma, tema inicial y tamaño/posición de la ventana del visor (Ancho, Alto, X, Y).
4. Pulse **Generar CHM**. **Detener** cancela la operación.

### Línea de comandos

```
python creachm.py CARPETA -o SALIDA.chm [opciones]
```

Opciones:

| Opción | Descripción |
|---|---|
| `--language` | Código de idioma, p. ej. `0x0C0A` (Español) |
| `--title` | Título del archivo de ayuda |
| `--solo-proyecto` | Solo generar `.hhp/.hhc/.hhk`, sin compilar |
| `--sin-titulos` | Usar nombre de archivo en vez de `<title>` |
| `--limite N` | Procesar solo los N primeros HTML |
| `--verbose` | Mostrar progreso |
| `--gui` | Abrir la interfaz gráfica |
| `--eliminar-links` | Quitar etiquetas `<a>` dejando el texto |
| `--eliminar-js` | Quitar `<script>` y manejadores de eventos |
| `--conservar-target` | No quitar `target="_blank"` de los enlaces (no funciona en CHM) |
| `--window-width N` | Ancho de la ventana del visor (defecto 640) |
| `--window-height N` | Alto de la ventana del visor (defecto 480) |
| `--window-x N` | Posición X de la ventana (defecto 0) |
| `--window-y N` | Posición Y de la ventana (defecto 0) |

## Archivos generados

- `project.hhp`, `project.hhc`, `project.hhk`: proyecto HTML Help (en la carpeta de entrada o en `_creachm_build` si se sanitiza).
- `config.json`: ajustes de la GUI (rutas, título, idioma, opciones, archivos incluidos/excluidos, tema inicial y geometría de la ventana del visor `win_width`/`win_height`/`win_x`/`win_y`).
- `creachm.log`: registro de inicio, acciones clave y errores (se reinicia en cada ejecución).

## Notas

- Los archivos `project.hhp/.hhc/.hhk` y la carpeta `_creachm_build` se excluyen automáticamente del contenido del CHM y se envían a la Papelera tras una compilación correcta (en modo *Solo proyecto* se conservan porque son el resultado).
- La Papelera de reciclaje se usa al limpiar archivos generados; nunca se borran datos del usuario de forma permanente.
- Los nombres de archivo/títulos con caracteres fuera de CP1252 generan un aviso: el compilador HTML Help es ANSI.
