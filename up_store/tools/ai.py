import json
import re
import time

from up_store.paths import state_dir

PROVIDER_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
WEEK = 7 * 24 * 60 * 60


def ledger_path():
    return state_dir() / "ai-usage.json"


def load_ledger(path=None):
    destination = path or ledger_path()
    if not destination.is_file():
        return {"entries": []}
    try:
        data = json.loads(destination.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"entries": []}
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return {"entries": []}
    return {"entries": entries}


def save_ledger(ledger, path=None):
    destination = path or ledger_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)


def log_use(provider, tokens, note="", now=None, path=None):
    if PROVIDER_RE.fullmatch(provider or "") is None:
        raise SystemExit("Provider is a short lowercase name, such as openai")
    try:
        count = int(tokens)
    except (TypeError, ValueError):
        raise SystemExit("Tokens must be a whole number")
    if count < 0 or count > 100_000_000:
        raise SystemExit("Tokens must be a whole number")
    ledger = load_ledger(path)
    entry = {
        "time": time.time() if now is None else now,
        "provider": provider,
        "tokens": count,
        "note": str(note or "")[:120],
    }
    ledger["entries"].append(entry)
    save_ledger(ledger, path)
    return entry


def summary(now=None, path=None, window=WEEK):
    moment = time.time() if now is None else now
    totals = {}
    for entry in load_ledger(path)["entries"]:
        try:
            when = float(entry.get("time"))
            tokens = int(entry.get("tokens"))
        except (TypeError, ValueError):
            continue
        provider = entry.get("provider")
        if PROVIDER_RE.fullmatch(provider or "") is None or when < moment - window:
            continue
        totals[provider] = totals.get(provider, 0) + tokens
    return totals


def format_summary(totals):
    if not totals:
        return ["No AI use recorded in the last 7 days"]
    return [f"{name}: {tokens}" for name, tokens in sorted(totals.items())]


def menu(choose, path=None, now=None):
    lines = format_summary(summary(now=now, path=path))
    return choose("AI usage", lines)


def main(argv):
    command = argv[1] if len(argv) > 1 else "show"
    if command == "log":
        provider = argv[2] if len(argv) > 2 else ""
        tokens = argv[3] if len(argv) > 3 else ""
        note = argv[4] if len(argv) > 4 else ""
        log_use(provider, tokens, note)
        return
    if command == "show":
        from up_store.ui import choose
        menu(choose)
        return
    if command == "summary":
        print("\n".join(format_summary(summary())))
        return
    raise SystemExit(f"Unknown command: {command}")


if __name__ == "__main__":
    import sys
    main(sys.argv)
