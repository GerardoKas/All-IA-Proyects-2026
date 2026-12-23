# Lector CSV

Visor de archivos CSV con interfaz tkinter. Lee CSV con separadores `;`, `,`, tabulador o `|`, detecta codificación UTF-8/Latin-1 y muestra tabla ordenable con totales de importes.

![Lector CSV](screenshot.png)

## Requisitos

Solo biblioteca estándar de Python (`tkinter` incluido).

## Instalación

```bat
instalar-dependencias.bat
```

## Uso

- Ejecutable: `LectorCSV.exe`
- Script: `python lector_csv.py`

1. Selecciona un `.csv` con **Buscar...** o escribe la ruta.
2. Pulsa **Leer CSV**.
3. Haz clic en las cabeceras para ordenar columnas.

## Archivos

| Archivo | Descripción |
|---|---|
| `lector_csv.py` | Aplicación GUI |
| `LectorCSV.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicación |
| `requirements.txt` | Sin dependencias externas |
