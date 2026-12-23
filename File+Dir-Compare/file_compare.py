"""Compare two files and show their differences.

Usage:
    python file_compare.py <file_a> <file_b> [--unified] [--ignore-whitespace]

Examples:
    python file_compare.py old.py new.py
    python file_compare.py a.txt b.txt --unified --ignore-whitespace

Exit code is 0 if the files are identical, 1 if they differ, 2 on error.
"""

import argparse
import difflib
import logging
import os
import sys
from pathlib import Path

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
logging.basicConfig(
    filename=str(APP_DIR / "file_compare.log"),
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

def read_lines(path: Path, ignore_whitespace: bool) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if ignore_whitespace:
        lines = [" ".join(line.split()) for line in lines]
    return lines


def unified_diff(a_name: str, b_name: str, a_lines: list[str], b_lines: list[str]) -> str:
    return "\n".join(
        difflib.unified_diff(a_lines, b_lines, fromfile=a_name, tofile=b_name, lineterm="")
    )


def context_diff(a_name: str, b_name: str, a_lines: list[str], b_lines: list[str]) -> str:
    return "\n".join(
        difflib.context_diff(a_lines, b_lines, fromfile=a_name, tofile=b_name, lineterm="")
    )


def similarity(a_lines: list[str], b_lines: list[str]) -> float:
    matcher = difflib.SequenceMatcher(None, a_lines, b_lines)
    return matcher.ratio() * 100


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare two text files and show their differences."
    )
    parser.add_argument("file_a", help="First file to compare")
    parser.add_argument("file_b", help="Second file to compare")
    parser.add_argument(
        "--unified",
        action="store_true",
        help="Show unified diff (default: context diff)",
    )
    parser.add_argument(
        "--ignore-whitespace",
        action="store_true",
        help="Ignore leading/trailing whitespace when comparing",
    )
    parser.add_argument(
        "--similarity",
        action="store_true",
        help="Print a similarity percentage even when files match",
    )
    args = parser.parse_args()

    path_a = Path(args.file_a)
    path_b = Path(args.file_b)

    for path in (path_a, path_b):
        if not path.is_file():
            print(f"error: {path} is not a file", file=sys.stderr)
            return 2

    logging.info("Comparacion iniciada: %s vs %s", path_a, path_b)
    try:
        a_lines = read_lines(path_a, args.ignore_whitespace)
        b_lines = read_lines(path_b, args.ignore_whitespace)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        logging.error("Error leyendo archivos: %s", exc)
        return 2

    if a_lines == b_lines:
        print("Files are identical.")
        logging.info("Comparacion finalizada: archivos identicos")
        if args.similarity:
            print(f"Similarity: {similarity(a_lines, b_lines):.1f}%")
        return 0

    print(f"Similarity: {similarity(a_lines, b_lines):.1f}%\n")
    diff = unified_diff if args.unified else context_diff
    print(diff(str(path_a), str(path_b), a_lines, b_lines))
    logging.info("Comparacion finalizada: archivos diferentes")
    return 1


if __name__ == "__main__":
    sys.exit(main())
