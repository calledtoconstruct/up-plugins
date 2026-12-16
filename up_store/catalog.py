import json
import re
from pathlib import Path

ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
BAR_CARD_ROLES = {"date", "volume", "weather", "world-clock", "battery"}
BAR_MODULE_ROLES = {"cpu", "memory", "filesystem", "network"}
BAR_ROLES = BAR_CARD_ROLES | BAR_MODULE_ROLES
TOOL_ROLES = {"monitors", "lock", "notifications", "power", "ai-usage", "menu"}
ROLES = BAR_ROLES | TOOL_ROLES


class StoreError(Exception):
    pass


def _need_text(item, key, pattern=None):
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise StoreError(f"plugin entry needs {key}")
    if pattern is not None and pattern.fullmatch(value) is None:
        raise StoreError(f"plugin {key} is not valid: {value}")
    return value


def validate_entry(item):
    if not isinstance(item, dict):
        raise StoreError("plugin entry is not an object")
    plugin_id = _need_text(item, "id", ID_RE)
    role = _need_text(item, "role", ID_RE)
    if role not in ROLES:
        raise StoreError(f"{plugin_id} has an unknown role")
    return {
        "id": plugin_id,
        "name": _need_text(item, "name"),
        "summary": _need_text(item, "summary"),
        "version": _need_text(item, "version", VERSION_RE),
        "role": role,
    }


def load_catalog(source: Path):
    path = source / "catalog.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise StoreError(f"cannot read the catalog: {error}") from error
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("plugins"), list):
        raise StoreError("catalog is not version 1")
    seen = set()
    plugins = []
    for item in data["plugins"]:
        entry = validate_entry(item)
        if entry["id"] in seen:
            raise StoreError(f"duplicate plugin {entry['id']}")
        seen.add(entry["id"])
        plugins.append(entry)
    return plugins


def _entry_name(plugin_id, value):
    if not isinstance(value, str) or not value or value.startswith(".") or "/" in value or "\\" in value:
        raise StoreError(f"{plugin_id} needs an entry file")
    return value


def _read_card(directory: Path, plugin_id, role, raw):
    if role not in BAR_ROLES:
        raise StoreError(f"{plugin_id} is not a bar card")
    if not isinstance(raw, dict):
        raise StoreError(f"{plugin_id} needs an upquick slot")
    slot = raw.get("slot")
    if slot != role:
        raise StoreError(f"{plugin_id} slot does not match its role")
    entry_name = _entry_name(plugin_id, raw.get("entry", "main.js"))
    listed = directory / "upquick.json"
    try:
        card = json.loads(listed.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise StoreError(f"{plugin_id} is missing upquick.json") from error
    if card.get("id") != plugin_id or card.get("slot") != slot:
        raise StoreError(f"{plugin_id} does not match upquick.json")
    if card.get("entry", "main.js") != entry_name:
        raise StoreError(f"{plugin_id} entry does not match upquick.json")
    if not (directory / entry_name).is_file():
        raise StoreError(f"{plugin_id} is missing {entry_name}")
    return {"slot": slot, "entry": entry_name}


def _read_module(plugin_id, role, raw):
    if not isinstance(raw, dict):
        raise StoreError(f"{plugin_id} needs a bar slot")
    slot = raw.get("slot")
    if slot != role:
        raise StoreError(f"{plugin_id} slot does not match its role")
    return {"slot": slot}


def read_manifest(directory: Path):
    path = directory / "manifest.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise StoreError(f"cannot read {path}: {error}") from error
    entry = validate_entry(data)
    card = data.get("upquick")
    bin_name = data.get("bin")
    entry["bar"] = None
    if entry["role"] in BAR_CARD_ROLES:
        if bin_name is not None:
            raise StoreError(f"{entry['id']} is a bar card and has no command")
        entry["upquick"] = _read_card(directory, entry["id"], entry["role"], card)
        entry["bin"] = ""
    elif entry["role"] in BAR_MODULE_ROLES:
        if bin_name is not None or card is not None:
            raise StoreError(f"{entry['id']} is a bar item and has no command")
        entry["upquick"] = None
        entry["bar"] = _read_module(entry["id"], entry["role"], data.get("bar"))
        entry["bin"] = ""
    else:
        if card is not None or data.get("bar") is not None:
            raise StoreError(f"{entry['id']} is not a bar item")
        if not isinstance(bin_name, str) or re.fullmatch(r"up-[a-z][a-z0-9-]{0,31}", bin_name) is None:
            raise StoreError(f"{entry['id']} needs a bin name")
        if not (directory / bin_name).is_file():
            raise StoreError(f"{entry['id']} is missing {bin_name}")
        entry["upquick"] = None
        entry["bin"] = bin_name
    autostart = data.get("autostart")
    if autostart is not None:
        if entry["upquick"] is not None or entry["bar"] is not None:
            raise StoreError(f"{entry['id']} is a bar item and does not autostart")
        if not isinstance(autostart, dict) or not isinstance(autostart.get("args"), list):
            raise StoreError(f"{entry['id']} autostart needs args")
        if any(not isinstance(part, str) or not part for part in autostart["args"]):
            raise StoreError(f"{entry['id']} autostart args must be text")
    entry["autostart"] = autostart
    return entry


def default_marker(source: Path, plugin_id: str) -> Path:
    if ID_RE.fullmatch(plugin_id or "") is None:
        raise StoreError(f"plugin id is not valid: {plugin_id}")
    return source / "plugins" / f"{plugin_id}.default"


def is_default(source: Path, plugin_id: str) -> bool:
    path = default_marker(source, plugin_id)
    return path.is_file() and not path.is_symlink()


def default_ids(source: Path):
    return [entry["id"] for entry in load_catalog(source) if is_default(source, entry["id"])]


def sidecar_order(source: Path, plugin_id: str):
    if not is_default(source, plugin_id):
        return None
    try:
        text = default_marker(source, plugin_id).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if re.fullmatch(r"[1-9][0-9]{0,3}", text) is None:
        return None
    return int(text)


def default_bar_order(source: Path):
    ranked = []
    for entry in load_catalog(source):
        number = sidecar_order(source, entry["id"])
        if number is None:
            continue
        manifest = read_manifest(source / "plugins" / entry["id"])
        placed = manifest.get("upquick") or manifest.get("bar")
        if not placed:
            continue
        ranked.append((number, placed["slot"], entry["id"]))
    ranked.sort()
    slots = []
    for _number, slot, _plugin_id in ranked:
        if slot not in slots:
            slots.append(slot)
    return slots


def version_key(version):
    return tuple(int(part) for part in version.split("."))
