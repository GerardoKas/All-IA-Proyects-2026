# Windows Explorer Clone (Python)

Explorador de archivos estilo *Windows Explorer*, hecho en Python con **PyQt6**: pestañas, árbol de carpetas, vista de miniaturas, lista detallada, operaciones completas de archivos y **drag and drop completo** en todas las direcciones.

> Nota: en el primer arranque puede **descargar iconos desde Internet** y guardarlos localmente.

## Características

### Navegación
- **Árbol de carpetas** (panel izquierdo) con drag and drop completo
- **Vista de archivos** (panel derecho) con múltiples modos
- **Breadcrumb navigation** para navegación rápida
- Botones: **atrás**, **adelante**, **subir**, **home**.
- Doble clic: entra a carpetas / abre archivos con la app por defecto del sistema.

### Vistas Múltiples
- **ThumbnailView**: Vista de miniaturas con drag and drop completo
- **FileTreeWidget**: Vista de lista detallada con columnas ordenables
- **TreeWidget**: Árbol de carpetas expansible
- **Toggle rápido**: Cambia entre vista de lista y miniaturas

### Pestañas
- **Nueva pestaña**: `Ctrl+T`
- **Cerrar pestaña**: `Ctrl+W`
- Cada pestaña mantiene su propia navegación independiente
- Soporte para múltiples vistas simultáneas

### Operaciones de archivos
- **Copiar** `Ctrl+C`, **cortar** `Ctrl+X`, **pegar** `Ctrl+V`
- **Eliminar** `Supr`
- **Renombrar** `F2` con diálogo mejorado
- **Propiedades** desde menú contextual nativo de Windows
- **Manejo automático de conflictos** con `get_next_available_filename()`

### Drag and Drop Completo
- **Desde/hacia TreeWidget**: Arrastra archivos al árbol de carpetas
- **Desde/hacia ThumbnailView**: Drag completo en vista de miniaturas
- **Desde/hacia FileTreeWidget**: Drag en vista de lista
- **Hacia BreadcrumbWidget**: Arrastra archivos al breadcrumb
- **Drag externo**: Arrastra archivos desde Windows Explorer
- **Drag interno**: Arrastra entre carpetas dentro de la aplicación
- **Soporte multi-selección**: Arrastra múltiples archivos
- **Modificadores inteligentes**: Ctrl para copiar, sin modificar para mover
- **Resaltado visual**: Feedback durante operaciones de drag
- **Manejo de conflictos**: Renombrado automático de archivos duplicados

### UI Avanzada
- **Menú contextual nativo** de Windows (clic derecho completo)
- **Menú contextual de fondo** para espacios vacíos con opciones completas
- **Ordenamiento por columnas** (nombre, tamaño, tipo, fecha modificada)
- **Iconos nativos de Windows** usando Shell API
- **Thumbnails para imágenes** usando Windows Thumbnail API
- **Vista compacta** optimizada para maximizar espacio
- **Feedback visual** durante todas las operaciones

## Requisitos

- **Python 3.10+ recomendado** (debería funcionar en 3.8+, pero 3.10+ evita problemas comunes con dependencias).
- **PyQt6** para la interfaz gráfica moderna y nativa.
- Dependencias (no estándar) usadas por el proyecto:
  - `PyQt6` (interfaz gráfica)
  - `PyQt6-sip` (soporte para PyQt6)
  - `pillow` (carga y resize de iconos)

## Instalación (Windows)

Crear y activar un entorno virtual:

```bash
py -m venv .venv
.\.venv\Scripts\activate
```

Instalar dependencias:

```bash
python -m pip install -U pip
python -m pip install PyQt6 PyQt6-sip pillow
```

## Ejecución

```bash
python file_explorer_pyqt6.py
```

## Primer arranque (iconos)

La app intenta descargar iconos y guardarlos en una carpeta `icons/` junto a `file_explorer_pyqt6.py`.

- Si la carpeta **no existe**, créala manualmente:
  - `icons/` al lado de `file_explorer_pyqt6.py`
- Si tu PC no tiene Internet, los iconos pueden no descargarse y se usarán fallbacks.

## Uso del Drag and Drop

### Drag and Drop en Todas las Direcciones

#### Desde Vista de Miniaturas (ThumbnailView)
1. Selecciona archivos en vista de miniaturas
2. Arrastra hacia cualquier carpeta en el árbol de carpetas
3. Arrastra hacia el breadcrumb para navegar a esa carpeta
4. Arrastra hacia otra carpeta en la misma vista
5. Arrastra fuera de la aplicación para copiar al escritorio/Explorer

#### Desde Vista de Lista (FileTreeWidget)
1. Selecciona archivos en vista de lista detallada
2. Arrastra hacia carpetas en el árbol de carpetas
3. Arrastra hacia el breadcrumb
4. Arrastra hacia otras carpetas dentro de la misma vista
5. Arrastra hacia vista de miniaturas para cambiar de carpeta

#### Desde Árbol de Carpetas (TreeWidget)
1. Arrastra carpetas desde el árbol hacia otras vistas
2. Arrastra archivos desde otras vistas al árbol para moverlos
3. Arrastra archivos desde Windows Explorer al árbol

