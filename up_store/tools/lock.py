import re
import shutil
import subprocess

from up_store.paths import autostart_dir, config_dir

THEMES = {
    "ink": "000000",
    "paper": "f4f1ea",
    "pine": "1f6b4a",
    "night": "1e1e2e",
}


def theme_file():
    return config_dir() / "lock-theme"


def read_theme():
    path = theme_file()
    if not path.is_file():
        return "ink"
    name = path.read_text(encoding="utf-8").strip()
    return name if name in THEMES or name == "clock" else "ink"


def write_theme(name):
    if name not in THEMES and name != "clock":
        raise SystemExit(f"Unknown lock look: {name}")
    path = theme_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(name + "\n", encoding="utf-8")
    return name


def locker_argv(theme, have_color=False):
    if theme == "clock" and have_color:
        return ["i3lock-color", "-c", "000000", "--clock", "--indicator"]
    color = THEMES.get(theme, THEMES["ink"])
    return ["i3lock", "-c", color]


def rewrite_locker(text, command):
    def replace(match):
        current = match.group(1)
        if current.startswith("i3lock") or "up-lock" in current:
            return f'-locker "{command}"'
        return match.group(0)

    return re.sub(r'-locker "([^"]*)"', replace, text, count=1)


def autostart_file():
    return autostart_dir() / "xautolock.desktop"


def enable():
    write_theme(read_theme())
    path = autostart_file()
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    updated = rewrite_locker(text, "up-lock now")
    if updated != text:
        path.write_text(updated, encoding="utf-8")
        return True
    return False


def lock_now(spawn=None, have_color=None):
    theme = read_theme()
    if have_color is None:
        have_color = shutil.which("i3lock-color") is not None
    argv = locker_argv(theme, have_color)
    if spawn is None:
        subprocess.run(argv, check=False)
    else:
        spawn(argv)
    return argv


def menu(choose, have_color=False):
    options = [
        "Ink",
        "Paper",
        "Pine",
        "Night",
    ]
    if have_color:
        options.append("Clock")
    options.append("Lock now")
    choice = choose("Lock screen", options)
    if not choice:
        return None
    if choice == "Lock now":
        return lock_now(have_color=have_color)
    name = choice.lower()
    write_theme(name)
    enable()
    return name


def main(argv):
    command = argv[1] if len(argv) > 1 else "menu"
    if command == "now":
        lock_now()
        return
    if command == "enable":
        enable()
        return
    if command == "menu":
        from up_store.ui import choose
        menu(choose, shutil.which("i3lock-color") is not None)
        return
    if command in THEMES or command == "clock":
        write_theme(command)
        enable()
        return
    raise SystemExit(f"Unknown command: {command}")


if __name__ == "__main__":
    import sys
    main(sys.argv)
