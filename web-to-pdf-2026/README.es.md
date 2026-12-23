# Web to PDF Converter Pro 2026

![Web to PDF Converter Pro 2026](screenshot.png)

Una potente aplicación con interfaz gráfica (GUI) para convertir sitios web completos o archivos HTML locales en documentos PDF interactivos, con soporte para navegación recursiva, enlaces internos, marcadores anidados y limpieza avanzada de contenido.

## Características Principales

- 🌑 **Modo Oscuro**: Interfaz moderna y profesional (Dark Mode).
- 🔄 **Descarga Recursiva**: Rastrea sitios web completos o carpetas locales siguiendo enlaces.
- 📂 **Detección de carpeta**: Si indicas una carpeta, busca y usa automáticamente el archivo principal (`index.html`, `default.htm`, `home.html`, etc.). Si no hay ninguno, muestra una alerta.
- 🔗 **Enlaces Inteligentes**: Los enlaces entre páginas locales se convierten automáticamente en saltos internos dentro del PDF.
- 📑 **Marcadores Automáticos**: Genera un índice (bookmarks) basado en la estructura de encabezados (H1-H6).
- 🧹 **Limpieza Automática**: Opción para ocultar menús, cabeceras y pies de página repetitivos para un PDF más limpio.
- ⚡ **Eliminación de JavaScript**: Opción para eliminar todo el código JavaScript antes de la conversión.
- 📝 **Reglas Personalizadas**: Sistema avanzado de eliminación de elementos mediante archivo JSON configurable.
- 💻 **Soporte Local**: Manejo robusto de rutas de Windows, espacios, tildes, `%`, `#`, `&`, paréntesis y otros caracteres especiales (codificación URI correcta).
- ✍️ **Confirmación de sobrescritura**: Si el PDF destino ya existe, pide confirmación antes de reemplazarlo.
- 🗑️ **Omitir páginas vacías**: Detecta y salta páginas que solo contienen menús/banners sin contenido real (pocos párrafos, encabezados, imágenes o tablas). Sus enlaces se siguen rastreando.
- 💾 **Persistencia**: Recuerda tus últimas configuraciones entre ejecuciones.
- 📦 **Ejecutable Standalone**: Versión portable sin necesidad de instalar dependencias (usa el Python del sistema).

## Requisitos del Sistema

- Python 3.8+ (en el PATH)
- [Playwright](https://playwright.dev/python/docs/intro) (Motor de renderizado)
- [PySide6](https://doc.qt.io/qtforpython-6/) (Interfaz gráfica)
- [pypdf](https://pypdf.readthedocs.io/en/stable/) (Manipulación de PDF)

## Instalación

### Opción 1: Ejecutable (Recomendado)
1. Ejecuta `WebToPDF.exe` - no requiere instalación de dependencias de Python.
2. Copia también el archivo `removal_rules.json` si quieres usar reglas personalizadas.

### Opción 2: Desde Código Fuente
1. Clona o descarga este repositorio.
2. Instala las dependencias necesarias (también con `instalar-dependencias.bat`):
   ```bash
   pip install -r requirements.txt
   ```
3. Instala el navegador Chromium para Playwright:
   ```bash
   python -m playwright install chromium
   ```
4. Ejecuta la aplicación:
   ```bash
   python web_to_pdf.py
   ```

## Uso

1. Ejecuta la aplicación:
   - **Ejecutable**: Doble clic en `WebToPDF.exe`
   - **Código fuente**: `python web_to_pdf.py`
2. Introduce la **URL** del sitio, selecciona un **archivo HTML local**, o indica una **carpeta** (usará su archivo principal automáticamente).
3. Selecciona la **ruta de destino** para el PDF final.
4. Configura las opciones disponibles:
   - **Profundidad**: Niveles de rastreo (0 = una página, 1+ = subpáginas)
   - **Solo mismo dominio**: Limita el rastreo al dominio original
   - **Misma carpeta raíz**: Restringe el rastreo a la carpeta del archivo/URL inicial
   - **Marcadores anidados**: Genera índice automático basado en encabezados
   - **Limpiar menús/headers**: Oculta elementos repetitivos
   - **Quitar JavaScript**: Elimina todo el código JavaScript
   - **Usar reglas personalizadas**: Aplica reglas desde `removal_rules.json`
   - **Omitir páginas vacías**: Salta páginas sin contenido útil (activada por defecto)
5. Haz clic en **INICIAR DESCARGA COMPLETA**.

## Configuración Avanzada

### Reglas Personalizadas (removal_rules.json)

El archivo `removal_rules.json` permite configurar elementos específicos a eliminar durante la conversión:

```json
{
  "categories": {
    "navigation": {
      "description": "Elementos de navegación y menús",
      "selectors": ["nav", ".navbar", ".menu", ".sidebar"]
    },
    "advertisements": {
      "description": "Publicidad y banners promocionales",
      "selectors": [".ad", ".banner", ".sponsored"]
    }
  },
  "text_based_removal": {
    "keywords": ["advertisement", "subscribe", "follow us"]
  }
}
```

**Categorías disponibles:**
- `navigation`: Menús y navegación
- `headers_footers`: Cabeceras y pies de página
- `advertisements`: Publicidad
- `social_media`: Widgets de redes sociales
- `overlays_popups`: Ventanas modales
- `side_content`: Contenido lateral
- `forms_interactive`: Formularios
- `custom_selectors`: Selectores personalizados

### Personalización

Para añadir tus propios selectores:
1. Edita `removal_rules.json`
2. Añade tus selectores a las categorías existentes
3. O crea nuevas categorías según necesites
4. Activa "Usar reglas personalizadas" en la interfaz

## Tecnologías Utilizadas

- **Python**: Lenguaje principal.
- **PySide6**: Framework para la interfaz gráfica.
- **Playwright**: Para el renderizado exacto de las páginas web a PDF.
- **pypdf**: Para la fusión de documentos y la corrección de enlaces internos.
- **csc.exe**: Compilación del ejecutable standalone (launcher C# con el script embebido).

## Archivos del Proyecto

- `web_to_pdf.py`: Aplicación principal
- `WebToPDF.exe`: Ejecutable standalone (generado con `csc.exe`)
- `WebToPDFLauncher.cs`: Launcher C# usado para compilar el exe
- `_patch_version.py`: Script para escribir los metadatos de versión del exe
- `requirements.txt`: Dependencias Python
- `removal_rules.json`: Configuración de reglas de eliminación
- `instalar-dependencias.bat`: Instalador automático de Python y dependencias
- `screenshot.png`: Captura de la aplicación en ejecución

---
*Desarrollado para GerardProjects - 2026*
