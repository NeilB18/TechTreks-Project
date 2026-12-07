"""Render the deck to PNGs with headless Chrome. The deck must be served over http first
(in the Trip Bot repo: `cd web && npm run dev`, then it lives at localhost:3000/deck/index.html).
Override the address with DECK_URL=... and the browser with CHROME=...

  python render.py                 every slide, complete      -> scripts/deck-render/slide-NN.png
  python render.py 10:0 10:2 10:5  slide 10 after 0, 2, 5 clicks -> scripts/deck-render/slide-10-k2.png ...
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

CANDIDATES = [os.environ.get("CHROME", ""),
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              shutil.which("google-chrome") or "", shutil.which("chromium") or ""]
CHROME = next(c for c in CANDIDATES if c and os.path.exists(c))
BASE = os.environ.get("DECK_URL", "http://localhost:3000/deck/index.html")
OUT = pathlib.Path(__file__).resolve().parent / "deck-render"
OUT.mkdir(exist_ok=True)
(OUT / ".gitignore").write_text("*\n")   # keep renders out of git
PROFILE = tempfile.mkdtemp(prefix="tripbot-render-")


def shot(n, k=None):
    url = f"{BASE}?static#/{n}" if k is None else f"{BASE}?static&step={k}#/{n}"
    name = f"slide-{n:02d}.png" if k is None else f"slide-{n:02d}-k{k}.png"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--user-data-dir={PROFILE}", "--window-size=1920,1080",
                    "--virtual-time-budget=6000", f"--screenshot={OUT / name}", url],
                   check=True, capture_output=True, timeout=60)
    print(name)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        for n in range(1, 16):
            shot(n)
    for a in args:
        n, _, k = a.partition(":")
        shot(int(n), int(k) if k else None)
