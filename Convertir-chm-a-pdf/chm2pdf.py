import os
import logging
import subprocess
import re
import tempfile
import shutil
import glob
import html
from html.parser import HTMLParser

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "chm2pdf.log"),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")

import atexit as _atexit_app
import sys as _sys_app

_APP_STATE = {"fatal": False}


def _excepthook_app(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))


_sys_app.excepthook = _excepthook_app


def _log_shutdown_app():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    logging.info(f"Aplicacion cerrada: {modo}")


_atexit_app.register(_log_shutdown_app)

class TitleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'title':
            self.in_title = True

    def handle_data(self, data):
        if self.in_title:
            self.title += data

    def handle_endtag(self, tag):
        if tag.lower() == 'title':
            self.in_title = False

def update_html_title_and_encoding(file_path, new_title, use_entities=False, level=1):
    """
    Updates or adds the <title> tag in an HTML file and ensures it's UTF-8
    with the correct meta tag for special characters (accents).
    Implements a 'browser-like' detection for better permissivity.
    If use_entities is True, converts non-ASCII characters to HTML entities.
    Injects an H1-H6 tag for nested bookmarks.
    """
    if not os.path.exists(file_path):
        return

    # Unescape title in case it has entities like &iacute;
    new_title = html.unescape(new_title)

    # 1. Try to detect encoding from content (like a browser)
    detected_encoding = None
    try:
        # Read the beginning of the file to find a meta charset tag
        with open(file_path, 'rb') as f:
            chunk = f.read(2048)
            # Look for <meta ... charset=...>
            chunk_str = chunk.decode('ascii', errors='ignore')
            match = re.search(r'charset=["\']?([a-zA-Z0-9\-_]+)', chunk_str, re.IGNORECASE)
            if match:
                detected_encoding = match.group(1).lower()
                # Normalize common names
                if detected_encoding in ['win-1252', 'cp1252', '1252']:
                    detected_encoding = 'windows-1252'
                elif detected_encoding in ['iso-8859-1', 'latin1']:
                    detected_encoding = 'latin-1'
    except:
        pass

    content = None
    # 2. Build encoding candidates list
    encodings = []
    if detected_encoding:
        encodings.append(detected_encoding)
    encodings.extend(['utf-8-sig', 'utf-8', 'windows-1252', 'latin-1'])
    
    # 3. Try to read with candidates
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                content = f.read()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue

    if content is None:
        # Final fallback
        with open(file_path, 'r', encoding='latin-1', errors='ignore') as f:
            content = f.read()

    try:
        # 4. Update or add <title>
        if '<title>' in content.lower():
            content = re.sub(r'<title>.*?</title>', f'<title>{new_title}</title>', content, flags=re.IGNORECASE | re.DOTALL)
        else:
            if '<head>' in content.lower():
                content = re.sub(r'<head>', f'<head>\n<title>{new_title}</title>', content, flags=re.IGNORECASE)
            else:
                content = f'<title>{new_title}</title>\n' + content

        # 5. Robust meta charset replacement (handles multiple formats)
        meta_charset = '<meta charset="utf-8">'
        
        # Replace existing <meta ... charset=...> or <meta http-equiv="Content-Type" ...>
        # We'll be very aggressive here to ensure only one UTF-8 meta remains
        if re.search(r'<meta[^>]*?charset=', content, re.IGNORECASE):
            # Replace the specific charset value with utf-8
            content = re.sub(r'(<meta[^>]*?charset=["\']?)([^"\'>\s/]+)(["\']?[^>]*?>)', r'\1utf-8\3', content, flags=re.IGNORECASE)
            # Also replace http-equiv style if it exists separately
            content = re.sub(r'(<meta[^>]*?http-equiv=["\']Content-Type["\'][^>]*?content=["\'][^"\']*?charset=)([^"\']*?)(["\'][^>]*?>)', r'\1utf-8\3', content, flags=re.IGNORECASE)
        else:
            # If no charset meta, add it
            if '<head>' in content.lower():
                content = re.sub(r'<head>', f'<head>\n{meta_charset}', content, flags=re.IGNORECASE)
            else:
                content = meta_charset + "\n" + content

        # 6. Inject Hn header for nesting (level 1 to 6)
        h_level = min(6, max(1, level))
        h_tag = f'<h{h_level} style="display:none; visibility:hidden;">{new_title}</h{h_level}>'
        if '<body>' in content.lower():
            content = re.sub(r'<body>', f'<body>\n{h_tag}', content, flags=re.IGNORECASE)
        else:
            content = f'<body>\n{h_tag}\n{content}\n</body>'

        # 7. Convert to HTML entities if requested
        if use_entities:
            # Convert non-ASCII characters to HTML entities (numeric)
            # This is safe because we've already handled the title and meta
            # We only convert characters > 127
            content = content.encode('ascii', 'xmlcharrefreplace').decode('ascii')
        
        # 8. Write back as UTF-8 (without BOM for wkhtmltopdf compatibility)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
    except Exception as e:
        print(f"Warning: Could not update {file_path}: {e}")

