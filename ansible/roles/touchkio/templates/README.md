# templates: touchkio role files

`touchkio.service.j2` is the upstream install.sh unit, verbatim.
`Arguments.json.j2` renders the app's whole config surface; the MQTT block
appears only when `touchkio_mqtt_enabled` is true.

> **Navigation**: [← Back to touchkio README](../README.md)
