from flask import Flask, jsonify, render_template, request, send_from_directory, send_file
import io
import psutil, socket, time, secrets, ctypes, subprocess, json
from pathlib import Path
import os, re, urllib.request, sys

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
BASE = Path(__file__).resolve().parent
TOKEN_FILE = BASE / "control_token.txt"
if TOKEN_FILE.exists():
    TOKEN = TOKEN_FILE.read_text(encoding="utf-8").strip()
else:
    TOKEN = secrets.token_urlsafe(12)
    TOKEN_FILE.write_text(TOKEN, encoding="utf-8")
if not TOKEN:
    raise RuntimeError("Control token is empty")
last_net = None
last_time = None

DEFAULT_APPS = [
    {"name": "РџСЂРѕРІРѕРґРЅРёРє", "path": "explorer.exe", "args": []},
    {"name": "Р‘Р»РѕРєРЅРѕС‚", "path": "notepad.exe", "args": []},
    {"name": "РљР°Р»СЊРєСѓР»СЏС‚РѕСЂ", "path": "calc.exe", "args": []},
]
APPS_FILE = BASE / "apps.json"
SETTINGS_FILE = BASE / "control_settings.json"

def load_control_settings():
    defaults = {"phone_enabled": True, "refresh_interval": 2500}
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return {**defaults, **data}
    except Exception:
        return defaults

def save_control_settings(data):
    SETTINGS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=4),
        encoding="utf-8"
    )

def load_apps():
    if not APPS_FILE.exists():
        APPS_FILE.write_text(json.dumps(DEFAULT_APPS, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        data = json.loads(APPS_FILE.read_text(encoding="utf-8"))
        return [x for x in data if isinstance(x, dict) and x.get("name") and x.get("path")]
    except Exception:
        return DEFAULT_APPS

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 80))
        return s.getsockname()[0]
    except OSError:
        return "РќРµ СѓРґР°Р»РѕСЃСЊ РѕРїСЂРµРґРµР»РёС‚СЊ"
    finally:
        s.close()

def gpu_stats():
    try:
        import pynvml
        pynvml.nvmlInit()
        h = pynvml.nvmlDeviceGetHandleByIndex(0)
        name = pynvml.nvmlDeviceGetName(h)
        if isinstance(name, bytes): name = name.decode(errors="replace")
        u, m = pynvml.nvmlDeviceGetUtilizationRates(h), pynvml.nvmlDeviceGetMemoryInfo(h)
        try: temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
        except Exception: temp = None
        try:
            import time
            _, samples = pynvml.nvmlDeviceGetSamples(
                h, pynvml.NVML_TOTAL_POWER_SAMPLES, 0
            )
            now_us = time.time_ns() // 1000
            fresh = [
                s.sampleValue.uiVal
                for s in samples
                if 0 <= now_us - s.timeStamp <= 5_000_000
            ]
            power = round(sum(fresh) / len(fresh) / 1000, 1) if fresh else None
        except Exception:
            power = None
        return {"available": True, "name": name, "usage": int(u.gpu),
                "memory_used": round(m.used/1024**3,1), "memory_total": round(m.total/1024**3,1),
                "temperature": temp, "power": power}
    except Exception as e:
        return {"available": False, "error": str(e)}


