
import json
from functools import partial
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
SETTINGS_FILE = BASE / "control_settings.json"

DEFAULTS = {
    "phone_enabled": True,
    "refresh_interval": 2500
}


def load_settings():
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return {**DEFAULTS, **data}
    except Exception:
        return DEFAULTS.copy()


def save_settings(data):
    SETTINGS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=4),
        encoding="utf-8"
    )


def create_icon():
    image = Image.new("RGB", (64, 64), (25, 35, 55))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 56, 56), radius=12, fill=(35, 145, 220))
    draw.text((18, 19), "PC", fill="white")
    return image


def toggle_phone(icon, item):
    settings = load_settings()
    settings["phone_enabled"] = not settings["phone_enabled"]
    save_settings(settings)
    icon.menu = build_menu(icon)
    icon.update_menu()


def set_interval(icon, item, value):
    settings = load_settings()
    settings["refresh_interval"] = value
    save_settings(settings)
    icon.menu = build_menu(icon)
    icon.update_menu()


def on_exit(icon, item):
    icon.stop()


def build_menu(icon):
    settings = load_settings()
    enabled = settings["phone_enabled"]
    interval = settings["refresh_interval"]

    intervals = [
        (1000, "1 секунда"),
        (2500, "2,5 секунды"),
        (5000, "5 секунд"),
        (10000, "10 секунд"),
        (30000, "30 секунд")
    ]

    return pystray.Menu(
        pystray.MenuItem(
            "Передача на телефон: " + ("ВКЛ" if enabled else "ВЫКЛ"),
            toggle_phone,
            checked=lambda item: load_settings()["phone_enabled"]
        ),
        pystray.MenuItem(
            "Интервал обновления",
            pystray.Menu(
                *[
                    pystray.MenuItem(
                        label,
                        partial(set_interval, value=value),
                        checked=lambda item, v=value: load_settings()["refresh_interval"] == v,
                        radio=True
                    )
                    for value, label in intervals
                ]
            )
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Выход", on_exit)
    )


icon = pystray.Icon(
    "PulseCDC",
    create_icon(),
    "PulseCDC",
    menu=build_menu(None)
)

icon.run()
