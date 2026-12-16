import json
import re
import subprocess

from up_store.paths import config_dir

CONNECTED = re.compile(
    r"^(\S+) connected( primary)?(?: (\d+)x(\d+)\+(\d+)\+(\d+))?"
)


def parse_xrandr(text):
    outputs = []
    for raw in text.splitlines():
        match = CONNECTED.match(raw.strip())
        if match is None:
            continue
        name, primary, width, height, x, y = match.groups()
        if width is None:
            continue
        outputs.append({
            "name": name,
            "primary": primary is not None,
            "mode": f"{width}x{height}",
            "width": int(width),
            "height": int(height),
            "x": int(x),
            "y": int(y),
            "rotate": "normal",
            "scale": "1",
        })
    return outputs


def profile_key(outputs):
    return "+".join(sorted(item["name"] for item in outputs))


def profile_from_outputs(outputs):
    return {"key": profile_key(outputs), "outputs": outputs}


def profile_path(key, folder=None):
    safe = key.replace("/", "-")
    root = folder or (config_dir() / "monitors")
    return root / f"{safe}.json"


def save_profile(outputs, folder=None):
    profile = profile_from_outputs(outputs)
    if not profile["key"]:
        raise SystemExit("No connected screen to save")
    path = profile_path(profile["key"], folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    return profile


def load_profile(outputs, folder=None):
    path = profile_path(profile_key(outputs), folder)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def xrandr_argv(profile):
    argv = ["xrandr"]
    for item in profile["outputs"]:
        scale = str(item.get("scale") or "1")
        argv += [
            "--output", item["name"],
            "--mode", item["mode"],
            "--pos", f"{int(item['x'])}x{int(item['y'])}",
            "--rotate", item.get("rotate") or "normal",
            "--scale", f"{scale}x{scale}",
        ]
        if item.get("primary"):
            argv.append("--primary")
    return argv


def place(outputs, name, relation, anchor):
    by_name = {item["name"]: dict(item) for item in outputs}
    if name not in by_name or anchor not in by_name or name == anchor:
        raise SystemExit("Pick two different screens")
    moved = by_name[name]
    base = by_name[anchor]
    if relation == "right-of":
        moved["x"] = base["x"] + base["width"]
        moved["y"] = base["y"]
    elif relation == "left-of":
        moved["x"] = base["x"] - moved["width"]
        moved["y"] = base["y"]
    elif relation == "below":
        moved["x"] = base["x"]
        moved["y"] = base["y"] + base["height"]
    elif relation == "above":
        moved["x"] = base["x"]
        moved["y"] = base["y"] - moved["height"]
    else:
        raise SystemExit("Unknown placement")
    by_name[name] = moved
    return [by_name[item["name"]] for item in outputs]


def set_primary(outputs, name):
    found = False
    result = []
    for item in outputs:
        copy = dict(item)
        copy["primary"] = copy["name"] == name
        found = found or copy["primary"]
        result.append(copy)
    if not found:
        raise SystemExit(f"{name} is not a connected screen")
    return result


def set_scale(outputs, name, scale):
    if scale not in {"1", "1.25", "1.5", "2"}:
        raise SystemExit("Scale must be 1, 1.25, 1.5, or 2")
    found = False
    result = []
    for item in outputs:
        copy = dict(item)
        if copy["name"] == name:
            copy["scale"] = scale
            found = True
        result.append(copy)
    if not found:
        raise SystemExit(f"{name} is not a connected screen")
    return result


def read_outputs(run=None):
    if run is None:
        completed = subprocess.run(["xrandr", "--query"], check=False, text=True, capture_output=True)
        if completed.returncode != 0:
            raise SystemExit(completed.stderr.strip() or "xrandr failed")
        text = completed.stdout
    else:
        text = run()
    return parse_xrandr(text)


def apply_saved(folder=None, query=None, spawn=None):
    outputs = read_outputs(query)
    profile = load_profile(outputs, folder)
    if profile is None:
        print("No saved layout for these screens")
        return None
    argv = xrandr_argv(profile)
    if spawn is None:
        subprocess.run(argv, check=False)
    else:
        spawn(argv)
    return argv


def menu(choose, query=None, folder=None, spawn=None):
    outputs = read_outputs(query)
    action = choose("Monitor layout", [
        "Save this desk",
        "Apply saved layout",
        "Place a screen",
        "Choose primary",
        "Set scale",
    ])
    if not action:
        return
    if action == "Save this desk":
        save_profile(outputs, folder)
        print(f"Saved {profile_key(outputs)}")
        return
    if action == "Apply saved layout":
        apply_saved(folder, query, spawn)
        return
    names = [item["name"] for item in outputs]
    screen = choose("Screen", names)
    if not screen:
        return
    if action == "Choose primary":
        save_profile(set_primary(outputs, screen), folder)
        return
    if action == "Set scale":
        scale = choose("Scale", ["1", "1.25", "1.5", "2"])
        if scale:
            save_profile(set_scale(outputs, screen, scale), folder)
        return
    relation = choose("Place", ["left-of", "right-of", "above", "below"])
    anchor = choose("Relative to", [item for item in names if item != screen])
    if relation and anchor:
        save_profile(place(outputs, screen, relation, anchor), folder)


def main(argv):
    command = argv[1] if len(argv) > 1 else "menu"
    if command == "apply":
        apply_saved()
        return
    if command == "menu":
        from up_store.ui import choose
        menu(choose)
        return
    raise SystemExit(f"Unknown command: {command}")


if __name__ == "__main__":
    import sys
    main(sys.argv)
