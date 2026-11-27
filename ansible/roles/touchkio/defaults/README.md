# defaults: touchkio role variables

`main.yml` holds the version pin (concrete release, no `latest`), the
release asset base URL, the kiosk user (global login user by default), the
`Arguments.json` surface (`web_url` has no default; group_vars or
host_vars must set it), and the opt-in MQTT settings. The MQTT credentials
are deliberately absent — the playbook supplies them from 1Password.

> **Navigation**: [← Back to touchkio README](../README.md)
