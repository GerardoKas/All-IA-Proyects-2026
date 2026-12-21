"""GUI file compare tool.

Usage:
    python file_compare_gui.py
"""

import difflib
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


def read_lines(path: Path, ignore_whitespace: bool) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if ignore_whitespace:
        lines = [" ".join(line.split()) for line in lines]
    return lines


def make_diff(a_name: str, b_name: str, a_lines: list[str], b_lines: list[str], unified: bool) -> str:
    diff_func = difflib.unified_diff if unified else difflib.context_diff
    return "\n".join(diff_func(a_lines, b_lines, fromfile=a_name, tofile=b_name, lineterm=""))


class CompareApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("File Compare")
        self.geometry("900x650")
        self.minsize(600, 400)

        self.file_a = tk.StringVar()
        self.file_b = tk.StringVar()
        self.unified_var = tk.BooleanVar(value=True)
        self.ignore_ws_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Select two files to compare.")

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")

        ttk.Label(top, text="File A:").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.file_a).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="Browse...", command=lambda: self._browse(self.file_a)).grid(
            row=0, column=2
        )

        ttk.Label(top, text="File B:").grid(row=1, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.file_b).grid(row=1, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="Browse...", command=lambda: self._browse(self.file_b)).grid(
            row=1, column=2
        )

        top.columnconfigure(1, weight=1)

        options = ttk.Frame(self, padding=(8, 0))
        options.pack(fill="x")
        ttk.Checkbutton(options, text="Unified diff", variable=self.unified_var).pack(side="left")
        ttk.Checkbutton(
            options, text="Ignore whitespace", variable=self.ignore_ws_var
        ).pack(side="left", padx=12)
        ttk.Button(options, text="Compare", command=self.compare).pack(side="right")

        content = ttk.Frame(self)
        content.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        self.output = tk.Text(content, wrap="none", font=("Consolas", 10))
        scrollbar_y = ttk.Scrollbar(content, orient="vertical", command=self.output.yview)
        scrollbar_x = ttk.Scrollbar(content, orient="horizontal", command=self.output.xview)
        self.output.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)

        self.output.grid(row=0, column=0, sticky="nsew")
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        scrollbar_x.grid(row=1, column=0, sticky="ew")

        self._tag_configure()
        ttk.Label(self, textvariable=self.status_var, padding=6).pack(fill="x")

    def _tag_configure(self) -> None:
        self.output.tag_configure("add", foreground="#1a7f37")
        self.output.tag_configure("remove", foreground="#cf222e")
        self.output.tag_configure("header", foreground="#8250df")
        self.output.tag_configure("hunk", foreground="#0550ae")
        self.output.tag_configure("meta", foreground="#57606a")

    def _browse(self, var: tk.StringVar) -> None:
        path = filedialog.askopenfilename(title="Select file")
        if path:
            var.set(path)

    def compare(self) -> None:
        path_a = Path(self.file_a.get().strip())
        path_b = Path(self.file_b.get().strip())

        if not path_a.is_file() or not path_b.is_file():
            messagebox.showerror("Error", "Please select two valid files.")
            return

        try:
            a_lines = read_lines(path_a, self.ignore_ws_var.get())
            b_lines = read_lines(path_b, self.ignore_ws_var.get())
        except OSError as exc:
            messagebox.showerror("Error", str(exc))
            return

        self.output.delete("1.0", "end")

        if a_lines == b_lines:
            self.output.insert("end", "Files are identical.\n", "meta")
            self.status_var.set("Files are identical.")
            return

        similarity = difflib.SequenceMatcher(None, a_lines, b_lines).ratio() * 100
        self.output.insert("end", f"Similarity: {similarity:.1f}%\n\n", "meta")

        diff_lines = make_diff(
            str(path_a), str(path_b), a_lines, b_lines, self.unified_var.get()
        ).splitlines()
        for line in diff_lines:
            tag = self._line_tag(line)
            self.output.insert("end", line + "\n", tag)

        self.status_var.set(f"Files differ ({similarity:.1f}% similar).")

    @staticmethod
    def _line_tag(line: str) -> str:
        if line.startswith("+++") or line.startswith("---") or line.startswith("***"):
            return "header"
        if line.startswith("@@") or line.startswith("***************"):
            return "hunk"
        if line.startswith("+"):
            return "add"
        if line.startswith("-"):
            return "remove"
        return ""


if __name__ == "__main__":
    app = CompareApp()
    app.mainloop()
