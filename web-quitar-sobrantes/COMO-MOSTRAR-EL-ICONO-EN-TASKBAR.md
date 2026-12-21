# Cómo se hizo que el icono de la app se viera en la barra de tareas

## El problema

La app es una GUI de **tkinter** que se ejecuta con `pythonw.exe`. Aunque el
`.ico` ya estaba puesto en el EXE y `iconbitmap()` funcionaba, en la **barra de
tareas** aparecía el icono de Python en lugar del de la app.

## Por qué pasaba

Son **tres cosas independientes**, y hay que cubrir las tres:

1. **El icono del archivo `.exe`** se define al compilar con `/win32icon:...`.
   Eso solo cambia el icono del archivo en el **Explorador**, **no** el de la
   ventana en ejecución.

2. **El icono de la ventana** lo pone tkinter con `root.iconbitmap(...)`
   (afecta a la barra de título y al icono "grande" de la ventana).

3. **Windows agrupa el botón de la barra de tareas por el `AppUserModelID` del
   proceso.** Como el proceso real es `pythonw.exe`, su ID es el de Python, y la
   barra de tareas acababa mostrando el **icono de Python**.

La clave estaba en el punto 3.

## La solución

Fijar un **AppUserModelID propio** para el proceso, **antes** de crear la
ventana de Tk, y dejar que el icono de la ventana (punto 2) sea el que se use.

```python
def set_app_user_model_id():
    """Fija un AppUserModelID propio para que Windows muestre el icono de la app en la barra de tareas."""
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Gerardo.Castro.Mtz.WebQuitarSobrantes"
        )
    except Exception:
        logger.debug("No se pudo fijar el AppUserModelID", exc_info=True)
```

Y se llama **antes** de `tk.Tk()` / `TkinterDnD.Tk()`:

```python
def main():
    setup_logging()
    set_app_user_model_id()          # <-- antes de crear la ventana
    logger.info("Aplicacion iniciada (pid %s)", os.getpid())
    try:
        root = TkinterDnD.Tk() if HAS_DND else tk.Tk()
    except Exception:
        root = tk.Tk()
    App(root)
    root.mainloop()
```

El ID es un texto libre con formato tipo `Compania.Producto.Subproducto`; debe
ser **único** para la app. No hace falta registrar nada en Windows.

## El icono de la ventana (que ya estaba)

Esto ya existía y sigue siendo necesario, porque el AppUserModelID solo cambia
la *identidad*/agrupación del proceso; el icono que muestra sigue saliendo de la
ventana:

```python
def _set_window_icon(self):
    icon_path = os.path.join(APP_DIR, "web_quitar_sobrantes.ico")
    if os.path.isfile(icon_path):
        try:
            self.root.iconbitmap(icon_path)
        except Exception:
            logger.debug("No se pudo aplicar el icono de la ventana", exc_info=True)
```

El directorio `APP_DIR` apunta a la carpeta del EXE gracias a la variable de
entorno `WEB_QUITAR_SOBRANTES_DIR`, así que el `.ico` se encuentra aunque el
`.py` real se ejecute desde `%TEMP%`.

## Requisitos del `.ico`

Debe ser un icono Windows válido y **multi-tamaño** (por ejemplo
16, 24, 32, 48, 64, 128 y 256 px) para que se vea bien tanto en la barra de
título como en la barra de tareas. Comprobación rápida con PIL:

```python
from PIL import Image
im = Image.open("web_quitar_sobrantes.ico")
print(im.format, sorted(im.info.get("sizes", [])))
# ICO [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
```

## Resumen

| Capa | Qué hace | Cómo se resuelve |
| --- | --- | --- |
| Archivo `.exe` | Icono en el Explorador | `/win32icon:app.ico` al compilar |
| Ventana | Icono en la barra de título y grande | `root.iconbitmap("app.ico")` |
| Barra de tareas | Identidad/agrupación del botón | `SetCurrentProcessExplicitAppUserModelID("Tu.Id.Unico")` |

Con las **tres** capas puestas, el icono de la app se ve correctamente en la
barra de tareas. Para que el cambio surta efecto en el EXE hay que **recompilar**
(el `.py` va embebido).

## Nota: cerrar la app para recompilar

El proceso llamado `web_quitar_sobrantes` es **solo el lanzador** y no tiene
ventana; la ventana la abre `pythonw.exe`. Por eso `CloseMainWindow()` sobre el
lanzador no cierra nada. Para cerrar la app hay que actuar sobre el proceso de
Python:

```powershell
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*web_quitar_sobrantes_*' } |
    ForEach-Object { (Get-Process -Id $_.ProcessId).CloseMainWindow() }
```
