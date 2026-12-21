import subprocess
import os
import re


def _decode_7z_output(data: bytes) -> str:
    """Decodifica la salida de 7z.

    7-Zip escribe la consola en la pagina OEM del sistema (ej. cp850),
    no en UTF-8. Se intenta UTF-8 primero y se cae a la OEM de Windows.
    """
    try:
        return data.decode('utf-8').replace('\r\n', '\n')
    except UnicodeDecodeError:
        pass
    if os.name == 'nt':
        try:
            import ctypes
            cp = ctypes.windll.kernel32.GetOEMCP()
            return data.decode(f'cp{cp}', errors='replace').replace('\r\n', '\n')
        except Exception:
            pass
    return data.decode('mbcs', errors='replace').replace('\r\n', '\n')


class SevenZipWrapper:
    def __init__(self, executable_path=None):
        if executable_path:
            self.exe = executable_path
        else:
            # Rutas comunes de 7-Zip en Windows
            self.exe = r"C:\Program Files\7-Zip\7z.exe"
            if not os.path.exists(self.exe):
                self.exe = "7z" # Intentar por PATH

    def list_contents(self, archive_path):
        """
        Ejecuta '7z l -slt' para obtener el listado técnico del contenido.
        Retorna una lista de diccionarios con metadatos de cada archivo.
        """
        try:
            result = subprocess.run(
                [self.exe, "l", "-slt", "-sccUTF-8", archive_path],
                capture_output=True
            )

            if result.returncode != 0:
                print(f"Error al leer {archive_path}: {_decode_7z_output(result.stderr)}")
                return []

            return self._parse_slt_output(_decode_7z_output(result.stdout))
        except Exception as e:
            print(f"Error ejecutando 7z: {e}")
            return []

    def _parse_slt_output(self, output):
        items = []
        # Separamos por bloques (doble salto de línea suele separar archivos en -slt)
        blocks = output.split('\n\n')
        
        for block in blocks:
            # Solo procesamos bloques que contienen 'Path ='
            if 'Path =' not in block:
                continue
            # El primer bloque describe el archivo comprimido en si
            # (Path + Type + Physical Size), no es un item del contenido
            if 'Physical Size =' in block:
                continue
                
            item = {
                'Path': '',
                'Size': 0,
                'Modified': '',
                'Folder': False,
                'Extension': ''
            }
            
            lines = block.split('\n')
            for line in lines:
                if line.startswith('Path = '):
                    item['Path'] = line.split(' = ', 1)[1]
                    item['Extension'] = os.path.splitext(item['Path'])[1].lower().replace('.', '')
                elif line.startswith('Size = '):
                    val = line.split(' = ', 1)[1]
                    item['Size'] = int(val) if val.isdigit() else 0
                elif line.startswith('Modified = '):
                    item['Modified'] = line.split(' = ', 1)[1]
                elif line.startswith('Attributes = '):
                    attrs = line.split(' = ', 1)[1]
                    if 'D' in attrs: # Directorio
                        item['Folder'] = True
            
            # Evitar el bloque de cabecera que representa al propio archivo comprimido
            # (7z suele incluir la info del archive padre al principio)
            if item['Path']:
                items.append(item)
                
        return items