def _sensor_number(value):
    """Extract a numeric reading from LHM values such as '62.5 В°C' or '1082 RPM'."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(value).replace("\u00a0", " "))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def hardware_sensors():
    """Read the local JSON endpoint exposed by the headless sensor service."""
    endpoint = os.environ.get("LHM_URL", "http://127.0.0.1:18085/data.json")
    result = {
        "available": False,
        "cpu_temp": None,
        "cpu_frequency": None,
        "cpu_power": None,
        "fans": [],
        "note": "Р¤РѕРЅРѕРІР°СЏ СЃР»СѓР¶Р±Р° РґР°С‚С‡РёРєРѕРІ РЅРµ Р·Р°РїСѓС‰РµРЅР°. РЈСЃС‚Р°РЅРѕРІРё PC Command Center Sensor Service."
    }
    try:
        req = urllib.request.Request(endpoint, headers={"User-Agent": "PC-Command-Center/4.0"})
        with urllib.request.urlopen(req, timeout=1.5) as response:
            tree = json.loads(response.read().decode("utf-8-sig"))

        cpu_temps = []
        cpu_clocks = []
        cpu_powers = []
        fans = []

        def walk(node, parents=()):
            if isinstance(node, list):
                for child in node:
                    walk(child, parents)
                return
            if not isinstance(node, dict):
                return

            label = str(node.get("text", node.get("name", node.get("Text", node.get("Name", ""))))).strip()
            sensor_type = str(node.get("type", node.get("sensorType", node.get("Type", node.get("SensorType", ""))))).lower()
            value = _sensor_number(node.get("value", node.get("Value")))
            path = parents + ((label,) if label else ())
            path_text = " / ".join(path).lower()

            if value is not None and sensor_type == "temperature":
                # Only take readings belonging to the actual CPU device subtree.
                cpu_branch = any(
                    "intel core i7-9700k" in part.lower() or "cpu" == part.lower()
                    for part in parents
                )
                if cpu_branch and value > 0:
                    cpu_temps.append((label, value))

            cpu_branch = any(
                "intel core i7-9700k" in part.lower() or part.lower() == "cpu"
                for part in parents
            )
            if value is not None and sensor_type == "clock" and label.lower().startswith("cpu core #") and cpu_branch:
                cpu_clocks.append(value)
            if value is not None and sensor_type == "power" and label.lower() == "cpu package" and cpu_branch:
                cpu_powers.append(value)

            if value is not None and sensor_type == "fan" and value >= 0:
                # Keep motherboard fan channels; ignore unrelated non-fan nodes.
                fans.append({"name": label or "Fan", "rpm": round(value)})

            children = node.get("children", node.get("Children", []))
            if isinstance(children, (list, dict)):
                walk(children, path)

        walk(tree)

        if cpu_temps:
            # Prefer package/average readings; otherwise use the hottest CPU core sensor.
            preferred = [
                (name, value) for name, value in cpu_temps
                if "package" in name.lower() or "core average" in name.lower()
            ]
            chosen = preferred[0][1] if preferred else max(value for _, value in cpu_temps)
            result["cpu_temp"] = round(chosen, 1)

        if cpu_clocks:
            result["cpu_frequency"] = round(sum(cpu_clocks) / len(cpu_clocks))
        if cpu_powers:
            result["cpu_power"] = round(cpu_powers[-1], 1)

        # Remove duplicate fan labels/readings while preserving order.
        seen = set()
        unique_fans = []
        for fan in fans:
            key = (fan["name"], fan["rpm"])
            if key not in seen:
                seen.add(key)
                unique_fans.append(fan)

        result.update({
            "available": True,
            "fans": unique_fans,
            "note": "Р”Р°РЅРЅС‹Рµ С„РѕРЅРѕРІРѕР№ СЃР»СѓР¶Р±С‹ РґР°С‚С‡РёРєРѕРІ В· " + endpoint
        })
        if result["cpu_temp"] is None:
            result["note"] = "LibreHardwareMonitor РїРѕРґРєР»СЋС‡С‘РЅ, РЅРѕ РґР°С‚С‡РёРєРё С‚РµРјРїРµСЂР°С‚СѓСЂС‹ CPU РЅРµ РЅР°Р№РґРµРЅС‹ РІ РµРіРѕ РґРµСЂРµРІРµ."
        return result

    except Exception as e:
        result["note"] = (
            "РќРµС‚ СЃРІСЏР·Рё СЃ С„РѕРЅРѕРІРѕР№ СЃР»СѓР¶Р±РѕР№ РґР°С‚С‡РёРєРѕРІ. РџСЂРѕРІРµСЂСЊ, С‡С‚Рѕ PC Command Center Sensor Service Р·Р°РїСѓС‰РµРЅР°. "
            + str(e)[:120]
        )
        return result

@app.route("/")
def home():
    return render_template("index.html", ip=lan_ip())

@app.get("/manifest.json")
def manifest():
    return send_from_directory(BASE, "manifest.json", mimetype="application/manifest+json")

@app.get("/service-worker.js")
def service_worker():
    response = send_from_directory(BASE, "service-worker.js", mimetype="application/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response

@app.route("/api/stats")
def stats():
    global last_net, last_time
    user_agent = request.headers.get("User-Agent", "")
    is_phone = "Android" in user_agent
    settings = load_control_settings()

    if is_phone and not settings.get("phone_enabled", True):
        return jsonify({"paused": True})

    cpu = psutil.cpu_percent(interval=.12)
    mem = psutil.virtual_memory()
    freq = psutil.cpu_freq()
    net = psutil.net_io_counters()
    now = time.time()
    down = up = 0
    if last_net is not None:
        dt = max(now-last_time, .001)
        down = max(0, net.bytes_recv-last_net.bytes_recv)/dt/1024**2
        up = max(0, net.bytes_sent-last_net.bytes_sent)/dt/1024**2
    last_net, last_time = net, now

    disks = []
    for p in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(p.mountpoint)
            disks.append({"name": p.device or p.mountpoint, "mount": p.mountpoint,
                          "used": round(u.used/1024**3,1), "total": round(u.total/1024**3,1),
                          "percent": u.percent})
        except (PermissionError, OSError):
            pass

    sensors = hardware_sensors()
    gpu = gpu_stats()

    payload = {
        "refresh_interval": settings.get("refresh_interval", 2500),
        "cpu": {
            "usage": cpu,
            "frequency": sensors.get("cpu_frequency") if sensors.get("cpu_frequency") is not None else (round(freq.current) if freq else None),
            "power": sensors.get("cpu_power"),
            "cores": psutil.cpu_count(logical=False),
            "threads": psutil.cpu_count(logical=True)
        },
        "memory": {"used": round(mem.used/1024**3,1), "total": round(mem.total/1024**3,1), "percent": mem.percent},
        "disks": disks,
        "network": {"down": round(down,2), "up": round(up,2)},
        "gpu": gpu,
        "sensors": sensors
    }

    # ????????? ?????? ????? ??? Android. ?????? ?? ?? ????????.
    selected = settings.get("phone_sensors")
    if is_phone and isinstance(selected, list):
        selected = set(selected)

        if "cpu_usage" not in selected:
            payload["cpu"]["usage"] = 0
        if "cpu_temp" not in selected:
            payload["sensors"]["cpu_temp"] = None
        if "cpu_frequency" not in selected:
            payload["cpu"]["frequency"] = None
        if "cpu_power" not in selected:
            payload["cpu"]["power"] = None
            payload["sensors"]["cpu_power"] = None

        if "gpu_usage" not in selected:
            payload["gpu"]["usage"] = 0
        if "gpu_temperature" not in selected:
            payload["gpu"]["temperature"] = None
        if "gpu_power" not in selected:
            payload["gpu"]["power"] = None
        if "gpu_memory" not in selected:
            payload["gpu"]["memory_used"] = 0
            payload["gpu"]["memory_total"] = 0

        if "ram" not in selected:
            payload["memory"] = {"used": 0, "total": 0, "percent": 0}
        if "network" not in selected:
            payload["network"] = {"down": 0, "up": 0}
        if "disks" not in selected:
            payload["disks"] = []

        fans = payload["sensors"].get("fans", [])
        payload["sensors"]["fans"] = [
            fan for i, fan in enumerate(fans)
            if f"fan_{i}" in selected
        ]

    return jsonify(payload)

def media_key(vk):
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


def desktop_local_only():
    return request.remote_addr in ("127.0.0.1", "::1")

@app.get("/api/desktop/connection")
def desktop_connection():
    if not desktop_local_only():
        return jsonify(ok=False, error="Доступ только с этого ПК"), 403
    ip = lan_ip()
    return jsonify(ip=ip, address=f"http://{ip}:8765", token=TOKEN,
                   url=f"http://{ip}:8765/#token={TOKEN}")

@app.get("/api/desktop/qr.png")
def desktop_qr():
    if not desktop_local_only():
        return jsonify(ok=False), 403
    import qrcode
    url = f"http://{lan_ip()}:8765/#token={TOKEN}"
    image = qrcode.make(url)
    output = io.BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return send_file(output, mimetype="image/png")

@app.get("/api/mobile/qr.png")
def mobile_pulse_qr():
    if not desktop_local_only():
        return jsonify(ok=False, error="?????? ?????? ? ????? ??"), 403
    import qrcode
    url = "https://github.com/ilyaschbnd-design/PULSE-Releases/releases/latest"
    image = qrcode.make(url)
    output = io.BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return send_file(output, mimetype="image/png")


@app.route("/api/desktop/settings", methods=["GET", "POST"])
def desktop_settings():
    if not desktop_local_only():
        return jsonify(ok=False, error="?????? ?????? ? ????? ??"), 403

    settings = load_control_settings()

    if request.method == "POST":
        data = request.get_json(silent=True) or {}

        if "phone_enabled" in data:
            settings["phone_enabled"] = bool(data["phone_enabled"])

        if "refresh_interval" in data:
            try:
                interval = int(data["refresh_interval"])
                if interval not in (500, 1000, 2500, 5000, 10000):
                    raise ValueError()
                settings["refresh_interval"] = interval
            except (TypeError, ValueError):
                return jsonify(ok=False, error="???????????? ????????"), 400

        if "phone_sensors" in data:
            value = data["phone_sensors"]
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                return jsonify(ok=False, error="???????????? ?????? ????????"), 400
            settings["phone_sensors"] = list(dict.fromkeys(value))

        save_control_settings(settings)

    static_options = [
        {"id": "cpu_usage", "name": "CPU \u2014 \u0417\u0430\u0433\u0440\u0443\u0437\u043a\u0430"},
        {"id": "cpu_temp", "name": "CPU \u2014 \u0422\u0435\u043c\u043f\u0435\u0440\u0430\u0442\u0443\u0440\u0430"},
        {"id": "cpu_frequency", "name": "CPU \u2014 \u0427\u0430\u0441\u0442\u043e\u0442\u0430"},
        {"id": "cpu_power", "name": "CPU \u2014 \u041c\u043e\u0449\u043d\u043e\u0441\u0442\u044c"},
        {"id": "gpu_usage", "name": "GPU \u2014 \u0417\u0430\u0433\u0440\u0443\u0437\u043a\u0430"},
        {"id": "gpu_temperature", "name": "GPU \u2014 \u0422\u0435\u043c\u043f\u0435\u0440\u0430\u0442\u0443\u0440\u0430"},
        {"id": "gpu_power", "name": "GPU \u2014 \u041c\u043e\u0449\u043d\u043e\u0441\u0442\u044c"},
        {"id": "gpu_memory", "name": "GPU \u2014 \u0412\u0438\u0434\u0435\u043e\u043f\u0430\u043c\u044f\u0442\u044c"},
        {"id": "ram", "name": "\u041e\u043f\u0435\u0440\u0430\u0442\u0438\u0432\u043d\u0430\u044f \u043f\u0430\u043c\u044f\u0442\u044c"},
        {"id": "network", "name": "\u0421\u0435\u0442\u0435\u0432\u043e\u0439 \u0442\u0440\u0430\u0444\u0438\u043a"},
        {"id": "disks", "name": "\u041d\u0430\u043a\u043e\u043f\u0438\u0442\u0435\u043b\u0438"}
    ]

    fans = hardware_sensors().get("fans", [])
    fan_options = [
        {"id": f"fan_{i}", "name": "\u0412\u0435\u043d\u0442\u0438\u043b\u044f\u0442\u043e\u0440 \u2014 " + str(f.get("name") or f"Fan {i+1}")}
        for i, f in enumerate(fans)
    ]
    options = static_options + fan_options

    selected = settings.get("phone_sensors")
    if not isinstance(selected, list):
        selected = [x["id"] for x in options]

    return jsonify(
        ok=True,
        phone_enabled=settings.get("phone_enabled", True),
        refresh_interval=settings.get("refresh_interval", 2500),
        phone_sensors=selected,
        sensor_options=options
    )
@app.post("/api/action")
def action():
    data = request.get_json(silent=True) or {}
    if not secrets.compare_digest(str(data.get("token","")), TOKEN):
        return jsonify(ok=False,error="РќРµРІРµСЂРЅС‹Р№ РєРѕРґ РґРѕСЃС‚СѓРїР°"),403
    a = data.get("action")
    try:
        if a == "lock": ctypes.windll.user32.LockWorkStation()
        elif a == "sleep": ctypes.windll.powrprof.SetSuspendState(False, True, False)
        elif a == "shutdown": subprocess.Popen(["shutdown","/s","/t","30"], creationflags=0x08000000)
        elif a == "restart": subprocess.Popen(["shutdown","/r","/t","30"], creationflags=0x08000000)
        elif a == "cancel_power": subprocess.Popen(["shutdown","/a"], creationflags=0x08000000)
        elif a == "vol_up": media_key(0xAF)
        elif a == "vol_down": media_key(0xAE)
        elif a == "mute": media_key(0xAD)
        elif a == "play_pause": media_key(0xB3)
        elif a == "next": media_key(0xB0)
        elif a == "previous": media_key(0xB1)
        else: return jsonify(ok=False,error="РќРµРёР·РІРµСЃС‚РЅР°СЏ РєРѕРјР°РЅРґР°"),400
        return jsonify(ok=True,message="РљРѕРјР°РЅРґР° РѕС‚РїСЂР°РІР»РµРЅР°")
    except Exception as e:
        return jsonify(ok=False,error=str(e)),500

@app.get("/api/apps")
def apps():
    return jsonify([{"id": i, "name": x["name"]} for i,x in enumerate(load_apps())])

@app.post("/api/launch")
def launch():
    data = request.get_json(silent=True) or {}
    if not secrets.compare_digest(str(data.get("token","")), TOKEN):
        return jsonify(ok=False,error="РќРµРІРµСЂРЅС‹Р№ РєРѕРґ РґРѕСЃС‚СѓРїР°"),403
    try: idx = int(data.get("id"))
    except (TypeError, ValueError): return jsonify(ok=False,error="РќРµРІРµСЂРЅС‹Р№ РЅРѕРјРµСЂ РїСЂРёР»РѕР¶РµРЅРёСЏ"),400
    items = load_apps()
    if idx < 0 or idx >= len(items): return jsonify(ok=False,error="РџСЂРёР»РѕР¶РµРЅРёРµ РЅРµ РЅР°Р№РґРµРЅРѕ"),404
    item = items[idx]
    try:
        subprocess.Popen([str(item["path"]), *[str(a) for a in item.get("args", [])]],
                         cwd=str(item.get("cwd") or BASE), shell=False,
                         creationflags=0x08000000)
        return jsonify(ok=True,message="Р—Р°РїСѓСЃРє: " + item["name"])
    except Exception as e:
        return jsonify(ok=False,error=str(e)),400


@app.get("/api/about")
def about():
    import platform
    gpu = gpu_stats()
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            cpu_name = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except Exception:
        cpu_name = os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor() or "Не определён"
    return jsonify({
        "pc_name": socket.gethostname(),
        "os": platform.platform(),
        "cpu": cpu_name,
        "gpu": gpu.get("name", "Не определена"),
        "ip": lan_ip()
    })

@app.get("/api/github/check")
def github_check():
    import datetime
    token_candidates = [
        Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "PulseCDC" / "github_token.txt",
        BASE / "github_token.txt",
        Path(sys.executable).resolve().parent / "github_token.txt",
    ]
    token_path = next((p for p in token_candidates if p.is_file()), token_candidates[0])
    if not token_path.exists():
        return jsonify(ok=False, error="Файл GitHub-токена не найден"), 500
    token = token_path.read_text(encoding="utf-8-sig").strip()
    if not token:
        return jsonify(ok=False, error="GitHub-токен пуст"), 500
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "PC-Command-Center"
    }
    def github_get(url):
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    try:
        base_url = "https://api.github.com/repos/ilyaschbnd-design/PC-Command-Center-Android"
        commit_data = github_get(base_url + "/commits/main")
        runs_data = github_get(base_url + "/actions/runs?per_page=1")
        commit = commit_data.get("commit", {})
        author = commit.get("author", {})
        runs = runs_data.get("workflow_runs", [])
        latest_run = runs[0] if runs else {}
        return jsonify(
            ok=True,
            commit={
                "sha": commit_data.get("sha", "")[:7],
                "message": commit.get("message", "").splitlines()[0],
                "date": author.get("date", ""),
                "url": commit_data.get("html_url", "")
            },
            build={
                "status": latest_run.get("status", "unknown"),
                "conclusion": latest_run.get("conclusion"),
                "run_number": latest_run.get("run_number"),
                "url": latest_run.get("html_url", "")
            }
        )
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 502
if __name__ == "__main__":
    ip = lan_ip()
    print("\nPC COMMAND CENTER v4.0")
    print("РќР° РџРљ: http://127.0.0.1:8765")
    pair_url = f"http://{ip}:8765/#token={TOKEN}"
    print("\nР‘Р«РЎРўР РћР• РџРћР”РљР›Р®Р§Р•РќРР• РўР•Р›Р•Р¤РћРќРђ")
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(pair_url)
        qr.make(fit=True)
        print("РћС‚СЃРєР°РЅРёСЂСѓР№ QR-РєРѕРґ РєР°РјРµСЂРѕР№ С‚РµР»РµС„РѕРЅР° вЂ” РєРѕРґ СѓРїСЂР°РІР»РµРЅРёСЏ СЃРѕС…СЂР°РЅРёС‚СЃСЏ Р°РІС‚РѕРјР°С‚РёС‡РµСЃРєРё:\n")
        qr.print_ascii(out=sys.stdout, invert=True)
    except Exception as exc:
        print("РќРµ СѓРґР°Р»РѕСЃСЊ СЃРѕР·РґР°С‚СЊ QR-РєРѕРґ:", exc)
    print(f"\nРђРґСЂРµСЃ РїР°РЅРµР»Рё: http://{ip}:8765")
    print(f"РљРћР” Р”Р›РЇ Р РЈР§РќРћР“Рћ Р’Р’РћР”Рђ: {TOKEN}")
    print("РўРѕР»СЊРєРѕ РґРѕРјР°С€РЅСЏСЏ СЃРµС‚СЊ. РќРµ РїСЂРѕР±СЂР°СЃС‹РІР°Р№ РїРѕСЂС‚ РІ РёРЅС‚РµСЂРЅРµС‚. Ctrl+C вЂ” РѕСЃС‚Р°РЅРѕРІРєР°.\n")
    app.run(host="0.0.0.0", port=8765, debug=False)


