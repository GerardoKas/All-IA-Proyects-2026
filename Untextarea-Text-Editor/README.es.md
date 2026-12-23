# UnTextArea - Python Text Editor

Un editor de texto simple convertido de Java Swing a Python Tkinter con funcionalidades adicionales.

## Características

- **Operaciones de archivo**: Nuevo, Abrir, Guardar
- **Edición**: Deshacer/Rehacer, Copiar/Pegar, Seleccionar Todo
- **Búsqueda**: Buscar y reemplazar texto
- **Temas**: Modo claro y oscuro
- **Zoom**: Aumentar/disminuir tamaño de fuente
- **Ejecución de comandos**: Ejecutar comandos CMD con salida en el editor
- **Historial de comandos**: Guarda comandos ejecutados en `command_history.json`
- **Arrastrar y soltar archivos**: Inserta archivos desde el explorador (requiere tkinterdnd2)

## Instalación

### Requisitos
- Python 3.7 o superior
- tkinter (generalmente incluido con Python)

### Dependencias opcionales para drag and drop
```bash
pip install tkinterdnd2
```

O instalar todas las dependencias:
```bash
pip install -r requirements.txt
```

## Uso

### Ejecutar la aplicación
```bash
python untextarea.py
```

### Abrir archivo específico
```bash
python untextarea.py archivo.txt
```

## Funcionalidades de Arrastrar y Soltar

Cuando arrastras archivos desde el explorador al área de texto, aparecerá un diálogo con opciones:

- **SÍ**: Añade solo el enlace/ruta del archivo
- **NO**: Añade el contenido completo del archivo
- **CANCELAR**: No hace nada

## Atajos de Teclado

- `Ctrl+Shift+N`: Nuevo archivo
- `Ctrl+A`: Abrir archivo
- `Ctrl+G`: Guardar archivo
- `Ctrl+Z`: Deshacer
- `Ctrl+Y`: Rehacer
- `Ctrl+C`: Copiar
- `Ctrl+V`: Pegar
- `Ctrl+E`: Seleccionar Todo
- `Ctrl+F`: Buscar
- `Ctrl+H`: Reemplazar
- `F3`: Buscar selección
- `Ctrl+Plus`: Zoom +
- `Ctrl+Minus`: Zoom -

## Archivos de Configuración

- `command_history.json`: Historial de comandos ejecutados
- `requirements.txt`: Dependencias del proyecto

## Notas

- La ventana siempre permanece en primer plano (como la versión original)
- El historial de comandos mantiene los últimos 50 comandos
- Los temas se aplican instantáneamente sin reiniciar
- Compatible con Windows, Linux y macOS
