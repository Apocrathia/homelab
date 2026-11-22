# group_vars: non-secret defaults for all hosts

`all.yml` holds the site-wide values: timezone, login user, the ansible service
account and its deploy key, the common package list, and staged devsec hardening
overrides. `steamos.yml` gates `roles/common` to SteamOS's durable surfaces.
Nothing secret belongs here.

> **Navigation**: [← Back to inventory README](../README.md)
