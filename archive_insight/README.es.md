# ArchiveInsight

Registro y busqueda en el contenido de archivos comprimidos (zip, 7z, rar, tar, gz, bz2, iso).

Indexa el contenido interno de los comprimidos en una base de datos SQLite (`archives.db`)
y permite buscar por nombre, extension, tamano, fechas y carpeta interna.

![ArchiveInsight](screenshot.png)

## Requisitos

- Python 3.8+ (con `tkinter`, incluido en el instalador oficial de Python para Windows)
- [7-Zip](https://www.7-zip.org/) instalado (necesario para escanear; la app busca `7z.exe`
  en `C:\Program Files\7-Zip\` o en el PATH)

Dependencias opcionales (la app funciona sin ellas):

- `tkinterdnd2` -> arrastrar y soltar carpetas en la GUI

Para instalarlas: `pip install -r requirements.txt` o ejecutar `instalar-dependencias.bat`.

## Uso

### Interfaz grafica

```
python archive_insight.py
```

o desde `ejecutar.bat` -> opcion 1.

- Pestaña **Escanear**: selecciona una carpeta (boton Examinar o arrastrala a la ventana),
  elige los tipos de comprimido a indexar (zip, 7z, rar, iso, tar, gz, bz2) y pulsa
  Escanear para indexar sus contenidos en `archives.db`.
- Pestaña **Buscar**: filtra por nombre, extension, carpeta interna, tamano (bytes)
  y rango de fechas.
- Menu contextual en resultados: abrir la carpeta del comprimido, copiar ruta/nombre.
- Los errores se registran en `archive_insight.log` (se resetea en cada apertura).
- Los parametros (carpeta de escaneo y filtros de busqueda) se guardan en
  `archive_insight_config.json` y se restauran al abrir la app.

### Buscador grafico dedicado

```
python buscar.py
```

o desde `ejecutar.bat` -> opcion 2.

![Buscador](screenshot-buscar.png)

- Todos los filtros, con tamanos en Bytes/KB/MB/GB y limite de resultados.
- Resultados ordenables pulsando las cabeceras de la tabla.
- Exportar resultados a CSV, abrir el comprimido o su carpeta, copiar rutas.
- Extraer el comprimido completo o solo el elemento seleccionado (via 7-Zip).
- Arrastra un archivo o carpeta a la ventana para filtrar por su nombre.
- Los errores se registran en `buscar.log` (se resetea en cada apertura).
- Comparte `archive_insight_config.json` con la GUI principal (seccion propia).

### Menu interactivo

Doble clic en `ejecutar.bat` abre un menu con las dos interfaces grafica.

## Notas

- Re-escanear una carpeta actualiza el registro sin duplicar resultados.
- Los comprimidos con contraseña no se pueden leer (7-Zip devuelve error y se registra).
