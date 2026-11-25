import sys
import time
import threading
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8765"

def server_online():
    try:
        urllib.request.urlopen(URL, timeout=2).close()
        return True
    except Exception:
        return False

if not server_online():
    sys.path.insert(0, str(BASE))
    import app as server

    threading.Thread(
        target=lambda: server.app.run(
            host="0.0.0.0",
            port=8765,
            debug=False,
            use_reloader=False,
            threaded=True
        ),
        daemon=True
    ).start()

    for _ in range(30):
        if server_online():
            break
        time.sleep(0.5)

if not server_online():
    raise RuntimeError("PulseCDC server did not start")

import webview
import pystray
from PIL import Image, ImageDraw

window = webview.create_window(
    "PulseCDC",
    URL,
    width=1440,
    height=900,
    min_size=(960, 640),
    background_color="#080b10"
)

allow_close = False
tray_icon = None

def show_window(icon=None, item=None):
    window.show()

def quit_app(icon=None, item=None):
    global allow_close
    allow_close = True
    if tray_icon:
        tray_icon.stop()
    window.destroy()

def on_closing():
    if allow_close:
        return True
    window.hide()
    return False

window.events.closing += on_closing

def create_icon():
    icon_path = BASE / "assets" / "PulseCDC.ico"
    try:
        return Image.open(icon_path).convert("RGBA").resize((64, 64))
    except Exception:
        image = Image.new("RGBA", (64, 64), (12, 16, 24, 255))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((5, 5, 59, 59), radius=14, fill=(35, 145, 220))
        draw.text((13, 21), "PC", fill="white")
        return image

menu = pystray.Menu(
    pystray.MenuItem("Открыть PulseCDC", show_window, default=True),
    pystray.Menu.SEPARATOR,
    pystray.MenuItem("Выход", quit_app)
)

tray_icon = pystray.Icon(
    "PulseCDC",
    create_icon(),
    "PulseCDC",
    menu
)

threading.Thread(target=tray_icon.run, daemon=True).start()

webview.start()