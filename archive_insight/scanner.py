import os
import zipfile
from database import ArchiveDB
from sevenzip import SevenZipWrapper
from datetime import datetime

class ArchiveScanner:
    # Extensiones que 7-Zip maneja comúnmente como archivos contenedores
    COMPRESSED_EXTS = {'.zip', '.7z', '.rar', '.tar', '.gz', '.bz2', '.iso'}

    def __init__(self, db: ArchiveDB, sz: SevenZipWrapper, log=None):
        self.db = db
        self.sz = sz
        self.log = log or print

    def scan_directory(self, path, progress=None, extensions=None):
        if not os.path.isdir(path):
            self.log(f"La ruta {path} no es un directorio válido.")
            return

        exts = {e.lower() for e in extensions} if extensions else self.COMPRESSED_EXTS

        archives = []
        for root, dirs, files in os.walk(path):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in exts:
                    archives.append(os.path.join(root, file))

        total = len(archives)
        for index, full_path in enumerate(archives, 1):
            if progress:
                progress(index, total)
            try:
                self._process_archive(full_path)
            except Exception as exc:
                self.log(f"  -> Error procesando {full_path}: {exc}")

    def _process_archive(self, archive_path):
        self.log(f"Escaneando: {archive_path}")
        stats = os.stat(archive_path)
        modified_date = datetime.fromtimestamp(stats.st_mtime).isoformat()
        size = stats.st_size
        filename = os.path.basename(archive_path)

        # Si ya esta indexado con el mismo tamano y fecha, no hace falta releerlo
        existing = self.db.get_archive(archive_path)
        if existing and existing[1] == size and existing[2] == modified_date:
            self.log("  -> Sin cambios, omitido.")
            return

        # 1. Registrar el archivo comprimido en la DB
        archive_id = self.db.register_archive(archive_path, filename, size, modified_date)
        
        # 2. Limpiar contenido previo para evitar duplicados en re-escaneos
        self.db.clear_archive_contents(archive_id)

        # 3. Leer contenido interno con 7-Zip
        contents = self.sz.list_contents(archive_path)
        if not contents:
            contents = self._list_with_zipfile(archive_path)

        # 4. Guardar cada ítem interno
        for item in contents:
            self.db.add_archive_item(
                archive_id=archive_id,
                internal_path=os.path.dirname(item['Path']),
                name=os.path.basename(item['Path']),
                extension=item['Extension'],
                size=item['Size'],
                modified_date=item['Modified'],
                is_directory=item['Folder']
            )
        self.log(f"  -> Completado: {len(contents)} elementos encontrados.")

    def _list_with_zipfile(self, archive_path):
        """Fallback para .zip cuando 7z no puede leer el archivo.

        Python zipfile acepta muchos zips que 7-Zip rechaza y maneja
        Unicode (UTF-8/CP437) sin perdida.
        """
        if os.path.splitext(archive_path)[1].lower() != '.zip':
            return []
        try:
            items = []
            with zipfile.ZipFile(archive_path) as zf:
                for info in zf.infolist():
                    path = info.filename.replace('/', '\\')
                    y, m, d, hh, mm, ss = info.date_time
                    items.append({
                        'Path': path,
                        'Size': info.file_size,
                        'Modified': f'{y:04d}-{m:02d}-{d:02d} {hh:02d}:{mm:02d}:{ss:02d}',
                        'Folder': info.is_dir(),
                        'Extension': os.path.splitext(path)[1].lower().replace('.', ''),
                    })
            self.log(f"  -> 7z fallo; zipfile recupero {len(items)} elementos.")
            return items
        except Exception as exc:
            self.log(f"  -> zipfile tampoco pudo leer {archive_path}: {exc}")
            return []
