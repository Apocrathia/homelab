# podman_api_service

Rootless podman with a TLS-fronted Docker-compat API on tcp/2376. The whole
stack — podman, its socket-activated API (`podman.socket` user unit +
`--time=0` drop-in), and the stunnel mTLS front — runs as a dedicated
unprivileged service user under a lingering systemd user manager;
containers get subid-mapped user namespaces below it, and rootless
container networking uses pasta (the containers.conf default on this
stack).

Debian trixie's podman (5.4.x) has no TLS flags on `podman system service`
(upstream added `--tls-cert`/`--tls-key`/`--tls-client-ca` in 6.0), so
stunnel4 terminates mTLS (`verifyChain` + `CAfile`) and proxies to the
rootless unix socket — see `tasks/main.yml` for the grounding.

The PKI is an own RSA-4096 CA (community.crypto): server cert SANs are the
inventory hostname + the host IP; client material lands in
`/var/lib/podman/client/` (`ca.pem`/`cert.pem`/`key.pem` — docker-py's
`DOCKER_CERT_PATH` filenames) as the handoff for the 1Password item
`docker-client-cert`. `DOCKER_HOST` stays the Docker-API env var
(`tcp://<ip>:2376`).

Compat API: podman 5.4.x advertises Docker API 1.41 (minimum 1.24). moby
clients negotiate down via the `/_ping` `Api-Version` header; docker-py
7.x defaults to 1.41. `DOCKER_API_VERSION=1.41` pins a client if needed.

Firewall: adds exactly one ufw allow — the API port from the Kubernetes
node range. ufw install, default-deny, and SSH stays with
[`roles/hardening`](../hardening); pair the two in the playbook.
