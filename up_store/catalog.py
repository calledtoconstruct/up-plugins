import json
import re
from pathlib import Path

ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
ROLES = {"monitors", "lock", "notifications", "power", "ai-usage"}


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


def read_manifest(directory: Path):
    path = directory / "manifest.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise StoreError(f"cannot read {path}: {error}") from error
    entry = validate_entry(data)
    bin_name = data.get("bin")
    if not isinstance(bin_name, str) or re.fullmatch(r"up-[a-z][a-z0-9-]{0,31}", bin_name) is None:
        raise StoreError(f"{entry['id']} needs a bin name")
    if not (directory / bin_name).is_file():
        raise StoreError(f"{entry['id']} is missing {bin_name}")
    autostart = data.get("autostart")
    if autostart is not None:
        if not isinstance(autostart, dict) or not isinstance(autostart.get("args"), list):
            raise StoreError(f"{entry['id']} autostart needs args")
        if any(not isinstance(part, str) or not part for part in autostart["args"]):
            raise StoreError(f"{entry['id']} autostart args must be text")
    entry["bin"] = bin_name
    entry["autostart"] = autostart
    return entry


def version_key(version):
    return tuple(int(part) for part in version.split("."))
