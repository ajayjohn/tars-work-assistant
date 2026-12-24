#!/usr/bin/env python3
"""The day board page: static rules always, and a real browser run when Chrome is installed."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "board"))
import preview  # noqa: E402

from tars_vault.tools.board import ACTS, DOCS, STEPS  # noqa: E402

PAGE = (REPO / "templates" / "board" / "index.html").read_text(encoding="utf-8")
CHROME = next((c for c in (os.environ.get("CHROME_BIN"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome"), shutil.which("chromium")) if c and Path(c).exists()), None)


class Page(unittest.TestCase):
    def test_nothing_is_loaded_from_elsewhere(self) -> None:
        self.assertEqual(re.findall(r"""(?:src|href)=["']?https?:|@import|url\((?!#)|fetch\(|XMLHttpRequest|WebSocket""", PAGE), [])

    def test_page_and_helper_agree(self) -> None:
        acts = set(re.findall(r"""data-tap="(\w+)\"""", PAGE)) | set(re.findall(r"""\btap\('(\w+)'""", PAGE))
        self.assertLessEqual(acts, set(ACTS))
        self.assertIn("area_status", acts)
        self.assertEqual(re.search(r"const DOCS = \[(.*?)\]", PAGE).group(1).replace("'", "").split(", "), list(DOCS))
        self.assertEqual(len(STEPS), 5)

    def test_page_ships_without_data(self) -> None:
        for word in ("Lindqvist", "Duarte", "example.com"):
            self.assertNotIn(word, PAGE)


@unittest.skipUnless(CHROME, "Chrome is not installed")
class Browser(unittest.TestCase):
    def title(self, html: str, width: int, budget: int = 9000) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "page.html"
            page.write_text(html, encoding="utf-8")
            if width < 500:  # headless Chrome windows are at least 500 wide
                frame = Path(tmp) / "frame.html"
                frame.write_text(f"<iframe src='page.html' style='width:{width}px;height:800px;border:0'></iframe><script>"
                                 "setInterval(()=>{document.title=document.querySelector('iframe').contentDocument.title},100)</script>",
                                 encoding="utf-8")
                page = frame
            out = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files",
                                  "--force-prefers-reduced-motion", f"--user-data-dir={tmp}/profile", f"--window-size={max(width, 500)},900",
                                  f"--virtual-time-budget={budget}", "--dump-dom", page.as_uri()],
                                 capture_output=True, text=True, timeout=120).stdout
        return re.search(r"<title>(.*?)</title>", out, re.S).group(1)

    def test_using_the_board(self) -> None:
        html = preview.render(preview.build(), test=True)
        for width in (1280, 1000, 760, 390):
            with self.subTest(width=width):
                self.assertEqual(self.title(html, width), "OK 17 []")

    def test_first_open_of_an_empty_board(self) -> None:
        check = ("<script>setTimeout(()=>{const t=document.querySelector('#log').textContent;"
                 "document.title=[t.includes('Start with Day'),document.querySelector('main').textContent.includes('Connect a calendar'),"
                 "document.documentElement.scrollWidth<=innerWidth].join()},700)</script></body>")
        html = preview.render(preview.build(empty=True)).replace("</body>", check)
        self.assertEqual(self.title(html, 390, 3000), "true,true,true")


if __name__ == "__main__":
    unittest.main()
