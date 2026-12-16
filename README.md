# Up plugins

Plugin store for Up Linux. On an Up machine, Setup then Plugins opens it. Each job has one plugin. Installing another plugin for that job switches the job over.

## Install

Clone this repository and run:

```sh
./install.sh
```

That puts `up-store` and `up-plugin` on `~/.local/bin` and installs the default plugins. This checkout stays the source. After `git pull`, `up-plugin update ID` installs the newer copy.

A default plugin has one sidecar beside its directory: `plugins/<id>.default`. The installer installs those. A plugin with no sidecar is not installed. It can still be installed later from the store.

A whole number in that sidecar is the plugin's default place on the bar, left to right. A smaller number sits further left. A sidecar with no number still marks a default plugin, and that plugin is not a bar item. Setup, then Bar order, writes `~/.config/upquick/bar-order` for one person. That file replaces the default order. Reset removes it.

The published list is [catalog.json](catalog.json):

https://raw.githubusercontent.com/calledtoconstruct/up-plugins/main/catalog.json

## Plugins

The bar cards are Calendar, Volume, Weather, World clock, and Battery. Each one is shown on the Up Quick bar and opens its card from that item.

- Monitor layout (`up-monitors`) remembers the connected screens and puts that arrangement back at login.
- Lock screen (`up-lock`) picks the lock color. The session menu and idle lock use it.
- Notifications (`up-notify`) keeps a local history. Another notifications plugin can take this job.
- Power (`up-power`) sets a power profile, sleeps, and records what closing the lid does. Applying the lid action to logind needs sudo on the Up machine. The battery meter stays the UpQuick battery card.
- AI usage (`up-ai`) counts tokens by provider on this machine. Nothing is sent off the machine.

The pickers are the same kind of window as the Up power picker.

## Commands

```sh
up-plugin list
up-plugin install monitors
up-plugin update monitors
up-plugin remove monitors
up-store
```
