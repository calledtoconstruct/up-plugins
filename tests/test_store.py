import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from up_store.catalog import (
    StoreError,
    default_bar_order,
    default_ids,
    is_default,
    load_catalog,
    read_manifest,
    sidecar_order,
    version_key,
)
from up_store.cli import main as cli_main
from up_store.paths import config_dir
from up_store.service import install, install_defaults, load_state, remove, rows, update, update_available
from up_store.tools.ai import WEEK, log_use, summary
from up_store.tools.bar_order import menu, move_slot
from up_store.tools.lock import rewrite_locker
from up_store.tools.monitors import load_profile, parse_xrandr, place, save_profile, set_primary, set_scale, xrandr_argv
from up_store.tools.notify import consume, history_path, parse_notify_block, record
from up_store.tools.power import lid_dropin, load_settings, set_profile, stage_lid
from up_store.ui import run_store

ROOT = Path(__file__).resolve().parents[1]
XRANDR = (ROOT / "tests/fixtures/xrandr.txt").read_text(encoding="utf-8")
NOTIFY = """signal time=1 sender=:1.1 -> destination=:1.2 path=/org/freedesktop/Notifications; interface=org.freedesktop.Notifications; member=Notify
   string "Firefox"
   uint32 0
   string ""
   string "Download finished"
   string "report.pdf"
signal time=2 sender=:1.1 -> destination=:1.2 path=/org/freedesktop/Notifications; interface=org.freedesktop.Notifications; member=Notify
   string "Up"
   uint32 0
   string ""
   string "Saved"
   string "Desk layout"
"""


class HomeCase(unittest.TestCase):
    def setUp(self):
        self._old = {
            key: os.environ.get(key)
            for key in ("UP_PLUGINS_HOME", "UP_PLUGINS_SOURCE", "UP_STORE_PLAIN", "UPQUICK_PLUGIN_ROOT")
        }
        self.home = tempfile.mkdtemp(prefix="up-plugins-")
        os.environ["UP_PLUGINS_HOME"] = self.home
        os.environ["UP_PLUGINS_SOURCE"] = str(ROOT)
        os.environ["UP_STORE_PLAIN"] = "1"
        os.environ["UPQUICK_PLUGIN_ROOT"] = str(Path(self.home) / "upquick-plugins")

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


class CatalogTests(unittest.TestCase):
    def test_catalog_matches_manifests(self):
        entries = load_catalog(ROOT)
        self.assertEqual(
            [item["id"] for item in entries],
            [
                "cpu", "memory", "filesystem", "network",
                "calendar", "volume", "weather", "world-clock", "battery",
                "monitors", "lock", "notifications", "power", "ai-usage", "menu",
            ],
        )
        self.assertEqual(default_ids(ROOT), [item["id"] for item in entries])
        self.assertEqual(sidecar_order(ROOT, "cpu"), 1)
        self.assertEqual(sidecar_order(ROOT, "volume"), 5)
        self.assertEqual(sidecar_order(ROOT, "calendar"), 9)
        self.assertIsNone(sidecar_order(ROOT, "monitors"))
        self.assertEqual(
            default_bar_order(ROOT),
            ["cpu", "memory", "filesystem", "network", "volume", "battery", "weather", "world-clock", "date"],
        )
        for entry in entries:
            manifest = read_manifest(ROOT / "plugins" / entry["id"])
            self.assertEqual(manifest["id"], entry["id"])
            self.assertEqual(manifest["version"], entry["version"])
            self.assertEqual(manifest["role"], entry["role"])

    def test_version_order(self):
        self.assertGreater(version_key("1.2.10"), version_key("1.2.9"))

    def test_rejects_a_bad_catalog(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "catalog.json").write_text('{"version": 2, "plugins": []}\n', encoding="utf-8")
            with self.assertRaises(StoreError):
                load_catalog(path)


