import sys

from up_store.paths import source_root
from up_store.service import install, install_defaults, load_state, remove, rows, update, update_available


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args else "list"
    source = source_root()
    if command == "list":
        for row in rows(source):
            state = "enabled" if row["enabled"] else "installed" if row["installed"] else "available"
            print(f"{row['id']}\t{row['version']}\t{state}\t{row['name']}")
        return 0
    if command == "updates":
        ready = update_available(source)
        for plugin_id in ready:
            print(plugin_id)
        return 0
    if command in {"install", "remove", "update"}:
        if len(args) < 2:
            print(f"usage: up-plugin {command} ID", file=sys.stderr)
            return 1
        plugin_id = args[1]
        if command == "install":
            install(source, plugin_id)
        elif command == "remove":
            remove(plugin_id)
        else:
            update(source, plugin_id)
        print(plugin_id)
        return 0
    if command == "install-defaults":
        for plugin_id in install_defaults(source):
            print(plugin_id)
        return 0
    if command == "install-all":
        for row in rows(source):
            install(source, row["id"])
            print(row["id"])
        return 0
    if command == "state":
        print(load_state())
        return 0
    print(f"Unknown command: {command}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
