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

from tars_vault.tools.board import ACTS, DOCS  # noqa: E402

STEP_COUNT = (REPO / "tests" / "board" / "interactions.js").read_text(encoding="utf-8").count("await step(")
PAGE = (REPO / "templates" / "board" / "index.html").read_text(encoding="utf-8")
CHROME = next((c for c in (os.environ.get("CHROME_BIN"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome"), shutil.which("chromium")) if c and Path(c).exists()), None)


def at_hour(html: str, hour: str) -> str:
    """The same page with its clock starting at ``hour`` today."""
    h, m = hour.split(":")
    clock = ("<script>{const R=Date,s=new R();s.setHours(%d,%d,0,0);const by=s-R.now();"
             "window.Date=class extends R{constructor(...a){a.length?super(...a):super(R.now()+by)}static now(){return R.now()+by}}}</script>"
             % (int(h), int(m)))
    assert "<head>" in html
    return html.replace("<head>", "<head>" + clock, 1)


class Page(unittest.TestCase):
    def test_nothing_is_loaded_from_elsewhere(self) -> None:
        self.assertEqual(re.findall(r"""(?:src|href)=["']?https?:|@import|url\((?!#)|fetch\(|XMLHttpRequest|WebSocket""", PAGE), [])

    def test_page_and_helper_agree(self) -> None:
        acts = set(re.findall(r"""data-tap="(\w+)\"""", PAGE)) | set(re.findall(r"""\btap\('(\w+)'""", PAGE))
        self.assertLessEqual(acts, set(ACTS))
        self.assertIn("area_status", acts)
        self.assertEqual(re.search(r"const DOCS = \[(.*?)\]", PAGE).group(1).replace("'", "").split(", "), list(DOCS))

    def test_page_ships_without_data(self) -> None:
        for word in ("Lindqvist", "Duarte", "example.com"):
            self.assertNotIn(word, PAGE)


@unittest.skipUnless(CHROME, "Chrome is not installed")
class Browser(unittest.TestCase):
    def title(self, html: str, width: int, budget: int = 30000) -> str:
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
        # The page changes with the hour, so the test sets the clock instead of using the machine's.
        for width, hour in ((1280, "10:00"), (1000, "10:00"), (760, "10:00"), (390, "10:00"), (1280, "18:30"), (390, "23:50")):
            with self.subTest(width=width, hour=hour):
                self.assertEqual(self.title(at_hour(html, hour), width), f"OK {STEP_COUNT} []")

    def test_a_saved_draft_is_there_after_a_reload(self) -> None:
        docs = preview.build()
        ident = next(k for k, v in docs["board/items"]["byId"].items() if v["kind"] == "reply")
        docs[f"drafts/{ident}"] = {"text": "My saved words", "at": "2020-01-01T00:00:00Z"}
        check = (f"<script>setTimeout(()=>{{document.querySelector('main [data-open=\"{ident}\"]').click();"
                 "document.title=document.querySelector('[data-draft]').value},700)</script></body>")
        self.assertEqual(self.title(preview.render(docs).replace("</body>", check), 1280, 3000), "My saved words")

    def test_first_open_of_an_empty_board(self) -> None:
        check = ("<script>setTimeout(()=>{const t=document.querySelector('#log').textContent;"
                 "document.title=[t.includes('Start with Day'),document.querySelector('main').textContent.includes('Connect a calendar'),"
                 "document.documentElement.scrollWidth<=innerWidth].join()},700)</script></body>")
        html = preview.render(preview.build(empty=True)).replace("</body>", check)
        self.assertEqual(self.title(html, 390, 3000), "true,true,true")


if __name__ == "__main__":
    unittest.main()
