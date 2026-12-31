#!/usr/bin/env python3
"""Make the pictures in docs/images/ from the demo board, one scene each.

  python3 tests/board/screenshots.py            -> all scenes
  python3 tests/board/screenshots.py evening    -> only these

Everyone and everything in them is invented (see preview.py). Each scene has its
own clock, so the sky, the evening question and the notes box match the hour.
Needs Chrome; nothing is loaded from the network.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "tests"), str(REPO / "tests" / "board")]
import preview  # noqa: E402
from test_board_page import CHROME, at_hour  # noqa: E402

OUT = REPO / "docs" / "images"
OPEN = "document.querySelector(`main [data-open=\"${item('%s')}\"]`).click();"
# name -> (hour, width, height, what to do, light)
SCENES = {
    "morning": ("07:40", 1280, 1180, "", True),
    "item-phone": ("11:20", 390, 1040, OPEN % "price list", True),
    "midday": ("12:30", 1280, 1180, OPEN % "test results", False),
    "one-to-one": ("14:05", 1280, 820, "tab('people');document.querySelector('.st [data-person=\"Ines Duarte\"]').click();document.querySelector('[data-room]').click();", True),
    "work": ("15:10", 1280, 1180, "tab('work');document.querySelector('[data-area*=Dealer]').click();", True),
    "evening": ("18:10", 1280, 1300, "document.querySelector('[data-gotit]')?.click();", False),
    "note-phone": ("21:15", 390, 844, "tab('people');document.querySelector('.st [data-person=\"Oskar Blom\"]').click();document.querySelector('[data-room]').click();document.querySelector('[data-endroom]').click();document.querySelector('#log textarea').value='Oskar called. The samples come on Tuesday, and he needs two people for the test bench.';", False),
    "first-day": ("09:05", 1280, 900, "document.querySelector('#log')?.close();", True),
}


def shoot(name: str, docs: dict) -> str:
    hour, width, height, act, light = SCENES[name]
    act = ("<script>setTimeout(()=>{const item=t=>Object.values(claude.test.store.get('board/items').byId).find(i=>i.title.includes(t)).id,"
           "tab=t=>document.querySelector(`[data-tab=${t}]`).click();" + act + "document.activeElement?.blur();scrollTo(0,0)},700)</script></body>")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        html = at_hour(preview.render(docs), hour).replace("</body>", act)
        page.write_text(html.replace("<html", f"<html data-theme=\"{'light' if light else 'dark'}\"", 1), encoding="utf-8")
        size = (width, height)
        if width < 500:  # headless Chrome windows are at least 500 wide, so the phone is shown enlarged
            zoom = 500 / width
            size = (500, round(height * zoom))
            frame = Path(tmp) / "frame.html"
            frame.write_text(f"<body style='margin:0;overflow:hidden'><iframe src='page.html' style='width:{width}px;height:{height}px;border:0;"
                             f"transform:scale({zoom});transform-origin:0 0'></iframe>", encoding="utf-8")
            page = frame
        out = OUT / f"board-{name}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--allow-file-access-from-files",
                        "--force-prefers-reduced-motion", "--lang=en-US", f"--user-data-dir={tmp}/profile", f"--window-size={size[0]},{size[1]}",
                        "--virtual-time-budget=3000", f"--screenshot={out}", page.as_uri()], capture_output=True, timeout=90, check=True)
    return f"{out.relative_to(REPO)} ({out.stat().st_size // 1024} KB)"


if __name__ == "__main__":
    if not CHROME:
        sys.exit("Chrome is not installed")
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or list(SCENES)
    full, empty = preview.build(), preview.build(empty=True)
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(lambda n: shoot(n, empty if n == "first-day" else full), names):
            print(line)
