# fleetd

Enrolls Linux hosts into the **Home fleet** of the homelab FleetDM server
(`fleet.gateway.services.apocrathia.com`, public Let's Encrypt cert; no CA
wiring). fleetd on Linux is the `orbit` systemd service, shipped as the
`fleet-osquery` package.

Enrollment only:

- **No version management.** fleetd self-updates via Fleet's TUF channel;
  the role installs the package once and never upgrades or pins it.
- **No config beyond enrollment.** The role owns `/etc/fleet/enroll.env`
  and the `orbit.service` drop-in that loads it; queries, policies, and
  agent options are owned by the Fleet server.
- **No package repo.** There is no public apt/yum repo or installer URL
  for fleetd. The operator builds secret-less packages on the laptop with
  `fleetctl package --type=deb|rpm --enable-scripts` (`--enable-scripts`
  because the Home fleet enables controls.scripts) and passes the
  controller-local path; the role copies that artifact to the host.

## Variables

| Variable               | Default / Source                         | Notes                                               |
| ---------------------- | ---------------------------------------- | --------------------------------------------------- |
| `fleetd_fleet_url`     | `roles/fleetd/defaults/main.yml`         | Home fleet endpoint.                                |
| `fleetd_enroll_secret` | `fleetdm-secrets` / `home-enroll-secret` | Required; CI injects it, local runs pass `-e`.      |
| `fleetd_deb_path`      | `""`                                     | Controller-local deb; first install on Debian only. |
| `fleetd_rpm_path`      | `""`                                     | Controller-local rpm; first install on Fedora only. |

## Enrollment flow

1. Reads whether `fleet-osquery` is installed and whether
   `/opt/orbit/secret-orbit-node-key.txt` exists; fleetd writes that node
   key after the server accepts the host, so the file is the enrollment
   gate.
2. Fails loudly when the enroll secret is missing (CI injects it from
   1Password; local runs pass `-e fleetd_enroll_secret=...`) or when a new
   install has no artifact path. Both gates skip in check mode.
3. Installs the package when absent (Debian: `apt deb:`, Fedora: `dnf`);
   the package enables and starts `orbit`.
4. Always converges `/etc/fleet/enroll.env` (0600, `no_log`) and the
   `/etc/systemd/system/orbit.service.d/10-fleet-enroll.conf` drop-in
   (`EnvironmentFile=`). The package does not mark `/etc/default/orbit`
   as a conffile, so editing it directly would be lost on reinstall; the
   drop-in is the supported override.
5. Restarts `orbit` only when the config changed or the package was just
   installed, then waits up to 120s for the node key and fails loudly if
   enrollment never completes.

## Usage

```bash
# First enrollment, from the laptop (artifacts are controller-local):
ansible-playbook playbooks/fleetd.yml --limit ians-gaming-pc --diff \
  -e fleetd_enroll_secret=... \
  -e fleetd_rpm_path=$HOME/Downloads/fleet-osquery.rpm

# Steady state: site.yml / CI converge the enroll config; enrolled hosts
# need neither the artifacts nor a restart.
ansible-playbook playbooks/fleetd.yml --check --diff
```

## Notes

- `fleet` group membership is the opt-in: `ians-gaming-pc` (Fedora)
  today. The `game` VM, the unifi-os appliance, and the SteamOS hosts are
  deliberately outside the group (Fleet tracks devices, not VMs).
- Secret handling: the enroll secret never lands in Git; CI pulls it from
  the `fleetdm-secrets` 1Password item (vault `Secrets`) via
  `ci/fetch_op_secrets.py`, and the env-file task runs under `no_log`.
