import os
import shutil
import subprocess
from pathlib import Path

BACK = "←  Back"

# label, page to open, invoke path for the shell menu
_ITEMS = {
    "main": (
        "Go",
        [
            ("Apps", "apps", None),
            ("Learn", "learn", None),
            ("Capture", "capture", None),
            ("Style", "style", None),
            ("Setup", "setup", None),
            ("Install", "install", None),
            ("Update", None, "Update"),
            ("Session", "session", None),
            ("System", "system", None),
        ],
    ),
    "learn": (
        "Learn",
        [
            ("Keybindings", None, "learn/Keybindings"),
            ("Quick Start", None, "learn/Quick Start"),
            ("Help", None, "learn/Help"),
        ],
    ),
    "capture": (
        "Capture",
        [
            ("Screenshot", None, "capture/Screenshot"),
            ("Screen Record", None, "capture/Screen Record"),
            ("Color Picker", None, "capture/Color Picker"),
        ],
    ),
    "style": (
        "Style",
        [
            ("Theme", None, "style/Theme"),
            ("Background", "wallpaper", None),
            ("Font", None, "style/Font"),
        ],
    ),
    "wallpaper": (
        "Background",
        [
            ("Select", None, "wallpaper/Select"),
            ("Random", None, "wallpaper/Random"),
        ],
    ),
    "setup": (
        "Setup",
        [
            ("Audio", None, "setup/Audio"),
            ("WiFi", None, "setup/WiFi"),
            ("Bluetooth", None, "setup/Bluetooth"),
            ("Power Profile", None, "setup/Power Profile"),
            ("Plugins", None, "setup/Plugins"),
            ("Bar order", None, "setup/Bar order"),
            ("Night Light", None, "setup/Night Light"),
            ("Display Scale", None, "setup/Display Scale"),
            ("Idle Lock", None, "setup/Idle Lock"),
            ("Ready Sound", None, "setup/Ready Sound"),
            ("Login Screen", None, "setup/Login Screen"),
            ("Add User", None, "setup/Add User"),
            ("Agent", None, "setup/Agent"),
            ("Crash capture", None, "setup/Crash capture"),
        ],
    ),
    "install": (
        "Install",
        [
            ("Package", None, "install/Package"),
            ("AUR", None, "install/AUR"),
            ("Tools", None, "install/Tools"),
            ("Remove package", None, "install/Remove package"),
        ],
    ),
    "session": (
        "Session",
        [
            ("Reload i3", None, "session/Reload i3"),
            ("Restart i3", None, "session/Restart i3"),
            ("Layout Toggle", None, "session/Layout Toggle"),
        ],
    ),
    "system": (
        "System",
        [
            ("Lock", None, "system/Lock"),
            ("Logout", None, "system/Logout"),
            ("Suspend", None, "system/Suspend"),
            ("Restart", None, "system/Restart"),
            ("Shutdown", None, "system/Shutdown"),
        ],
    ),
    "apps": ("Apps", []),
}

PARENT = {page: "main" for page in _ITEMS if page != "main"}
PARENT["wallpaper"] = "style"


def _blank():
    return {"label": "", "page": None, "invoke": None, "app": None, "target": None, "back": False}


def _row(label, page=None, invoke=None, app=None, target=None, back=False):
    item = _blank()
    item.update({
        "label": label,
        "page": page,
        "invoke": invoke,
        "app": app,
        "target": target,
        "back": back,
    })
    return item


def _identity(row):
    if row.get("back"):
        return ("back",)
    if row.get("page"):
        return ("page", row["page"])
    if row.get("app"):
        return ("app", row["app"])
    return ("invoke", row.get("invoke"))


def _entry_fields(text):
    group = None
    fields = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            if group == "Desktop Entry":
                break
            group = line[1:-1]
            continue
        if group != "Desktop Entry" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if "[" in key:
            fields.setdefault(key.split("[", 1)[0], value)
        else:
            fields[key] = value
    return fields


def _enabled(value):
    return value.casefold() in {"true", "1"}


def _tokens(value):
    return [part for part in value.replace(",", ";").split(";") if part]


def parse_desktop(text, desktop="", which=None):
    fields = _entry_fields(text)
    if _enabled(fields.get("Hidden", "")) or _enabled(fields.get("NoDisplay", "")):
        return None
    name = fields.get("Name", "").strip()
    command = fields.get("Exec", "").strip()
    if not name or not command:
        return None
    current = [part for part in (desktop or "").split(":") if part]
    only = _tokens(fields.get("OnlyShowIn", ""))
    if only and current and not (set(only) & set(current)):
        return None
    blocked = _tokens(fields.get("NotShowIn", ""))
    if blocked and current and (set(blocked) & set(current)):
        return None
    tryexec = fields.get("TryExec", "").strip()
    if tryexec:
        finder = which or shutil.which
        if finder(tryexec) is None:
            return None
    return {"name": name, "exec": command}


def list_apps(directories, desktop="", which=None):
    found = {}
    for directory in directories:
        path = Path(directory)
        if not path.is_dir():
            continue
        for desktop_file in sorted(path.glob("*.desktop")):
            if not desktop_file.is_file() or desktop_file.stem in found:
                continue
            try:
                text = desktop_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            parsed = parse_desktop(text, desktop=desktop, which=which)
            if parsed is None:
                continue
            parsed["id"] = desktop_file.stem
            parsed["path"] = str(desktop_file)
            found[parsed["id"]] = parsed
    apps = sorted(found.values(), key=lambda item: (item["name"].casefold(), item["id"]))
    counts = {}
    for app in apps:
        counts[app["name"]] = counts.get(app["name"], 0) + 1
    for app in apps:
        if counts[app["name"]] > 1:
            app["name"] = f"{app['name']} ({app['id']})"
    return apps


