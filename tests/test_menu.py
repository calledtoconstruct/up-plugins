import tempfile
import unittest
from pathlib import Path

from up_store.tools.menu import (
    filter_rows,
    invoke_argv,
    launch_argv,
    list_apps,
    parse_desktop,
    rofi_command,
    rows,
    run,
    theme_path,
)


FIREFOX = """[Desktop Entry]
Name=Firefox
Exec=firefox %u
"""

HIDDEN = """[Desktop Entry]
Name=Secret
Exec=secret
NoDisplay=true
"""

LATER_GROUP = """[Desktop Entry]
Name=Visible
Exec=visible
[Desktop Action Extra]
NoDisplay=true
"""

GNOME_ONLY = """[Desktop Entry]
Name=Gedit
Exec=gedit
OnlyShowIn=GNOME;
"""


class DesktopTests(unittest.TestCase):
    def test_hidden_and_nodisplay_are_skipped(self):
        self.assertIsNone(parse_desktop(HIDDEN))
        self.assertEqual(parse_desktop(LATER_GROUP)["name"], "Visible")

    def test_onlyshowin_keeps_an_app_when_the_desktop_is_unset(self):
        self.assertIsNone(parse_desktop(GNOME_ONLY, desktop="i3"))
        self.assertEqual(parse_desktop(GNOME_ONLY, desktop="")["name"], "Gedit")

    def test_notshowin_hides_the_current_desktop(self):
        text = "[Desktop Entry]\nName=Skip\nExec=skip\nNotShowIn=i3;\n"
        self.assertIsNone(parse_desktop(text, desktop="i3"))
        self.assertEqual(parse_desktop(text, desktop="GNOME")["name"], "Skip")

    def test_missing_tryexec_is_skipped(self):
        text = "[Desktop Entry]\nName=Gone\nExec=gone\nTryExec=gone\n"
        self.assertIsNone(parse_desktop(text, which=lambda _name: None))
        self.assertEqual(parse_desktop(text, which=lambda _name: "/bin/gone")["name"], "Gone")

    def test_user_file_wins_and_duplicate_names_stay_distinct(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            user = root / "user"
            system = root / "system"
            user.mkdir()
            system.mkdir()
            (system / "files.desktop").write_text(
                "[Desktop Entry]\nName=Files\nExec=files-system\n", encoding="utf-8"
            )
            (user / "files.desktop").write_text(
                "[Desktop Entry]\nName=Files\nExec=files-user\n", encoding="utf-8"
            )
            (system / "files2.desktop").write_text(
                "[Desktop Entry]\nName=Files\nExec=files-two\n", encoding="utf-8"
            )
            found = list_apps([user, system])
            by_id = {item["id"]: item for item in found}
            self.assertEqual(by_id["files"]["exec"], "files-user")
            self.assertNotIn("files-system", [item["exec"] for item in found])
            names = [item["name"] for item in found if item["id"] in ("files", "files2")]
            self.assertEqual(len(names), 2)
            self.assertEqual(len(set(names)), 2)


class TreeTests(unittest.TestCase):
    def apps(self):
        return [{"id": "firefox", "name": "Firefox", "exec": "firefox", "path": "/tmp/firefox.desktop"}]

    def test_go_lists_the_page_then_the_rest_of_the_tree(self):
        labels = [item["label"] for item in rows("main", self.apps(), [])]
        self.assertEqual(
            labels[:9],
            ["Apps", "Learn", "Capture", "Style", "Setup", "Install", "Update", "Session", "System"],
        )
        self.assertIn("Setup / WiFi", labels)
        self.assertIn("Apps / Firefox", labels)
        self.assertIn("Style / Background / Select", labels)
        wifi = next(item for item in rows("main", self.apps(), []) if item["label"] == "Setup / WiFi")
        self.assertEqual(wifi["invoke"], "setup/WiFi")
        extra = next(
            item for item in rows("main", [], [("install", "Extra Install")])
            if item["label"] == "Install / Extra Install"
        )
        self.assertEqual(extra["invoke"], "install/Extra Install")

    def test_apps_page_still_finds_shutdown(self):
        labels = [item["label"] for item in rows("apps", self.apps(), [])]
        self.assertEqual(labels[0], "Firefox")
        self.assertIn("←  Back", labels)
        self.assertIn("System / Shutdown", labels)
        matched = [item["label"] for item in filter_rows(rows("apps", self.apps(), []), "shutdown")]
        self.assertEqual(matched, ["System / Shutdown"])

    def test_run_on_apps_launches_the_chosen_application(self):
        launched = []

        def choose(title, options):
            self.assertEqual(title, "Apps")
            self.assertEqual(options[0], "Firefox")
            return "Firefox"

        run(choose, page="apps", apps=self.apps(), act=launched.append)
        self.assertEqual(launched[0]["app"], "firefox")

    def test_theme_is_passed_through_and_width_stays_in_the_theme(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "home"
            root = Path(folder) / "up"
            user = home / ".config/rofi/theme.rasi"
            user.parent.mkdir(parents=True)
            user.write_text("window {}\n", encoding="utf-8")
            stock = root / "configs/rofi/theme.rasi"
            stock.parent.mkdir(parents=True)
            stock.write_text("window {}\n", encoding="utf-8")
            self.assertEqual(theme_path(home, root), user)
            user.unlink()
            self.assertEqual(theme_path(home, root), stock)
        command = rofi_command("Go", Path("/tmp/theme.rasi"))
        self.assertEqual(command[command.index("-theme") + 1], "/tmp/theme.rasi")
        self.assertNotIn("-width", command)
        self.assertNotIn("-lines", command)
        self.assertNotIn("-theme", rofi_command("Go", None))

    def test_launch_and_invoke_commands(self):
        app = {"id": "firefox", "path": "/tmp/firefox.desktop"}
        self.assertEqual(launch_argv(app, True), ["dex", "/tmp/firefox.desktop"])
        self.assertEqual(launch_argv(app, False), ["gtk-launch", "firefox"])
        self.assertEqual(
            invoke_argv("/usr/local/share/up/configs/scripts/system-menu.sh", "setup/WiFi"),
            ["/usr/local/share/up/configs/scripts/system-menu.sh", "--invoke", "setup/WiFi"],
        )


if __name__ == "__main__":
    unittest.main()
