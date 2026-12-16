# Menu plugin

The Go menu is a replaceable plugin. It uses the active theme, lists applications on an Apps page, and a typed query reaches every page and every application.

## Why

Super+Space opens the menu a page at a time, and typing only filters that page. Super+Alt+Space opens a separate application launcher. The menu should be one plugin, so another menu can take its place, and one search should find a buried item or an application.

## Behavior

- One role, `menu`. The default plugin is `menu`, command `up-menu`. It is not a bar item.
- Super+Space and the bar button open it. When it is installed, the system menu script hands the window to `up-menu`. `--invoke` stays in the script and does not open the plugin.
- The window is rofi, with `-theme` set to `~/.config/rofi/theme.rasi` when that file exists, otherwise the stock theme shipped with Up. Width and lines stay in the theme file.
- With nothing typed, the current page is at the top. Every other page and leaf is in the same list as `Setup / WiFi` or `Apps / Firefox`, so typing filters the whole tree. Choosing a page opens it. Choosing a leaf runs it. Escape or an empty choice goes back, and leaves the menu from Go.
- Applications come from the desktop files rofi would list: skip `Hidden` and `NoDisplay`, honor `OnlyShowIn` and `NotShowIn` when a desktop is set, skip a missing `TryExec`, and let the user file win over a system file with the same id. Launch with `dex`, or `gtk-launch` when `dex` is absent.
- Super+Alt+Space still exists. It opens this menu already on Apps. Until the plugin is installed, that key opens the old application launcher.
- Add-on rows on Go and Install are in the tree and run through the existing menu handlers.
- The shell still performs the menu actions (`up-system-menu --invoke`).

## Out of scope

A new drawn window. Rebuilding the published ISO or the UpQuick package. The bar button keeps calling the system menu script.
