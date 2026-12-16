#!/bin/bash
# Install the Up plugin store from this checkout. The checkout stays the source.
set -euo pipefail
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
BASE="${UP_PLUGINS_HOME:-$HOME}"

python3 - "$BASE" "$ROOT" <<'PY'
import pathlib
import shlex
import sys

base, root = sys.argv[1], sys.argv[2]
bindir = pathlib.Path(base) / ".local/bin"
config = pathlib.Path(base) / ".config/up"
bindir.mkdir(parents=True, exist_ok=True)
config.mkdir(parents=True, exist_ok=True)
(config / "plugin-source").write_text(root + "\n", encoding="utf-8")
quoted_base = shlex.quote(base)
quoted_root = shlex.quote(root)
template = """#!/bin/bash
set -euo pipefail
if [ -z "${{UP_PLUGINS_HOME:-}}" ]; then
	UP_PLUGINS_HOME={base}
	export UP_PLUGINS_HOME
fi
if [ -z "${{UP_PLUGINS_SOURCE:-}}" ]; then
	UP_PLUGINS_SOURCE={root}
	export UP_PLUGINS_SOURCE
fi
export PYTHONPATH="$UP_PLUGINS_SOURCE${{PYTHONPATH:+:$PYTHONPATH}}"
exec python3 -m {module} "$@"
"""

def write(name, module):
    path = bindir / name
    path.write_text(template.format(base=quoted_base, root=quoted_root, module=module), encoding="utf-8")
    path.chmod(0o755)

write("up-store", "up_store.ui")
write("up-plugin", "up_store.cli")
write("up-bar-order", "up_store.tools.bar_order")
PY

export UP_PLUGINS_HOME="$BASE"
export UP_PLUGINS_SOURCE="$ROOT"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
python3 -m up_store.cli install-defaults
