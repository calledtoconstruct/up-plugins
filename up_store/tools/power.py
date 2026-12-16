import json

from up_store.paths import config_dir

PROFILES = ("performance", "balanced", "power-saver")
LID_ACTIONS = ("suspend", "lock", "ignore")


def settings_path():
    return config_dir() / "power.json"


def load_settings():
    path = settings_path()
    if not path.is_file():
        return {"profile": "balanced", "lid": "suspend"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"profile": "balanced", "lid": "suspend"}
    profile = data.get("profile") if data.get("profile") in PROFILES else "balanced"
    lid = data.get("lid") if data.get("lid") in LID_ACTIONS else "suspend"
    return {"profile": profile, "lid": lid}


def save_settings(settings):
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    return settings


def lid_dropin(action):
    if action not in LID_ACTIONS:
        raise SystemExit(f"Unknown lid action: {action}")
    return f"[Login]\nHandleLidSwitch={action}\n"


def stage_lid(action):
    text = lid_dropin(action)
    path = config_dir() / "power-lid.conf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    settings = load_settings()
    settings["lid"] = action
    save_settings(settings)
    return text


def set_profile(profile, run):
    if profile not in PROFILES:
        raise SystemExit(f"Unknown profile: {profile}")
    run(["powerprofilesctl", "set", profile])
    settings = load_settings()
    settings["profile"] = profile
    save_settings(settings)
    return profile


def menu(choose, run):
    settings = load_settings()
    choice = choose("Power", [
        f"Performance ({'current' if settings['profile'] == 'performance' else 'set'})",
        f"Balanced ({'current' if settings['profile'] == 'balanced' else 'set'})",
        f"Power saver ({'current' if settings['profile'] == 'power-saver' else 'set'})",
        "Suspend",
        "Hibernate",
        "Lid suspends",
        "Lid locks",
        "Lid does nothing",
    ])
    if not choice:
        return None
    if choice.startswith("Performance"):
        return set_profile("performance", run)
    if choice.startswith("Balanced"):
        return set_profile("balanced", run)
    if choice.startswith("Power saver"):
        return set_profile("power-saver", run)
    if choice == "Suspend":
        run(["systemctl", "suspend", "--no-ask-password"])
        return "suspend"
    if choice == "Hibernate":
        run(["systemctl", "hibernate", "--no-ask-password"])
        return "hibernate"
    action = {"Lid suspends": "suspend", "Lid locks": "lock", "Lid does nothing": "ignore"}[choice]
    stage_lid(action)
    print(f"Lid action saved: {action}. Applying it to logind needs sudo on the Up machine.")
    return action


def main(argv):
    command = argv[1] if len(argv) > 1 else "menu"
    if command == "menu":
        from up_store.ui import choose
        import subprocess

        def run(args):
            subprocess.run(args, check=False)

        menu(choose, run)
        return
    if command == "get":
        print(load_settings()["profile"])
        return
    if command in PROFILES:
        import subprocess
        set_profile(command, lambda args: subprocess.run(args, check=False))
        return
    raise SystemExit(f"Unknown command: {command}")


if __name__ == "__main__":
    import sys
    main(sys.argv)
