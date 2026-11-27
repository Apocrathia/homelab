# handlers: touchkio role handlers

`main.yml` restarts the user unit (with a user-scope daemon-reload in the
same call) when either template changes; it runs as the kiosk user with
`XDG_RUNTIME_DIR` set and skips check mode.

> **Navigation**: [← Back to touchkio README](../README.md)
