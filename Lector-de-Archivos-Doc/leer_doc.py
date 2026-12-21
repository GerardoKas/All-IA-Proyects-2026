"""
Lector de archivos .doc (formato binario antiguo de Microsoft Word).

Extrae el texto de un .doc y lo imprime o lo guarda en un .txt.

Uso:
    python leer_doc.py archivo.doc
    python leer_doc.py archivo.doc salida.txt

Requiere una de estas dos cosas instaladas:
    - Microsoft Word (usa COM automation via pywin32)
    - LibreOffice (convierte con soffice en modo headless)

Instala pywin32 con:  pip install pywin32
"""

import os
import shutil
import subprocess
import sys
import tempfile


def extraer_con_word(ruta_doc: str) -> str:
    """Extrae el texto usando Microsoft Word via COM (requiere Word instalado)."""
    try:
        import win32com.client
    except ImportError:
        raise RuntimeError(
            "Falta pywin32. Instálalo con: pip install pywin32"
        )

    word = win32com.client.Dispatch("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(
            os.path.abspath(ruta_doc),
            ReadOnly=True,
            AddToRecentFiles=False,
        )
        try:
            return doc.Content.Text
        finally:
            doc.Close(SaveChanges=0)
    finally:
        word.Quit()


def extraer_con_libreoffice(ruta_doc: str) -> str:
    """Extrae el texto convirtiendo el .doc a .txt con LibreOffice headless."""
    soffice = shutil.which("soffice") or shutil.which("soffice.exe")
    if not soffice:
        # Buscar en rutas típicas de instalación en Windows
        candidatos = [
            r"C:\Program Files\LibreOffice\program\soffice.exe",
            r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        ]
        soffice = next((c for c in candidatos if os.path.exists(c)), None)
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) no está instalado ni en el PATH")

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to", "txt:Text",
                "--outdir", tmp,
                os.path.abspath(ruta_doc),
            ],
            check=True,
            capture_output=True,
        )
        base = os.path.splitext(os.path.basename(ruta_doc))[0]
        txt_path = os.path.join(tmp, base + ".txt")
        with open(txt_path, "r", encoding="utf-8") as f:
            return f.read()


def extraer_texto(ruta_doc: str) -> str:
    """Intenta extraer el texto probando los métodos disponibles."""
    errores = []

    try:
        return extraer_con_word(ruta_doc)
    except Exception as e:
        errores.append(f"Word COM: {e}")

    try:
        return extraer_con_libreoffice(ruta_doc)
    except Exception as e:
        errores.append(f"LibreOffice: {e}")

    raise RuntimeError(
        "No se pudo extraer el texto. Métodos probados:\n  - "
        + "\n  - ".join(errores)
    )


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    ruta = sys.argv[1]
    if not os.path.isfile(ruta):
        print(f"Error: no existe el archivo '{ruta}'")
        sys.exit(1)

    texto = extraer_texto(ruta)

    if len(sys.argv) >= 3:
        salida = sys.argv[2]
        with open(salida, "w", encoding="utf-8") as f:
            f.write(texto)
        print(f"Texto guardado en: {salida}")
    else:
        print(texto)


if __name__ == "__main__":
    main()
