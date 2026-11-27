# tasks: touchkio role logic

`main.yml` fails fast on missing config (dashboard URL, MQTT credentials
when enabled, unsupported architecture), then gates the `.deb`
download/install on an installed-vs-desired version diff, enables linger
for the kiosk user, and templates the systemd user unit and
`Arguments.json` (restart handler on change).

> **Navigation**: [← Back to touchkio README](../README.md)