def _children(page, apps, addons):
    if page == "apps":
        return [
            _row(app["name"], app=app["id"], target=app.get("path"))
            for app in apps
        ]
    rows = []
    for label, child, invoke in _ITEMS[page][1]:
        rows.append(_row(label, page=child, invoke=invoke))
    for parent, label in addons:
        if parent != page or not label:
            continue
        invoke = label if page == "main" else f"{page}/{label}"
        rows.append(_row(label, invoke=invoke))
    return rows


def _flatten(apps, addons):
    found = []

    def visit(page, prefix):
        for row in _children(page, apps, addons):
            path = prefix + (row["label"],)
            found.append({**row, "path": path})
            if row["page"]:
                visit(row["page"], path)

    visit("main", ())
    return found


def rows(page, apps, addons):
    if page not in _ITEMS:
        page = "main"
    apps = apps or []
    addons = addons or []
    top = []
    shown = set()
    for row in _children(page, apps, addons):
        top.append(dict(row))
        shown.add(_identity(row))
    if page != "main":
        top.append(_row(BACK, back=True))
    for entry in _flatten(apps, addons):
        ident = _identity(entry)
        if ident in shown or entry.get("page") == page:
            continue
        shown.add(ident)
        item = dict(entry)
        item["label"] = " / ".join(entry["path"])
        top.append(item)
    return top


def filter_rows(listed, query):
    needle = (query or "").casefold().strip()
    if not needle:
        return list(listed)
    return [row for row in listed if needle in row["label"].casefold()]


def run(choose, page="main", apps=None, addons=None, act=None):
    apps = apps or []
    addons = addons or []
    if page not in _ITEMS:
        page = "main"
    while True:
        listed = rows(page, apps, addons)
        choice = choose(_ITEMS[page][0], [row["label"] for row in listed])
        if not choice:
            if page == "main":
                return None
            page = PARENT[page]
            continue
        row = next((item for item in listed if item["label"] == choice), None)
        if row is None or row.get("back"):
            if row is None or page == "main":
                return None
            page = PARENT[page]
            continue
        if row.get("page"):
            page = row["page"]
            continue
        if act is not None:
            act(row)
        return row


def theme_path(home, up_root):
    user = Path(home) / ".config" / "rofi" / "theme.rasi"
    if user.is_file():
        return user
    stock = Path(up_root) / "configs" / "rofi" / "theme.rasi"
    if stock.is_file():
        return stock
    return None


def rofi_command(title, theme):
    command = ["rofi", "-dmenu", "-i", "-p", title, "-kb-cancel", "Escape"]
    if theme is not None:
        command.extend(["-theme", str(theme)])
    return command


def launch_argv(app, have_dex):
    if have_dex:
        return ["dex", app["path"]]
    return ["gtk-launch", app["id"]]


def invoke_argv(script, invoke):
    return [script, "--invoke", invoke]


def page_from_args(argv):
    page = "main"
    args = list(argv or [])
    index = 0
    while index < len(args):
        if args[index] == "--page" and index + 1 < len(args):
            page = args[index + 1]
            index += 2
            continue
        index += 1
    if page not in _ITEMS:
        return "main"
    return page


def application_dirs(home=None, data_dirs=None):
    root = Path(home) if home is not None else Path.home()
    raw = data_dirs if data_dirs is not None else os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    folders = [root / ".local/share/applications"]
    for entry in str(raw).split(":"):
        if entry:
            folders.append(Path(entry) / "applications")
    return folders


def parse_addons(text):
    found = []
    for line in text.splitlines():
        if "\t" not in line:
            continue
        parent, label = line.split("\t", 1)
        parent = parent.strip()
        label = label.strip()
        if parent in _ITEMS and parent != "apps" and label:
            found.append((parent, label))
    return found


def load_addons(script=None):
    path = Path(script or os.environ.get("UP_SYSTEM_MENU", "/usr/local/share/up/configs/scripts/system-menu.sh"))
    if not path.is_file():
        return []
    completed = subprocess.run([str(path), "--addon-index"], text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        return []
    return parse_addons(completed.stdout)


def main(argv=None):
    import sys
    page = page_from_args(sys.argv[1:] if argv is None else argv)
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    apps = list_apps(application_dirs(), desktop=desktop)
    addons = load_addons()
    up_root = Path(os.environ.get("UP_ROOT", "/usr/local/share/up"))
    theme = theme_path(Path.home(), up_root)
    script = os.environ.get("UP_SYSTEM_MENU", str(up_root / "configs/scripts/system-menu.sh"))
    have_dex = shutil.which("dex") is not None

    def choose(title, options):
        if not options:
            return None
        completed = subprocess.run(
            rofi_command(title, theme),
            input="\n".join(options) + "\n",
            text=True,
            capture_output=True,
            check=False,
        )
        if completed.returncode != 0:
            return None
        return completed.stdout.strip() or None

    def act(row):
        if row.get("app"):
            command = launch_argv({"id": row["app"], "path": row.get("target") or ""}, have_dex)
        elif row.get("invoke"):
            command = invoke_argv(script, row["invoke"])
        else:
            return
        subprocess.Popen(command, start_new_session=True)

    run(choose, page=page, apps=apps, addons=addons, act=act)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
