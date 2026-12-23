| Archivo | Rol | Quién lo usa |
|---|---|---|
| `database.py` | SQLite (`archives.db`) | GUI (`archive_insight.py`), Buscador (`buscar.py`) |
| `scanner.py` | Escaneo/indexado con 7-Zip | `archive_insight.py` |
| `sevenzip.py` | Wrapper de `7z.exe` (listado con `-sccUTF-8`, extracción) | `scanner.py` y `buscar.py` |
| `archive_insight.py` | GUI principal (escanear + buscar) | `ejecutar.bat` opción 1, `python archive_insight.py` |
| `buscar.py` | Buscador dedicado | `ejecutar.bat` opción 2, `python buscar.py` |
