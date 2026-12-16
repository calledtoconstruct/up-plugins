import json
import re
import time

from up_store.paths import state_dir

STRING_LINE = re.compile(r'^\s*string "(.*)"\s*$', re.MULTILINE)


def history_path():
    return state_dir() / "notifications.jsonl"


def parse_notify_block(text):
    if "member=Notify" not in text:
        return None
    strings = [match.group(1) for match in STRING_LINE.finditer(text)]
    if len(strings) < 4:
        return None
    return {
        "app": strings[0],
        "summary": strings[2],
        "body": strings[3],
    }


def record(app, summary, body, urgency="normal", now=None, path=None):
    moment = time.time() if now is None else now
    destination = path or history_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    previous = None
    if destination.is_file():
        lines = destination.read_text(encoding="utf-8").splitlines()
        if lines:
            try:
                previous = json.loads(lines[-1])
            except json.JSONDecodeError:
                previous = None
    if (
        previous
        and previous.get("summary") == summary
        and previous.get("body") == body
        and moment - float(previous.get("time") or 0) < 2
    ):
        return previous
    entry = {
        "time": moment,
        "app": app or "Up",
        "summary": summary,
        "body": body,
        "urgency": urgency,
    }
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
    return entry


def history(path=None, limit=40):
    destination = path or history_path()
    if not destination.is_file():
        return []
    rows = []
    for line in destination.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows[-limit:]


def consume(lines):
    block = []
    found = []

    def flush():
        if not block:
            return
        item = parse_notify_block("".join(block))
        if item:
            found.append(item)

    for line in lines:
        if "member=Notify" in line and block:
            flush()
            block = [line if line.endswith("\n") else line + "\n"]
        else:
            block.append(line if line.endswith("\n") else line + "\n")
    flush()
    return found


def send(summary, body, app="Up", urgency="normal", announce=None):
    entry = record(app, summary, body, urgency)
    if announce is not None:
        announce(["notify-send", "-u", urgency, summary, body])
    return entry


def menu(choose, path=None):
    rows = list(reversed(history(path)))
    if not rows:
        choose("Notifications", ["No notifications yet"])
        return None
    labels = [f"{item.get('app')}: {item.get('summary')}" for item in rows]
    choice = choose("Notifications", labels)
    if not choice:
        return None
    for item in rows:
        if choice == f"{item.get('app')}: {item.get('summary')}":
            return item
    return None


def main(argv):
    command = argv[1] if len(argv) > 1 else "history"
    if command == "send":
        summary = argv[2] if len(argv) > 2 else ""
        body = argv[3] if len(argv) > 3 else ""

        def bubble(command_line):
            import subprocess
            subprocess.run(command_line, check=False)

        send(summary, body, announce=bubble)
        return
    if command == "history":
        from up_store.ui import choose
        item = menu(choose)
        if item:
            print(item.get("body") or item.get("summary"))
        return
    if command == "watch":
        import shutil
        import subprocess
        if shutil.which("dbus-monitor") is None:
            print("dbus-monitor is not installed. up-notify send still keeps a history.")
            return
        process = subprocess.Popen(
            ["dbus-monitor", "--session", "interface=org.freedesktop.Notifications,member=Notify"],
            text=True,
            stdout=subprocess.PIPE,
        )
        block = []
        for line in process.stdout:
            if "member=Notify" in line and block:
                item = parse_notify_block("".join(block))
                if item:
                    record(item["app"], item["summary"], item["body"])
                block = [line]
            else:
                block.append(line)
        return
    raise SystemExit(f"Unknown command: {command}")


if __name__ == "__main__":
    import sys
    main(sys.argv)