#### Hacia Breadcrumb (BreadcrumbWidget)
1. Arrastra archivos desde cualquier vista hacia el breadcrumb
2. Los archivos se moverán a la carpeta seleccionada en el breadcrumb
3. Funciona con arrastrar desde Windows Explorer

### Modificadores de Teclado
- **Sin modificar**: Mover archivos (por defecto)
- **Ctrl + Arrastrar**: Copiar archivos
- **Shift + Arrastrar**: Mover archivos (explícito)

### Tips Avanzados de Drag and Drop
- **Multi-selección**: Usa Ctrl+click o Shift+click antes de arrastrar
- **Carpetas completas**: Funciona arrastrando carpetas enteras
- **Conflictos automáticos**: `get_next_available_filename()` renombra archivos duplicados
- **Visual feedback**: Resaltado durante operaciones de arrastre
- **Cross-application**: Arrastra entre esta app y Windows Explorer
- **Drag cancelado**: Suelta fuera de zonas válidas para cancelar operación

## Menús Contextuales

### Menú Contextual de Archivos (Nativo Windows)
- **Integración completa con shell32.dll**: Menú nativo de Windows para archivos y carpetas
- **Operaciones estándar**: Abrir, copiar, cortar, pegar, eliminar, renombrar
- **Propiedades**: Acceso al diálogo de propiedades nativo de Windows
- **Aplicaciones de terceros**: Menús de software antivirus, compresión, etc.
- **Funciona en todos los widgets**: ThumbnailView, FileTreeWidget, TreeWidget

### Menú Contextual de Fondo (Background)
- **New Folder**: Crear nuevas carpetas con diálogo de nombre
- **Paste**: Pegar archivos desde el portapapeles del sistema
- **Refresh**: Actualizar la vista actual
- **Properties**: Propiedades del directorio actual
- **Personalize**: Acceso a personalización de Windows
- **New**: Submenú con opciones adicionales de creación
- **Disponible en espacios vacíos**: Clic derecho en áreas sin archivos

### Implementación Técnica
- **shell32.dll**: Integración directa con Windows Shell API
- **ctypes**: Llamadas a funciones nativas de Windows
- **COM Interfaces**: IContextMenu, IShellFolder
- **Manejo de errores robusto**: Fallbacks automáticos si falla el menú nativo
- **Multiplataforma**: Funciona en Windows y otros sistemas operativos

## Atajos de teclado

| Atajo | Función |
|------|---------|
| Ctrl+T | Nueva pestaña |
| Ctrl+W | Cerrar pestaña |
| Ctrl+C | Copiar |
| Ctrl+X | Cortar |
| Ctrl+V | Pegar |
| Ctrl+A | Seleccionar todo |
| Supr | Eliminar |
| F2 | Renombrar |
| F5 | Actualizar |
| Retroceso | Carpeta superior |
| Alt+<- | Atrás |
| Alt+-> | Adelante |

## Arquitectura y Componentes

### Clases Principales
- **DragDropMixin**: Mixin compartido para funcionalidad DND en todos los widgets
- **ThumbnailView**: Vista de miniaturas con DND completo
- **FileTreeWidget**: Vista de lista detallada con columnas ordenables
- **TreeWidget**: Árbol de carpetas expansible con DND
- **BreadcrumbWidget**: Navegación por breadcrumbs con drop support
- **IconProvider**: Proveedor de iconos nativos de Windows
- **FileExplorerWindow**: Ventana principal y coordinador

### Funcionalidades DND
- **get_next_available_filename()**: Manejo automático de conflictos de nombres
- **dragEnterEvent/dragMoveEvent/dropEvent**: Eventos DND completos
- **mousePressEvent/mouseMoveEvent**: Detección de inicio de drag
- **start_drag()**: Inicialización de operación de arrastre
- **Modificadores inteligentes**: Ctrl para copiar, sin modificar para mover

### Integración con Windows
- **Windows Shell API**: Iconos nativos y menú contextual completo
- **IShellItemImageFactory**: Thumbnails para imágenes
- **COM Interfaces**: IContextMenu, IShellFolder, IShellItemImageFactory
- **shell32.dll**: Integración directa para menús contextuales nativos
- **ctypes**: Llamadas a funciones nativas de Windows
- **Menú contextual de fondo**: Implementación específica para espacios vacíos
- **Recycle Bin API**: Integración con papelera de Windows
- **Multiplataforma**: Funciona en Windows y otros sistemas operativos

## Estructura del proyecto

```
.
|-- file_explorer_pyqt6.py    # Aplicación principal (PyQt6) - 2500+ líneas
|-- requirements.txt
|-- README.md
|-- readme.html
`-- icons/                   # Iconos descargados automáticamente
```

## Troubleshooting

### Error al descargar iconos (timeout / SSL / sin Internet)
- La UI debería seguir funcionando; si quieres evitarlo, ejecuta con Internet o deja la carpeta `icons/` con iconos descargados previamente.

### Error: `ModuleNotFoundError: PyQt6`
- Instala PyQt6:

```bash
python -m pip install PyQt6 PyQt6-sip
```

### En Linux: problemas con PyQt6
- Asegúrate de tener las dependencias del sistema instaladas:

```bash
# Ubuntu/Debian
sudo apt-get install python3-pyqt6 python3-pyqt6.qtwidgets

# O instala desde pip
pip install PyQt6
```

## Licencia

MIT.
