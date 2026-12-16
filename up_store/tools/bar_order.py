from up_store.paths import bar_order_path, upquick_config_dir

LABELS = {
    "cpu": "Processor",
    "memory": "Memory",
    "filesystem": "Disk",
    "network": "Network",
    "volume": "Volume",
    "battery": "Battery",
    "weather": "Weather",
    "world-clock": "World clock",
    "date": "Calendar",
}
BUILTIN = (
    "cpu",
    "memory",
    "filesystem",
    "network",
    "volume",
    "battery",
    "weather",
    "world-clock",
    "date",
)


def user_order_path():
    return upquick_config_dir() / "bar-order"


def read_order_file(path):
    if path is None or not path.is_file():
        return []
    found = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        item = raw.strip().split()[0] if raw.strip() else ""
        if item in LABELS and item not in found:
            found.append(item)
    return found


def resolve_order(requested):
    order = [item for item in requested if item in LABELS]
    for item in BUILTIN:
        if item not in order:
            order.append(item)
    return order


def current_order(user_path=None, system_path=None):
    user = read_order_file(user_path if user_path is not None else user_order_path())
    if user:
        return resolve_order(user)
    system = read_order_file(system_path if system_path is not None else bar_order_path())
    if system:
        return resolve_order(system)
    return list(BUILTIN)


def move_slot(order, slot, direction):
    items = [item for item in order if item in LABELS]
    if slot not in items:
        return items
    index = items.index(slot)
    target = index + direction
    if target < 0 or target >= len(items):
        return items
    items[index], items[target] = items[target], items[index]
    return items


def save_order(order, path=None):
    destination = path or user_order_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(order) + "\n", encoding="utf-8")
    return destination


def menu(choose, user_path=None, system_path=None):
    destination = user_path if user_path is not None else user_order_path()
    system = system_path if system_path is not None else bar_order_path()
    order = current_order(destination, system)
    while True:
        options = [f"{index}. {LABELS[slot]}" for index, slot in enumerate(order, start=1)]
        options.append("Reset")
        choice = choose("Bar order", options)
        if not choice:
            return order
        if choice == "Reset":
            if destination.is_file():
                destination.unlink()
            return current_order(destination, system)
        slot = None
        for index, item in enumerate(order, start=1):
            if choice == f"{index}. {LABELS[item]}":
                slot = item
                break
        if slot is None:
            return order
        action = choose(LABELS[slot], ["Move left", "Move right"])
        if action == "Move left":
            order = move_slot(order, slot, -1)
        elif action == "Move right":
            order = move_slot(order, slot, 1)
        else:
            continue
        save_order(order, destination)


def main(argv=None):
    from up_store.ui import choose
    menu(choose)
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv))