def extract_chm(chm_path, out_dir):
    print(f"Extracting {chm_path} to {out_dir}...")
    # Use 7z to extract CHM
    result = subprocess.run(['7z', 'x', chm_path, f'-o{out_dir}', '-y'], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Error extracting CHM: {result.stderr}")
        logging.error("Error extrayendo CHM %s: %s", chm_path, result.stderr)
        return False
    return True

def parse_hhc(hhc_path):
    """
    Parses an .hhc file to extract titles and local paths in order with levels.
    Returns a list of (title, local_path, level) tuples.
    """
    if not os.path.exists(hhc_path):
        print(f"Warning: HHC file {hhc_path} not found.")
        return []

    # Same robust detection for .hhc files
    content = None
    # HHC files are almost always Windows-1252/Latin-1 but can be UTF-8
    for encoding in ['utf-8-sig', 'utf-8', 'windows-1252', 'latin-1']:
        try:
            with open(hhc_path, 'r', encoding=encoding) as f:
                content = f.read()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue

    if content is None:
        with open(hhc_path, 'r', encoding='latin-1', errors='ignore') as f:
            content = f.read()

    items = []
    
    # Track hierarchy level by counting UL tags
    # We use a state machine-like approach searching for UL, /UL, and OBJECT tags
    tags = re.findall(r'<(?:UL|/UL|OBJECT type="text/sitemap")>', content, re.IGNORECASE)
    
    # We find all positions of objects to extract their content separately
    object_matches = list(re.finditer(r'<OBJECT type="text/sitemap">.*?</OBJECT>', content, re.DOTALL | re.IGNORECASE))
    
    level = 0
    obj_idx = 0
    
    # Find all UL, /UL and OBJECT starts to maintain order
    all_events = re.finditer(r'<(?:UL|/UL|OBJECT type="text/sitemap")>', content, re.IGNORECASE)
    
    for match in all_events:
        tag = match.group(0).upper()
        if '<UL' in tag:
            level += 1
        elif '</UL' in tag:
            level -= 1
        elif '<OBJECT' in tag:
            if obj_idx < len(object_matches):
                obj_content = object_matches[obj_idx].group(0)
                name_match = re.search(r'<param name="Name" value="(.*?)">', obj_content, re.IGNORECASE)
                local_match = re.search(r'<param name="Local" value="(.*?)">', obj_content, re.IGNORECASE)
                
                if name_match and local_match:
                    title = html.unescape(name_match.group(1))
                    local = html.unescape(local_match.group(1))
                    items.append((title, local, level))
                obj_idx += 1
    
    return items

def convert_to_pdf(chm_dir, items, output_pdf, progress_callback=None, use_entities=False):
    if progress_callback:
        progress_callback(0, "Preparando archivos HTML para la conversión...")
    
    # wkhtmltopdf command base
    # --enable-local-file-access is needed for wkhtmltopdf 0.12.6+
    cmd = ['wkhtmltopdf', '--enable-local-file-access', '--outline', '--outline-depth', '10', 
           '--encoding', 'utf-8', '--quiet']
    
    added_files = set()
    relative_files = []
    processed_count = 0
    
    # Ensure output_pdf is absolute since we will change CWD
    output_pdf = os.path.abspath(output_pdf)
    
    for title, local, level in items:
        # Clean up local path (remove fragments for the command line argument)
        clean_local = local.split('#')[0]
        # Normalize path
        full_path = os.path.join(chm_dir, clean_local.replace('\\', '/'))
        
        if os.path.exists(full_path):
            if full_path not in added_files:
                # Update title to ensure correct bookmark name and normalize encoding
                update_html_title_and_encoding(full_path, title, use_entities, level)
                # Use relative path to avoid command line length limits
                rel_path = os.path.relpath(full_path, chm_dir)
                relative_files.append(rel_path)
                added_files.add(full_path)
                processed_count += 1
                if progress_callback and processed_count % 10 == 0:
                    progress_callback(processed_count, f"Preparadas {processed_count} páginas...")

    if not added_files:
        if progress_callback:
            progress_callback(0, "No se encontraron archivos en el TOC. Buscando todos los HTML...")
        all_html = glob.glob(os.path.join(chm_dir, "**/*.html"), recursive=True)
        all_html += glob.glob(os.path.join(chm_dir, "**/*.htm"), recursive=True)
        if not all_html:
            return False
        
        for h in all_html:
            update_html_title_and_encoding(h, "CHM Page", use_entities, 1)
            rel_path = os.path.relpath(h, chm_dir)
            relative_files.append(rel_path)
            
        if progress_callback:
            progress_callback(len(all_html), f"Encontrados {len(all_html)} archivos HTML fuera del TOC.")

    cmd.extend(relative_files)
    cmd.append(output_pdf)
    
    if progress_callback:
        cmd_len = sum(len(c) for c in cmd) + len(cmd)
        progress_callback(processed_count, f"Ejecutando wkhtmltopdf con {len(relative_files)} archivos (Longitud comando: {cmd_len} caracteres).")
    
    try:
        # Using subprocess.run with a list is safer for long commands than a string
        # We set cwd to chm_dir to use relative paths and avoid Windows command line limits (32k)
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=chm_dir)
        
        if result.returncode != 0:
            # If it failed but the PDF exists, it might be just warnings (common in wkhtmltopdf)
            if os.path.exists(output_pdf):
                if progress_callback:
                    progress_callback(processed_count, "wkhtmltopdf terminó con avisos, pero el PDF se generó.")
                return True
            else:
                if progress_callback:
                    progress_callback(processed_count, f"Error en wkhtmltopdf (Código {result.returncode}):\n{result.stderr}")
                logging.error("Error wkhtmltopdf (codigo %s): %s", result.returncode, result.stderr)
                return False
    except OSError as e:
        if progress_callback:
            progress_callback(processed_count, f"Error crítico al ejecutar el comando: {e}\nEs probable que la lista de archivos sea demasiado larga para Windows.")
        return False
    
    if progress_callback:
        progress_callback(processed_count, "Conversión finalizada con éxito.")
    return True

