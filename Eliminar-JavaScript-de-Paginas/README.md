# Py-Eliminar-JavaScript-de-Paginas

Herramienta sencilla en Python (CLI) para eliminar el JavaScript de archivos HTML, mas un `.bat` que busca automaticamente todos los `.html`/`.htm` de una carpeta y los pasa al script.

## Que elimina

- Etiquetas `<script>...</script>` (inline y con `src` externo)
- Etiquetas `<script ... />` autocerradas
- Atributos de eventos inline: `onclick`, `onload`, `onmouseover`, etc.
- URLs `javascript:` en `href`/`src` (se reemplazan por `#`)

## Archivos

| Archivo | Descripcion |
|---|---|
| `remove_js.py` | Script CLI principal |
| `limpiar_web.bat` | Busca `.html`/`.htm` recursivamente y los limpia en el sitio |
| `dependencies-installer.bat` | Instala dependencias con pip |
| `requirements.txt` | Dependencias (ninguna: solo usa la libreria estandar) |

## Uso

### Opcion 1: Script Python directo

```bash
# Crear archivo.sin-js.html junto al original
python remove_js.py pagina.html

# Sobrescribir el archivo original
python remove_js.py --in-place pagina.html

# Procesar una carpeta completa (recursivo)
python remove_js.py --in-place --recursivo ./mi_sitio

# Multiples archivos
python remove_js.py --in-place a.html b.htm c.html
```

### Opcion 2: Archivo batch (doble clic)

Ejecuta `limpiar_web.bat`. Acepta un directorio opcional como parametro:

```bat
limpiar_web.bat                      REM procesa la carpeta del .bat
limpiar_web.bat "C:\ruta\mi_sitio"   REM procesa el directorio indicado
```

Busca todos los `.html`/`.htm` dentro del directorio (incluyendo subcarpetas) y los modifica directamente en el sitio.

> **Nota:** el `.bat` modifica los archivos originales. Haz una copia de seguridad antes de usarlo si lo necesitas.

## Instalacion de dependencias

El script no necesita librerias externas. Aun asi, puedes ejecutar `dependencies-installer.bat` (o `pip install -r requirements.txt`) para dejar el entorno listo.
