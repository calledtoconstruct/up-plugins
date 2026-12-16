# Menu plugin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the Go menu a replaceable plugin that follows the theme, searches the whole tree, and includes applications, with Super+Alt+Space opening it on Apps.

**Architecture:** The plugin owns the tree, the search list, desktop-file listing, and the rofi command. Leaves call `up-system-menu --invoke`. The system menu script execs `up-menu` for an interactive open, and Super+Alt+Space runs that script with `--page apps`.

**Tech Stack:** Python 3 stdlib in up-plugins, bash in Up, rofi for the window.

**Spec:** `docs/superpowers/specs/2026-12-16-menu-plugin-design.md`

## Global Constraints

- Do not launch rofi, suspend, or notify during tests.
- Do not run install.sh against the real home.
- Role id is `menu`. Bin is `up-menu`. Sidecar word is `default` with no bar number.
- Theme argument is `-theme` and only when a theme file exists. Do not pass `-width` or `-lines`.
- App launch is `dex <path>`, else `gtk-launch <id>`.
- Search labels use ` / ` between pages.
- Back label is `←  Back`.
- Invoke paths match today's handlers (`setup/WiFi`, `wallpaper/Select`, `system/Shutdown`).

## Review Focus

- A desktop file with `NoDisplay` or `Hidden` in a later group must still show if the entry itself is visible.
- `OnlyShowIn` must not hide every app when `XDG_CURRENT_DESKTOP` is empty.
- Two apps with the same name stay distinct.
- `--invoke` and `--addon-index` must not exec the plugin.
- Typing from the Apps page must still find `System / Shutdown`.

---

### Task 1: Menu tree, apps, and theme

**Files:**
- Create: `up_store/tools/menu.py`
- Create: `plugins/menu/manifest.json`
- Create: `plugins/menu/up-menu`
- Create: `plugins/menu.default`
- Modify: `up_store/catalog.py`
- Modify: `catalog.json`
- Modify: `tests/test_store.py`
- Modify: `README.md`
- Test: `tests/test_menu.py`

**Interfaces:**
- Produces: `parse_desktop(text, desktop="", which=None) -> dict | None`
- Produces: `list_apps(directories, desktop="", which=None) -> list[dict]`
- Produces: `rows(page, apps, addons) -> list[dict]` with keys `label`, `page`, `invoke`, `app`, `back`
- Produces: `filter_rows(listed, query) -> list[dict]`
- Produces: `run(choose, page="main", apps=None, addons=None, act=None)`
- Produces: `theme_path(home, up_root) -> Path | None`
- Produces: `rofi_command(title, theme) -> list[str]`
- Produces: `launch_argv(app, have_dex) -> list[str]`
- Produces: `invoke_argv(script, invoke) -> list[str]`

- [x] **Step 1: Write the failing tests in `tests/test_menu.py`**

Cover: hidden and NoDisplay skipped; NoDisplay in a later group ignored; OnlyShowIn with an empty desktop keeps the app; user file wins; duplicate names stay distinct; Go lists Setup / WiFi and Apps / Firefox; Apps page lists Firefox first and still contains System / Shutdown; filter "shutdown" is that one row; run on page apps acts on Firefox; theme file is passed and `-width` is absent; missing theme omits `-theme`.

- [x] **Step 2: Run `python3 -m unittest tests.test_menu -v` and confirm failure**

- [x] **Step 3: Implement `up_store/tools/menu.py` and register the default plugin**

- [x] **Step 4: Run `python3 -m unittest discover -s tests -v` and confirm OK**

- [x] **Step 5: Commit the plugin**

### Task 2: Key bindings

**Files:**
- Modify: `/home/joseph/code/up/configs/scripts/system-menu.sh`
- Modify: `/home/joseph/code/up/configs/keybindings.toml`
- Modify: `/home/joseph/code/up/configs/scripts/quickstart.sh`
- Modify: `/home/joseph/code/up/README.md`
- Test: `/home/joseph/code/up/tests/host/menu-plugin.sh`

**Interfaces:**
- Consumes: `up-menu [--page PAGE]`
- Produces: `--addon-index` lines `parent<TAB>label`
- Produces: interactive open execs `$UP_MENU_BIN` or `~/.local/bin/up-menu`
- Produces: `--page apps` without a plugin execs `rofi -show drun`

- [x] **Step 1: Write `tests/host/menu-plugin.sh`**

- [x] **Step 2: Run it and confirm it fails**

- [x] **Step 3: Hand off interactive opens, dump add-on rows, and point Super+Alt+Space at `--page apps`**

- [x] **Step 4: Run the host test and `bash -n` on the changed script**

- [x] **Step 5: Commit the Up hook**
