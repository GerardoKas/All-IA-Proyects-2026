# Web - Remove leftovers

![Web - Remove leftovers](screenshot.png)

Python (tkinter) app to clean local web pages: it removes all JavaScript, deletes the elements specified in `removal_rules.json` and strips the `tppabs` parameter from links. It generates a clean copy in an output folder without touching the original.

## What it does

- Removes all `<script>` tags (external and inline) and all `<meta>` tags.
- Removes JavaScript event attributes (`onclick`, `onload`, `onerror`, etc.).
- Removes `javascript:` / `vbscript:` URLs in attributes (`href`, `src`, `action`, etc.).
- Deletes the elements that match the **CSS selectors** in `removal_rules.json` (`categories.*.selectors` and `global_attributes.selectors`).
- Deletes small text blocks that contain the **keywords** from `text_based_removal` (conservatively, so as not to delete the whole page).
- Removes the `tppabs` parameter from URLs in attributes (`href`, `src`, `action`, `formaction`, `poster`, `data`, `cite`, etc.) and the `tppabs="..."` attribute from any tag (including `tppabs[...]` variants).
- Copies all files to the output; HTML/HTM/XHTML/SDHTML are processed and always regenerated. `*.js` files **are not copied**. The rest of the files are copied as is, but **if they already exist at the destination they are not copied again** (they are skipped).
- The **"Keep previous pages"** checkbox makes HTML files that already exist in the output **not be regenerated** (the previous version is kept); it is remembered between sessions.
- The **"Skip files without extension"** checkbox makes files without extension (e.g. `LICENSE`, `.htaccess`) not be copied; it is remembered between sessions.

## Requirements

- Python 3.10+ (tested with 3.13).
- Dependencies: `beautifulsoup4`, `tkinterdnd2` (DnD), `lxml` + `cssselect` (they speed up removal by CSS selectors; if missing, BeautifulSoup is used, which is slower). Install with `instalar-dependencias.bat` or `pip install -r requirements.txt`.

## Usage

1. Run `web_quitar_sobrantes.exe` (or `web_quitar_sobrantes.py` with Python).
2. Specify the **input folder** (the web to clean) and the **output folder**.
   - You can drag folders onto the boxes or use **Browse**.
   - Input and output must be different and non-nested folders.
3. Press **Start**. Use **Pause/Resume** and **Stop** as needed.
4. The bar and the log show progress; when finished you will see the summary (HTML cleaned, copied, scripts/selectors/texts/tppabs removed and errors).

## Notes

- `removal_rules.json` must be next to the app (`web_quitar_sobrantes.py` / `.exe`).
- The settings (input/output folders and window size/position) are saved in `settings.json`, next to the app.
- The log file `web_quitar_sobrantes.log` records the important steps with date and time: start, loaded rules, each file processed/copied/skipped and the final summary (it is reset on every opening).
- The original encoding is preserved when possible; if not, it is written in UTF-8 and the `<meta charset>` is adjusted.
- The `text_based_removal` cleaning is deliberately conservative: it only acts on small blocks that contain the keywords, to avoid deleting main content.