class StoreTests(HomeCase):
    def test_install_links_tools_and_rewrites_the_locker(self):
        autostart = Path(self.home) / ".config/autostart"
        autostart.mkdir(parents=True)
        (autostart / "xautolock.desktop").write_text(
            '[Desktop Entry]\nExec=xautolock -time 5 -locker "i3lock -c 000000"\n',
            encoding="utf-8",
        )
        self.assertEqual(cli_main(["install-defaults"]), 0)
        state = load_state()
        self.assertEqual(
            set(state["installed"]),
            {
                "cpu", "memory", "filesystem", "network",
                "calendar", "volume", "weather", "world-clock", "battery",
                "monitors", "lock", "notifications", "power", "ai-usage", "menu",
            },
        )
        placed = Path(os.environ["UPQUICK_PLUGIN_ROOT"])
        for plugin_id, info in state["installed"].items():
            self.assertTrue(info["enabled"])
            if info.get("upquick"):
                self.assertTrue((placed / plugin_id / "main.js").is_file(), plugin_id)
                self.assertFalse((placed / plugin_id / "manifest.json").exists(), plugin_id)
                continue
            if info.get("bar"):
                self.assertFalse((placed / plugin_id).exists(), plugin_id)
                self.assertEqual(info.get("bin"), "")
                continue
            link = Path(self.home) / ".local/bin" / info["bin"]
            self.assertTrue(link.is_symlink(), plugin_id)
        self.assertEqual((config_dir() / "lock-theme").read_text(encoding="utf-8").strip(), "ink")
        locker = (autostart / "xautolock.desktop").read_text(encoding="utf-8")
        self.assertIn('-locker "up-lock now"', locker)
        watched = (autostart / "up-notifications.desktop").read_text(encoding="utf-8")
        self.assertIn("X-Up-Plugin=notifications", watched)
        self.assertIn("watch", watched)
        self.assertEqual((config_dir() / "plugin-source").read_text(encoding="utf-8").strip(), str(ROOT))
        self.assertEqual(
            (Path(self.home) / "bar-order").read_text(encoding="utf-8"),
            "cpu\nmemory\nfilesystem\nnetwork\nvolume\nbattery\nweather\nworld-clock\ndate\n",
        )
        listed = rows(ROOT)
        monitors = next(item for item in listed if item["id"] == "monitors")
        self.assertEqual(monitors["bin"], "up-monitors")

    def test_a_second_plugin_takes_the_role(self):
        origin = Path(self.home) / "src"
        shutil.copytree(ROOT / "plugins" / "notifications", origin / "plugins" / "notifications")
        inbox = origin / "plugins" / "inbox"
        inbox.mkdir(parents=True)
        (inbox / "manifest.json").write_text(json.dumps({
            "id": "inbox",
            "name": "Inbox",
            "summary": "Another notification history.",
            "version": "0.1.0",
            "role": "notifications",
            "bin": "up-inbox",
        }), encoding="utf-8")
        (inbox / "up-inbox").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
        (inbox / "up-inbox").chmod(0o755)
        (origin / "catalog.json").write_text(json.dumps({
            "version": 1,
            "plugins": [
                {
                    "id": "notifications",
                    "name": "Notifications",
                    "summary": "Keep a history of notifications. Another plugin can take this job.",
                    "version": "0.1.0",
                    "role": "notifications",
                },
                {
                    "id": "inbox",
                    "name": "Inbox",
                    "summary": "Another notification history.",
                    "version": "0.1.0",
                    "role": "notifications",
                },
            ],
        }), encoding="utf-8")
        install(origin, "notifications")
        install(origin, "inbox")
        state = load_state()
        self.assertFalse(state["installed"]["notifications"]["enabled"])
        self.assertTrue(state["installed"]["inbox"]["enabled"])
        self.assertFalse((Path(self.home) / ".local/bin/up-notify").exists())
        self.assertTrue((Path(self.home) / ".local/bin/up-inbox").is_symlink())
        self.assertTrue((Path(self.home) / ".local/share/up/plugins/notifications").is_dir())

    def test_update_replaces_the_installed_copy(self):
        install(ROOT, "ai-usage")
        origin = Path(self.home) / "src"
        shutil.copytree(ROOT / "plugins" / "ai-usage", origin / "plugins" / "ai-usage")
        manifest_path = origin / "plugins" / "ai-usage" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["version"] = "0.2.0"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        (origin / "catalog.json").write_text(json.dumps({
            "version": 1,
            "plugins": [{
                "id": "ai-usage",
                "name": "AI usage",
                "summary": manifest["summary"],
                "version": "0.2.0",
                "role": "ai-usage",
            }],
        }), encoding="utf-8")
        self.assertEqual(update_available(origin), ["ai-usage"])
        update(origin, "ai-usage")
        self.assertEqual(load_state()["installed"]["ai-usage"]["version"], "0.2.0")
        self.assertEqual(update_available(origin), [])

    def test_a_plugin_without_a_sidecar_is_not_default(self):
        origin = Path(self.home) / "src"
        shutil.copytree(ROOT / "plugins" / "power", origin / "plugins" / "power")
        (origin / "plugins" / "power.default").write_text("default\n", encoding="utf-8")
        radio = origin / "plugins" / "radio"
        radio.mkdir(parents=True)
        (radio / "manifest.json").write_text(json.dumps({
            "id": "radio",
            "name": "Radio",
            "summary": "A later plugin with no default sidecar.",
            "version": "0.1.0",
            "role": "notifications",
            "bin": "up-radio",
        }), encoding="utf-8")
        (radio / "up-radio").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
        (radio / "up-radio").chmod(0o755)
        (origin / "catalog.json").write_text(json.dumps({
            "version": 1,
            "plugins": [
                {
                    "id": "power",
                    "name": "Power",
                    "summary": "Choose a power profile, sleep, and what closing the lid does.",
                    "version": "0.1.0",
                    "role": "power",
                },
                {
                    "id": "radio",
                    "name": "Radio",
                    "summary": "A later plugin with no default sidecar.",
                    "version": "0.1.0",
                    "role": "notifications",
                },
            ],
        }), encoding="utf-8")
        self.assertTrue(is_default(origin, "power"))
        self.assertFalse(is_default(origin, "radio"))
        self.assertEqual(install_defaults(origin), ["power"])
        self.assertNotIn("radio", load_state()["installed"])

    def test_bar_order_moves_one_item_left(self):
        user = Path(self.home) / "user-order"
        system = Path(self.home) / "system-order"
        system.write_text("volume\nbattery\nweather\nworld-clock\ndate\n", encoding="utf-8")
        answers = iter(["2. Battery", "Move left", None])

        def choose(_title, _options):
            return next(answers)

        menu(choose, user, system)
        self.assertEqual(user.read_text(encoding="utf-8").splitlines()[0], "battery")
        self.assertEqual(move_slot(["date", "volume"], "date", 1), ["volume", "date"])

    def test_bar_cards_match_the_upquick_sources(self):
        upquick = Path("/home/joseph/code/upquick/plugins")
        for plugin_id in ("calendar", "volume", "weather", "world-clock", "battery"):
            for name in ("main.js", "upquick.json"):
                copied = (ROOT / "plugins" / plugin_id / name).read_bytes()
                original = (upquick / plugin_id / name).read_bytes()
                self.assertEqual(copied, original, f"{plugin_id}/{name}")

    def test_remove_drops_the_link(self):
        install(ROOT, "power")
        remove("power")
        self.assertNotIn("power", load_state()["installed"])
        self.assertFalse((Path(self.home) / ".local/bin/up-power").exists())

    def test_store_installs_and_opens(self):
        def install_choice(title, _options):
            if title == "Plugins":
                return "Monitor layout  (available)"
            return "Install"

        self.assertEqual(run_store(chooser=install_choice, source=ROOT), "Install")
        opened = []

        def open_choice(title, _options):
            if title == "Plugins":
                return "Monitor layout  (installed)"
            return "Open"

        self.assertEqual(run_store(chooser=open_choice, opener=lambda row: opened.append(row["id"]), source=ROOT), "Open")
        self.assertEqual(opened, ["monitors"])

    def test_install_script_uses_the_checkout(self):
        env = os.environ.copy()
        env["UP_PLUGINS_HOME"] = self.home
        env.pop("UP_PLUGINS_SOURCE", None)
        subprocess.run(["./install.sh"], cwd=ROOT, env=env, check=True)
        run_env = os.environ.copy()
        run_env["UP_PLUGINS_HOME"] = self.home
        run_env.pop("UP_PLUGINS_SOURCE", None)
        run_env.pop("PYTHONPATH", None)
        completed = subprocess.run(
            [str(Path(self.home) / ".local/bin/up-ai"), "summary"],
            cwd=self.home,
            env=run_env,
            check=True,
            text=True,
            capture_output=True,
        )
        self.assertIn("No AI use recorded", completed.stdout)


