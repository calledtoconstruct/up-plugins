import shutil
import subprocess
import sys

from up_store.paths import bin_dir, source_root
from up_store.service import install, load_state, remove, rows, update


def plain_choose(title, options):
    if not options:
        return None
    print(title)
    for index, option in enumerate(options, start=1):
        print(f"{index}. {option}")
    try:
        raw = input("> ").strip()
    except EOFError:
        return None
    if not raw:
        return None
    if raw.isdigit():
        number = int(raw)
        if 1 <= number <= len(options):
            return options[number - 1]
    for option in options:
        if option == raw:
            return option
    return None


def upquick_choose(title, options):
    import os
    binary = shutil.which(os.environ.get("UPQUICK_BIN", "upquick"))
    if binary is None:
        return None
    completed = subprocess.run(
        [binary, "--pick", title],
        input="\n".join(options) + "\n",
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        return None
    choice = completed.stdout.strip()
    return choice or None


def choose(title, options):
    import os
    if os.environ.get("UP_STORE_PLAIN") == "1" or not sys.stdin.isatty():
        return plain_choose(title, options)
    if shutil.which(os.environ.get("UPQUICK_BIN", "upquick")) is None:
        return plain_choose(title, options)
    return upquick_choose(title, options)


def label(row):
    if row["enabled"]:
        return f"{row['name']}  (installed)"
    if row["installed"]:
        return f"{row['name']}  (disabled)"
    return f"{row['name']}  (available)"


def open_plugin(row):
    name = row.get("bin") or ""
    if not name:
        state = load_state()
        info = state["installed"].get(row["id"]) or {}
        name = info.get("bin") or ""
    binary = bin_dir() / name if name else None
    if binary is None or not binary.exists():
        raise SystemExit(f"{row['name']} is not installed")
    subprocess.run([str(binary)], check=False)


def run_store(chooser=None, opener=None, source=None):
    origin = source or source_root()
    picker = chooser or choose
    listed = rows(origin)
    choice = picker("Plugins", [label(row) for row in listed])
    if not choice:
        return None
    row = next((item for item in listed if label(item) == choice), None)
    if row is None:
        return None
    if row["enabled"] and (row.get("upquick") or row.get("bar")):
        actions = ["Update", "Remove"]
    elif row["enabled"]:
        actions = ["Open", "Update", "Remove"]
    elif row["installed"]:
        actions = ["Enable", "Remove"]
    else:
        actions = ["Install"]
    action = picker(row["name"], actions)
    if action == "Install" or action == "Enable" or action == "Update":
        if action == "Update":
            update(origin, row["id"])
        else:
            install(origin, row["id"])
        print(f"{row['name']} is installed")
        return action
    if action == "Remove":
        remove(row["id"])
        print(f"{row['name']} is removed")
        return action
    if action == "Open":
        if opener is None:
            open_plugin(row)
        else:
            opener(row)
        return action
    return None


def main():
    run_store()


if __name__ == "__main__":
    main()
