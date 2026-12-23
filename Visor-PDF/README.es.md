# Visor PDF

![Visor PDF](screenshot.png)

Visor de PDF ligero y rapido. Renderiza **solo la pagina visible** bajo demanda (PyMuPDF + Pillow): los documentos grandes no se cargan en memoria, solo el PDF (lazy) y la pagina actual en pixmap.

## Caracteristicas

- Navegacion: botones primero/anterior/siguiente/ultimo, entrada de numero de pagina, flechas del teclado, PageUp/PageDown, Inicio/Fin.
- Zoom: `Ctrl` + `+`/`-`, `Ctrl` + rueda del raton, botones "Ancho" (ajustar al ancho) y "Pagina" (pagina entera) y `Ctrl+0`.
- Bookmarks: panel lateral con el indice del documento (TOC); clic para saltar a la pagina.
- Menu Archivo con **Archivos recientes** (ultimos 10 PDFs, guardados en config.json).
- Drag and drop: suelta un `.pdf` en la ventana para abrirlo.
- Barra de estado con la pagina actual y el porcentaje de zoom.
- Menú contextual (copiar/pegar) en el campo de pagina.

## Requisitos

- Python 3.9+
- `pymupdf`, `Pillow` y `tkinterdnd2` (opcional, para drag and drop)

## Instalacion

Ejecuta **instalar-visor-pdf.bat** (instala Python si falta y las dependencias con pip).

## Uso

- `VisorPDF.exe`
- o `python visor_pdf.py [archivo.pdf]`

## Rendimiento

- Un solo pixmap en memoria (la pagina visible) + cache de 1 pagina para atras/adelante rapido.
- Paginas gigantes (>60 MP) no se cachean para no gastar RAM.
- El documento se abre con PyMuPDF en modo lazy: no se rasteriza nada hasta que se muestra.