class ToolTests(HomeCase):
    def test_monitor_layout(self):
        outputs = parse_xrandr(XRANDR)
        self.assertEqual([item["name"] for item in outputs], ["eDP-1", "HDMI-1"])
        placed = place(outputs, "HDMI-1", "left-of", "eDP-1")
        moved = next(item for item in placed if item["name"] == "HDMI-1")
        self.assertEqual(moved["x"], -2560)
        primary = set_primary(placed, "HDMI-1")
        scaled = set_scale(primary, "eDP-1", "1.5")
        folder = Path(self.home) / "layouts"
        save_profile(scaled, folder)
        loaded = load_profile(scaled, folder)
        argv = xrandr_argv(loaded)
        self.assertLess(argv.index("eDP-1"), argv.index("1.5x1.5"))
        self.assertLess(argv.index("1.5x1.5"), argv.index("HDMI-1"))
        self.assertLess(argv.index("HDMI-1"), argv.index("--primary"))

    def test_lock_rewrite_keeps_other_lockers(self):
        original = 'Exec=xautolock -locker "xscreensaver-command -lock"'
        self.assertEqual(rewrite_locker(original, "up-lock now"), original)
        changed = rewrite_locker('Exec=xautolock -locker "i3lock -c 000000"', "up-lock now")
        self.assertIn('-locker "up-lock now"', changed)

    def test_notification_history(self):
        items = consume(NOTIFY.splitlines(keepends=True))
        self.assertEqual(items[0]["summary"], "Download finished")
        self.assertEqual(items[1]["body"], "Desk layout")
        self.assertEqual(parse_notify_block(NOTIFY.split("signal time=2", 1)[0]), items[0])
        record("Up", "Saved", "Desk layout", now=10)
        record("Up", "Saved", "Desk layout", now=11)
        record("Up", "Saved", "Desk layout", now=13)
        lines = history_path().read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)

    def test_power_profile_and_lid(self):
        calls = []
        self.assertEqual(set_profile("power-saver", calls.append), "power-saver")
        self.assertEqual(calls, [["powerprofilesctl", "set", "power-saver"]])
        self.assertEqual(load_settings()["profile"], "power-saver")
        self.assertEqual(lid_dropin("lock"), "[Login]\nHandleLidSwitch=lock\n")
        stage_lid("ignore")
        self.assertIn("HandleLidSwitch=ignore", (config_dir() / "power-lid.conf").read_text(encoding="utf-8"))
        with self.assertRaises(SystemExit):
            set_profile("turbo", calls.append)

    def test_ai_usage_stays_local(self):
        path = Path(self.home) / "ai-usage.json"
        moment = 2_000_000
        log_use("openai", 10, "old", now=moment - WEEK - 1, path=path)
        log_use("openai", 5, "x" * 121, now=moment - 10, path=path)
        self.assertEqual(summary(now=moment, path=path), {"openai": 5})
        note = json.loads(path.read_text(encoding="utf-8"))["entries"][1]["note"]
        self.assertEqual(len(note), 120)
        with self.assertRaises(SystemExit):
            log_use("OpenAI", 1, path=path)


if __name__ == "__main__":
    unittest.main()
