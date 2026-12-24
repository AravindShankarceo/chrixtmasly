"""Renders the 1200x630 social preview images with the same artwork code the site uses.
Needs: pip install playwright && playwright install chromium. Run again after editing themes."""
import base64, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.themes import THEMES  # noqa: E402

art = (ROOT / "static/art.js").read_text()
# expose the internal painter for this build step only
art = art.replace("window.Xmas = {", "window.__bg = background; window.Xmas = {")
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.set_content("<canvas id=c width=1200 height=630></canvas>")
    page.add_script_tag(content=art)
    for t in THEMES:
        data = page.evaluate("""t => { const k = document.getElementById('c'), c = k.getContext('2d');
          window.__bg(c, 1200, 630, t, {}); 
          const g = c.createRadialGradient(600, 300, 0, 600, 300, 520); g.addColorStop(0, 'rgba(0,0,0,.5)'); g.addColorStop(1, 'rgba(0,0,0,0)');
          c.fillStyle = g; c.fillRect(0, 0, 1200, 630); c.textAlign = 'center'; c.fillStyle = '#fff'; c.shadowColor = '#0009'; c.shadowBlur = 16;
          c.font = 'bold 92px Georgia, serif'; c.fillText('Merry Christmas', 600, 290);
          c.font = '40px Georgia, serif'; c.fillText('A surprise is waiting for you', 600, 370); c.shadowBlur = 0;
          return k.toDataURL('image/jpeg', 0.86); }""", t)
        (ROOT / f"static/og/{t['id']}.jpg").write_bytes(base64.b64decode(data.split(",")[1]))
    b.close()
print("rendered", len(THEMES))
