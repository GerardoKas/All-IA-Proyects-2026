import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, simpledialog
import tkinterdnd2

HEX_DIGITS = set("0123456789ABCDEF")


def format_byte(b):
    return f"{b:02X}"


class HexViewer(tkinterdnd2.Tk):
    def __init__(self):
        super().__init__()
        self.title("Visor Hexadecimal")
        self.geometry("960x600")
        self.file_path = None
        # _line_map: numero_de_linea -> (offset, chunk, col_hex_inicio)
        self._line_map = {}
        self.rendered_end = 0      # bytes renderizados hasta ahora
        self.rows_per_chunk = 48   # ~2 pantallas; se ajusta en refresh()
        # Fuente de datos: archivo abierto (streaming) o bytes en memoria
        self._file = None
        self.data = None           # bytes en memoria (pegado hex) o None
        self.source_size = 0

        self._build_menu()
        self._build_toolbar()
        self._build_text()
        self._build_statusbar()
        try:
            self.drop_target_register(tkinterdnd2.DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
        except tk.TclError:
            pass
        self.bind("<Control-o>", lambda e: self.open_file())
        self.bind("<Control-c>", lambda e: self.copy_selection())

    # ---------- UI ----------
    def _build_menu(self):
        m = tk.Menu(self)
        fm = tk.Menu(m, tearoff=0)
        fm.add_command(label="Abrir archivo...", accelerator="Ctrl+O", command=self.open_file)
        fm.add_command(label="Pegar hexadecimal...", command=self._load_paste_dialog)
        fm.add_separator()
        fm.add_command(label="Salir", command=self.destroy)
        m.add_cascade(label="Archivo", menu=fm)
        self.config(menu=m)

    def _build_toolbar(self):
        bar = tk.Frame(self)
        bar.pack(side="top", fill="x", padx=4, pady=4)
        tk.Button(bar, text="Abrir...", command=self.open_file).pack(side="left", padx=2)
        tk.Button(bar, text="Pegar hex", command=self._load_paste_dialog).pack(side="left", padx=2)
        tk.Button(bar, text="Copiar selección (hex)", command=self.copy_selection).pack(side="left", padx=2)
        tk.Button(bar, text="Copiar selección (ASCII)", command=lambda: self.copy_selection(ascii_mode=True)).pack(side="left", padx=2)
        tk.Button(bar, text="Copiar byte en cursor", command=self.copy_byte_at_cursor).pack(side="left", padx=2)
        tk.Label(bar, text="Columnas:").pack(side="left", padx=(16, 2))
        self.cols_var = tk.StringVar(value="16")
        cols = tk.Spinbox(bar, from_=8, to=32, width=4, textvariable=self.cols_var,
                          command=self.refresh)
        cols.pack(side="left")
        cols.bind("<Return>", lambda e: self.refresh())
        tk.Label(bar, text="Ruta:").pack(side="left", padx=(16, 2))
        self.path_var = tk.StringVar()
        pe = tk.Entry(bar, textvariable=self.path_var, width=40)
        pe.pack(side="left")
        pe.bind("<Return>", lambda e: self.open_path(self.path_var.get()))
        tk.Button(bar, text="Cargar", command=lambda: self.open_path(self.path_var.get())).pack(side="left", padx=2)

        tk.Label(bar, text="Ir a offset:").pack(side="left", padx=(16, 2))
        self.goto_var = tk.StringVar()
        e = tk.Entry(bar, textvariable=self.goto_var, width=12)
        e.pack(side="left")
        e.bind("<Return>", lambda ev: self._goto_offset())

    def _build_text(self):
        self.text = tk.Text(self, font=("Consolas", 11), wrap="none",
                            bg="#1e1e1e", fg="#d4d4d4",
                            selectbackground="#264f78", selectforeground="#ffffff",
                            undo=False)
        self.vsb = tk.Scrollbar(self, orient="vertical", command=self.text.yview)
        hsb = tk.Scrollbar(self, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=self._on_yview, xscrollcommand=hsb.set)
        self.vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.text.pack(side="top", fill="both", expand=True)
        self.text.tag_configure("offset", foreground="#808080")
        self.text.tag_configure("ascii", foreground="#9cdcfe")
        self.text.tag_configure("ascii_missing", foreground="#606060")
        # Arrastrar y soltar archivos
        try:
            self.text.drop_target_register(tkinterdnd2.DND_FILES)
            self.text.dnd_bind("<<Drop>>", self._on_drop)
        except tk.TclError as e:
            print(f"Drag & drop no disponible: {e}")

    def _build_statusbar(self):
        self.status = tk.Label(self, anchor="w", bd=1, relief="sunken")
        self.status.pack(side="bottom", fill="x")
        self._update_status(0, 0)

    # ---------- Datos ----------
    def _columns(self):
        try:
            n = int(self.cols_var.get())
            return max(8, min(32, n))
        except ValueError:
            return 16

    def open_file(self):
        path = filedialog.askopenfilename(title="Abrir archivo")
        if path:
            self.open_path(path)

    def _close_source(self):
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
            self._file = None

    def _read_range(self, start, length):
        """Lee `length` bytes desde `start` (archivo en streaming o buffer)."""
        if self.data is not None:
            return self.data[start:start + length]
        if self._file is None:
            return b""
        self._file.seek(start)
        return self._file.read(length)

    def destroy(self):
        self._close_source()
        super().destroy()

    def open_path(self, path):
        path = path.strip().strip('"')
        if not path or not os.path.isfile(path):
            if path:
                messagebox.showerror("Error", f"No existe el archivo:\n{path}")
            return
        self._close_source()
        try:
            f = open(path, "rb")
            size = os.path.getsize(path)
        except OSError as e:
            messagebox.showerror("Error", f"No se pudo leer el archivo:\n{e}")
            return
        self._file = f
        self.data = None
        self.source_size = size
        self.file_path = path
        self.path_var.set(path)
        self.title(f"Visor Hexadecimal - {os.path.basename(path)}")
        self.refresh()

    def _on_drop(self, event):
        files = self.tk.splitlist(event.data)
        for f in files:
            f = f.strip("{}")
            if os.path.isfile(f):
                self.open_path(f)
                return "break"
        messagebox.showerror("Error", "Suelta un archivo válido.")
        return "break"

    def _load_paste_dialog(self):
        text = simpledialog.askstring(
            "Pegar datos hexadecimales",
            "Pega bytes en hexadecimal (con o sin espacios):\n4D 5A 90 00 ...",
            parent=self)
        if text is None:
            return
        cleaned = "".join(c for c in text if c in HEX_DIGITS)
        if not cleaned or len(cleaned) % 2 != 0:
            messagebox.showerror("Error", "La cadena hex tiene longitud impar o vacía.")
            return
        self._close_source()
        self.data = bytes.fromhex(cleaned)
        self.source_size = len(self.data)
        self.file_path = None
        self.title("Visor Hexadecimal")
        self.refresh()

    # ---------- Render ----------
    def _visible_rows(self):
        h = self.text.winfo_height()
        if h <= 1:
            return 24
        line_h = tkfont.Font(font=self.text.cget("font")).metrics("linespace") or 1
        return max(1, h // line_h)

    def refresh(self):
        self.text.delete("1.0", "end")
        self._line_map = {}
        # Una "página" = 2 pantallas de filas
        self.rows_per_chunk = max(16, self._visible_rows() * 2)
        self.rendered_end = 0
        self._render_chunk()
        if self.source_size == 0:
            self.text.insert("end", "(sin datos)\n")
        self._update_status(0, 0)

    def _render_chunk(self):
        """Lee y renderiza la siguiente página de filas. Devuelve False si no queda nada."""
        cols = self._columns()
        start = self.rendered_end
        total = self.source_size
        if start >= total:
            return False
        end = min(total, start + cols * self.rows_per_chunk)
        # Leer del disco solo esta página
        block = self._read_range(start, end - start)
        if not block:
            self.rendered_end = end
            return False

        for i, off in enumerate(range(start, end, cols)):
            line_no = len(self._line_map) + 1
            chunk = block[i * cols:(i + 1) * cols]
            offset_str = f"{off:08X}"
            hex_col = len(offset_str) + 2  # columna donde empieza el primer byte hex

            self.text.insert("end", offset_str, "offset")
            self.text.insert("end", "  ")
            for j, b in enumerate(chunk):
                if j:
                    self.text.insert("end", " ")
                self.text.insert("end", format_byte(b))
            # Relleno hasta el ancho de la zona hex
            pad = cols * 3 - 1 - (len(chunk) * 3 - 1)
            self.text.insert("end", " " * pad + " | ")
            for b in chunk:
                if 32 <= b < 127:
                    self.text.insert("end", chr(b), "ascii")
                else:
                    self.text.insert("end", ".", "ascii_missing")
            self.text.insert("end", " " * (cols - len(chunk)) + "\n")

            self._line_map[line_no] = (off, chunk, hex_col)

        self.rendered_end = end
        return True

    def _on_yview(self, *args):
        self.vsb.set(*args)
        self.after_idle(self._maybe_load_more)

    def _maybe_load_more(self):
        """Carga la siguiente página si el usuario está cerca del final."""
        if self.rendered_end >= self.source_size:
            return
        try:
            bottom = self.text.index(f"@0,{max(1, self.text.winfo_height())}")
        except tk.TclError:
            return
        line = int(bottom.split(".")[0])
        if line >= len(self._line_map) - 4:
            self._render_chunk()
            self._update_status(0, 0)
            # Si aún estamos cerca del fondo, seguir cargando
            self.after_idle(self._maybe_load_more)

    def _update_status(self, sel_start_off, sel_len):
        total = self.source_size
        if total == 0:
            self.status.config(text="Sin datos  |  Selección: 0 bytes")
            return
        pct = (sel_start_off + sel_len) / total * 100
        self.status.config(
            text=f"Mostrando {self.rendered_end}/{total} bytes  |  "
                 f"Tamaño: {total} bytes (0x{total:X})  |  "
                 f"Inicio selección: 0x{sel_start_off:X}  |  "
                 f"Selección: {sel_len} bytes  |  {pct:.1f}%")

    # ---------- Selección y copiado ----------
    def _selection_bytes(self):
        """Devuelve (offset_inicio, bytes_seleccionados) o None."""
        try:
            s = self.text.index("sel.first")
            e = self.text.index("sel.last")
        except tk.TclError:
            return None
        if s == e:
            return None

        sl, sc = s.split(".")
        el, ec = e.split(".")
        sl, el, sc, ec = int(sl), int(el), int(sc), int(ec)
        if sl not in self._line_map or el not in self._line_map:
            return None

        first_off, first_chunk, hex_col = self._line_map[sl]
        last_off, last_chunk, _ = self._line_map[el]
        cols = self._columns()

        result = bytearray()
        sel_start = None

        for ln in range(sl, el + 1):
            off, chunk, hc = self._line_map[ln]
            # columnas de selección dentro del área hex de esta línea
            c_start = sc if ln == sl else hc
            c_end = ec if ln == el else hc + cols * 3 - 1
            line_text = self.text.get(f"{ln}.0", f"{ln}.end")

            byte_idx = 0
            pos = hc
            line_end = min(len(line_text), c_end)
            while pos + 2 <= line_end and byte_idx < len(chunk):
                # ¿el byte en [pos, pos+2) intersecta la selección?
                byte_end = pos + 2
                sel_lo = max(pos, c_start)
                sel_hi = min(byte_end, c_end)
                tok = line_text[pos:pos + 2]
                if sel_hi > sel_lo and len(tok) == 2 and all(c in HEX_DIGITS for c in tok):
                    if sel_start is None:
                        sel_start = off + byte_idx
                    result.append(int(tok, 16))
                pos += 3
                byte_idx += 1

        if sel_start is None or not result:
            return None
        return sel_start, bytes(result)

    def copy_selection(self, ascii_mode=False):
        sel = self._selection_bytes()
        if sel is None:
            messagebox.showinfo("Sin selección",
                                "Selecciona bytes en la vista hexadecimal primero.")
            return
        start, blob = sel
        if ascii_mode:
            text = "".join(chr(b) if 32 <= b < 127 else "." for b in blob)
        else:
            text = " ".join(format_byte(b) for b in blob)
        self.clipboard_clear()
        self.clipboard_append(text)
        self._update_status(start, len(blob))

    def copy_byte_at_cursor(self):
        try:
            idx = self.text.index("insert")
        except tk.TclError:
            return
        line_s, col_s = idx.split(".")
        line, col = int(line_s), int(col_s)
        if line in self._line_map:
            off, chunk, hc = self._line_map[line]
            byte_idx = (col - hc) // 3
            if 0 <= byte_idx < len(chunk):
                self.clipboard_clear()
                self.clipboard_append(format_byte(chunk[byte_idx]))
                self._update_status(off + byte_idx, 1)

    # ---------- Ir a offset ----------
    def _goto_offset(self):
        val = self.goto_var.get().strip()
        try:
            off = int(val, 16) if val.lower().startswith("0x") else int(val, 0)
        except ValueError:
            return
        if off < 0 or off >= self.source_size:
            return
        cols = self._columns()
        line_no = off // cols + 1
        # Cargar páginas hasta que la línea objetivo exista
        while line_no > len(self._line_map) and self._render_chunk():
            pass
        base_off = (line_no - 1) * cols
        hex_col = 10  # len("XXXXXXXX") + 2
        target_col = hex_col + (off - base_off) * 3
        self.text.see(f"{line_no}.0")
        self.text.mark_set("insert", f"{line_no}.{target_col}")
        self.text.see("insert")
        self._update_status(off, 0)


if __name__ == "__main__":
    app = HexViewer()
    # Permite abrir un archivo pasándolo como parámetro:
    #   python hexviewer.py "C:\ruta\archivo.bin"
    if len(sys.argv) > 1:
        arg = sys.argv[1].strip().strip('"')
        if arg:
            app.withdraw()
            app.open_path(os.path.abspath(os.path.expanduser(arg)))
            app.deiconify()
    app.mainloop()
