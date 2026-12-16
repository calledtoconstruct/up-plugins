import os
from pathlib import Path


def home() -> Path:
    override = os.environ.get("UP_PLUGINS_HOME")
    if override:
        return Path(override)
    return Path.home()


def source_root() -> Path:
    override = os.environ.get("UP_PLUGINS_SOURCE")
    if override:
        return Path(override)
    here = Path(__file__).resolve().parents[1]
    if (here / "catalog.json").is_file():
        return here
    return home() / ".local/share/up/plugin-src"


def config_dir() -> Path:
    return home() / ".config/up"


def state_file() -> Path:
    return config_dir() / "plugins.json"


def plugin_dir(plugin_id: str) -> Path:
    return home() / ".local/share/up/plugins" / plugin_id


def bin_dir() -> Path:
    return home() / ".local/bin"


def autostart_dir() -> Path:
    return home() / ".config/autostart"


def state_dir() -> Path:
    return home() / ".local/state/up"


def upquick_root() -> Path:
    override = os.environ.get("UPQUICK_PLUGIN_ROOT")
    if override:
        return Path(override)
    return Path("/usr/local/share/upquick/plugins")


def bar_order_path() -> Path:
    override = os.environ.get("UPQUICK_BAR_ORDER")
    if override:
        return Path(override)
    return upquick_root().parent / "bar-order"


def upquick_config_dir() -> Path:
    if os.environ.get("UP_PLUGINS_HOME"):
        return home() / ".config" / "upquick"
    config_home = os.environ.get("XDG_CONFIG_HOME")
    if config_home:
        return Path(config_home) / "upquick"
    return home() / ".config" / "upquick"
