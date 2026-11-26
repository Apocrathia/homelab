# tasks: fleetd role logic

`main.yml` reads the install and enrollment state, gates on the enroll
secret and package artifact, installs the fleet-osquery package when absent
(per OS family), converges `/etc/fleet/enroll.env` plus the orbit.service
drop-in, and waits for the orbit node key as the enrollment gate.

> **Navigation**: [← Back to fleetd README](../README.md)
