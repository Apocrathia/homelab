# inventory: Ansible hosts and groups

`hosts.yml` defines the desktops and servers, the purpose-group opt-ins
(kopia, ollama) that the playbooks target, and the `steamos` OS-contract
group (immutable-root SteamOS; durable surfaces only). Non-secret vars live
in `group_vars/` and `host_vars/`; secrets stay in 1Password.

> **Navigation**: [← Back to Ansible README](../README.md)