def main(chm_path, output_pdf, progress_callback=None, use_entities=False):
    if not os.path.exists(chm_path):
        if progress_callback:
            progress_callback(0, f"Error: No se encuentra {chm_path}")
        return False

    # Use absolute paths
    chm_path = os.path.abspath(chm_path)
    output_pdf = os.path.abspath(output_pdf)

    temp_dir = tempfile.mkdtemp(prefix='chm_conv_')
    if progress_callback:
        progress_callback(0, f"Carpeta temporal: {temp_dir}")
    logging.info("Conversion CHM->PDF iniciada: %s -> %s", chm_path, output_pdf)

    success = False
    try:
        if progress_callback:
            progress_callback(0, "Extrayendo CHM...")
        if not extract_chm(chm_path, temp_dir):
            return False
        
        # Find .hhc file
        hhc_files = glob.glob(os.path.join(temp_dir, "**/*.hhc"), recursive=True)
        items = []
        if hhc_files:
            if progress_callback:
                progress_callback(0, f"Archivo TOC encontrado: {os.path.basename(hhc_files[0])}")
            items = parse_hhc(hhc_files[0])
        else:
            if progress_callback:
                progress_callback(0, "Aviso: No se encontró archivo TOC (.hhc)")
        
        if not convert_to_pdf(temp_dir, items, output_pdf, progress_callback, use_entities):
            if progress_callback:
                progress_callback(0, "Error durante la conversión a PDF.")
        else:
            if os.path.exists(output_pdf):
                success = True
            
    finally:
        if progress_callback:
            progress_callback(0, "Limpiando archivos temporales...")
        shutil.rmtree(temp_dir)

    logging.info("Conversion CHM->PDF finalizada: exito=%s, pdf=%s", success, output_pdf)
    return success

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python chm2pdf.py <input.chm> <output.pdf>")
    else:
        main(sys.argv[1], sys.argv[2])
