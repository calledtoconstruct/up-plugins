import json
import os
import shutil
import stat
from pathlib import Path

from up_store.catalog import StoreError, load_catalog, read_manifest, version_key
from up_store.paths import autostart_dir, bin_dir, config_dir, plugin_dir, state_file


def load_state():
    path = state_file()
    if not path.is_file():
        return {"version": 1, "installed": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise StoreError(f"plugin state is damaged: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("installed"), dict):
        raise StoreError("plugin state is damaged")
    data["version"] = 1
    return data


def save_state(state):
    path = state_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def catalog_entry(source: Path, plugin_id: str):
    for entry in load_catalog(source):
        if entry["id"] == plugin_id:
            return entry
    raise StoreError(f"{plugin_id} is not in the catalog")


def _copy_plugin(source: Path, plugin_id: str):
    origin = source / "plugins" / plugin_id
    manifest = read_manifest(origin)
    entry = catalog_entry(source, plugin_id)
    if manifest["id"] != entry["id"] or manifest["version"] != entry["version"] or manifest["role"] != entry["role"]:
        raise StoreError(f"{plugin_id} does not match the catalog")
    destination = plugin_dir(plugin_id)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(origin, destination)
    bin_path = destination / manifest["bin"]
    bin_path.chmod(bin_path.stat().st_mode | stat.S_IEXEC)
    return manifest


def _link_bin(manifest):
    bindir = bin_dir()
    bindir.mkdir(parents=True, exist_ok=True)
    target = plugin_dir(manifest["id"]) / manifest["bin"]
    link = bindir / manifest["bin"]
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(target)
    return link


def _write_autostart(manifest, link: Path):
    autostart = manifest.get("autostart")
    if not autostart:
        return None
    folder = autostart_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"up-{manifest['id']}.desktop"
    args = " ".join(autostart["args"])
    path.write_text(
        "\n".join([
            "[Desktop Entry]",
            "Type=Application",
            f"Name=Up {manifest['name']}",
            f"Exec={link} {args}",
            f"X-Up-Plugin={manifest['id']}",
            "Terminal=false",
            "",
        ]),
        encoding="utf-8",
    )
    return path


def _remove_autostart(plugin_id: str):
    path = autostart_dir() / f"up-{plugin_id}.desktop"
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        if f"X-Up-Plugin={plugin_id}" in text:
            path.unlink()


def _unlink_bin(manifest):
    link = bin_dir() / manifest["bin"]
    expected = plugin_dir(manifest["id"]) / manifest["bin"]
    if link.is_symlink() and link.resolve() == expected.resolve():
        link.unlink()


def disable(plugin_id: str):
    state = load_state()
    installed = state["installed"].get(plugin_id)
    if not installed:
        return state
    directory = plugin_dir(plugin_id)
    if (directory / "manifest.json").is_file():
        manifest = read_manifest(directory)
        _unlink_bin(manifest)
    _remove_autostart(plugin_id)
    installed["enabled"] = False
    save_state(state)
    return state


def _disable_role(role: str, keep: str):
    state = load_state()
    for plugin_id, info in list(state["installed"].items()):
        if plugin_id == keep or info.get("role") != role or not info.get("enabled"):
            continue
        disable(plugin_id)


def _remember_source(source: Path):
    path = config_dir() / "plugin-source"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(Path(source).resolve()) + "\n", encoding="utf-8")


def install(source: Path, plugin_id: str):
    manifest = _copy_plugin(source, plugin_id)
    _remember_source(source)
    _disable_role(manifest["role"], manifest["id"])
    link = _link_bin(manifest)
    _write_autostart(manifest, link)
    if manifest["role"] == "lock":
        from up_store.tools.lock import enable as enable_lock
        enable_lock()
    state = load_state()
    state["installed"][plugin_id] = {
        "version": manifest["version"],
        "role": manifest["role"],
        "name": manifest["name"],
        "enabled": True,
        "bin": manifest["bin"],
    }
    save_state(state)
    config_dir().mkdir(parents=True, exist_ok=True)
    return state["installed"][plugin_id]


def remove(plugin_id: str):
    state = load_state()
    if plugin_id not in state["installed"]:
        raise StoreError(f"{plugin_id} is not installed")
    info = state["installed"][plugin_id]
    if info.get("enabled"):
        disable(plugin_id)
    directory = plugin_dir(plugin_id)
    if directory.exists():
        shutil.rmtree(directory)
    state = load_state()
    state["installed"].pop(plugin_id, None)
    save_state(state)
    return state


def update(source: Path, plugin_id: str):
    state = load_state()
    if plugin_id not in state["installed"]:
        raise StoreError(f"{plugin_id} is not installed")
    return install(source, plugin_id)


def update_available(source: Path):
    state = load_state()
    catalog = {item["id"]: item for item in load_catalog(source)}
    ready = []
    for plugin_id, info in state["installed"].items():
        entry = catalog.get(plugin_id)
        if entry and version_key(entry["version"]) > version_key(info["version"]):
            ready.append(plugin_id)
    return ready


def rows(source: Path):
    state = load_state()
    listed = []
    for entry in load_catalog(source):
        info = state["installed"].get(entry["id"])
        listed.append({
            **entry,
            "bin": info.get("bin", "") if info else "",
            "installed": info is not None,
            "enabled": bool(info and info.get("enabled")),
            "installedVersion": info.get("version") if info else "",
        })
    return listed
