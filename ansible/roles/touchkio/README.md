# touchkio

TouchKio kiosk (HA dashboards) on the dashboard pis. The role installs the
upstream GitHub-release `.deb` (binary lands at `/usr/bin/touchkio`), keeps
the installed version pinned to what `touchkio_version` asks for, and writes
the two files upstream's `install.sh` would leave behind for the running
user: the systemd USER unit at
`~/.config/systemd/user/touchkio.service` (content faithful to upstream;
`ExecStart` takes no arguments) and `~/.config/touchkio/Arguments.json`,
both owned by the kiosk user (`touchkio_user`, the global login user by
default).

## Version gate

Same shape as `roles/ollama`: each apply probes the installed version
(`dpkg-query`) and only downloads and `apt`-installs the `.deb` when it
differs from the pin. Unlike ollama there is no `"latest"` — dashboard
stability prefers a concrete pin Renovate can bump. `allow_downgrade`
keeps a pin rollback working. The gate compares dpkg's `Version` field
verbatim against `touchkio_version`, so the pin uses the bare form
(`"1.6.0"`, no `v` prefix — the release URL adds it).

Only `arm64` and `x64` builds exist; any other architecture fails the run
before touching the host.

## User-unit mechanics

The unit is a systemd USER unit, so the user manager must exist without a
login: `loginctl enable-linger` (idempotent via its sentinel file). The
pis autologin the kiosk user into a labwc Wayland session anyway; linger
keeps the unit independent of that session. All `systemctl --user` calls
run as the kiosk user with `XDG_RUNTIME_DIR=/run/user/<uid>` — become from
root does not set it, and without it `systemctl --user` cannot find the
user bus.

The unit sets `Environment=DISPLAY=:0` and
`Environment=WAYLAND_DISPLAY=wayland-0` (a deliberate deviation from
upstream's unit): the user manager does not inherit session variables,
and the `/usr/bin/touchkio` wrapper refuses to start without `$DISPLAY`.
Upstream's `install.sh` exports the same pair for interactive launches.

## Launch environment

`Arguments.json` carries `ozone_platform: wayland`
(`touchkio_ozone_platform`, default `wayland`): Electron's X11/XWayland GL
path fails on trixie Pis (ANGLE reports no backing OpenGL context); the
native Wayland ozone platform is the verified path under labwc.

## First-run HA login is manual

The first HA login happens once, in the kiosk's on-screen browser, by the
operator. The app stores the session credentials elsewhere under
`~/.config/touchkio/`; that step is not automatable. The role only
templates `Arguments.json` and never touches the rest of the directory, so
applies never wipe the session.

## MQTT credentials

`touchkio_mqtt_user` and `touchkio_mqtt_password` have no defaults on
purpose. `playbooks/dashboards.yml` delivers them from 1Password
(`touchkio-secrets` item in the `Secrets` vault, fields `mqtt-user` and
`mqtt-password`); never in git. With MQTT enabled and credentials
undefined the role fails fast; the guard is skipped in check mode so
wiring can be validated without secrets. The `Arguments.json` task is
`no_log` — the file carries the MQTT password and `--diff` would print it;
inspect the rendered file on the host instead.

TouchKio stores `mqtt_password` in `Arguments.json` AES-256-CBC-encrypted
(plaintext values make the whole file unparseable: "Invalid
initialization vector", and the app exits). The role reads
`/etc/machine-id` from the kiosk and renders the encrypted blob on the
controller via `filter_plugins/touchkio_encrypt.py` (scrypt machine-id
key, same recipe as upstream; deterministic IV so identical inputs render
an identical blob and applies stay idempotent).

## Check-mode shape

A `--check` run evaluates every gate for real (version probe, uid
resolution, fail-fast on missing config) but skips the `.deb` install
(`get_url` does not download under `--check`), the user-unit enable, and
the restart handler: none of that can converge against files check mode
never wrote. Same trade-off as ollama's and kopia's check-mode skips.
