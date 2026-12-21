import tempfile
import unittest
from pathlib import Path

from reemplazar_texto import find_target_files, replace_in_directory


class TestReplaceText(unittest.TestCase):
    def test_matches_default_extensions_and_ignores_others(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.htm").write_text("hola mundo", encoding="utf-8")
            (root / "page.HTML").write_text("hola mundo", encoding="utf-8")
            (root / "notes.txt").write_text("hola mundo", encoding="utf-8")
            (root / "styles.css").write_text("hola mundo", encoding="utf-8")
            sub = root / "sub"
            sub.mkdir()
            (sub / "nested.html").write_text("hola\nmundo", encoding="utf-8")

            files_recursive = find_target_files(root, include_subdirs=True)
            self.assertEqual(
                [p.name for p in files_recursive],
                ["index.htm", "notes.txt", "page.HTML", "nested.html"],
            )

            files_top = find_target_files(root, include_subdirs=False)
            self.assertEqual(
                [p.name for p in files_top],
                ["index.htm", "notes.txt", "page.HTML"],
            )

            files_custom = find_target_files(
                root,
                include_subdirs=True,
                extension_patterns="*.css, page*.html",
            )
            self.assertEqual(
                [p.name for p in files_custom],
                ["page.HTML", "styles.css"],
            )

    def test_multiline_replace_and_encoding_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f1 = root / "a.html"
            f1.write_text("<div>\n  Hola\n</div>", encoding="utf-8")
            f2 = root / "b.htm"
            f2.write_bytes("<div>\n  Hola\n</div>\n<!-- año -->".encode("cp1252"))
            f3 = root / "ignore.md"
            f3.write_text("<div>\n  Hola\n</div>", encoding="utf-8")

            result = replace_in_directory(
                directory=root,
                search_text="<div>\n  Hola\n</div>",
                replace_text="<section>\n  Adiós\n</section>",
                extension_patterns=".htm?",
            )

            self.assertEqual(result["scanned_files"], 2)
            self.assertEqual(result["modified_files"], 2)
            self.assertEqual(result["total_replacements"], 2)
            self.assertEqual(result["errors"], [])
            self.assertEqual(f1.read_text(encoding="utf-8"), "<section>\n  Adiós\n</section>")
            self.assertEqual(f2.read_bytes().decode("cp1252"), "<section>\n  Adiós\n</section>\n<!-- año -->")
            self.assertEqual(f3.read_text(encoding="utf-8"), "<div>\n  Hola\n</div>")

    def test_case_insensitive_replace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f1 = root / "case.html"
            f1.write_text("HOLA y hola", encoding="utf-8")

            result = replace_in_directory(
                directory=root,
                search_text="hola",
                replace_text="saludo",
                case_sensitive=False,
            )

            self.assertEqual(result["total_replacements"], 2)
            self.assertEqual(f1.read_text(encoding="utf-8"), "saludo y saludo")

    def test_progress_callback_reports_current_and_total(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.htm").write_text("uno", encoding="utf-8")
            (root / "b.html").write_text("uno", encoding="utf-8")
            (root / "c.txt").write_text("dos", encoding="utf-8")

            progress_events: list[tuple[int, int, str]] = []
            result = replace_in_directory(
                directory=root,
                search_text="uno",
                replace_text="tres",
                progress_callback=lambda cur, total, path: progress_events.append(
                    (cur, total, path.name)
                ),
            )

            self.assertEqual(result["modified_files"], 2)
            self.assertEqual(
                progress_events,
                [
                    (1, 3, "a.htm"),
                    (2, 3, "b.html"),
                    (3, 3, "c.txt"),
                ],
            )


if __name__ == "__main__":
    unittest.main()
