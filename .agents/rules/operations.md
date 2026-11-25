---
alwaysApply: false
description: Operational practices; backups, system updates, recovery planning, hardware/software inventory
---

# Maintenance and Operations

- Schedule regular system updates.
- Verify backup and restore procedures (don't just trust they work; test them).
- Monitor system performance.
- Conduct periodic security reviews.
- Document operational procedures.
- Maintain system recovery plans.
- Keep inventory of hardware and software.

## Quality assurance during ops work

- Test changes safely.
- **Validate manifests locally as much as possible** before applying to cluster (`kubectl kustomize`, `helm template`, etc.).
- Maintain consistent standards across the project.
- Document testing procedures.
- Verify changes meet requirements.
- Have rollback plans for changes.
- **Do not alter the cluster without permission**: confirm before running any destructive commands.

## SAFETY comments in scripts

In scripts (shell/Python under `scripts/`, CI YAML, skill procedure scripts),
any cluster-mutating or destructive call (`kubectl delete`, `--force`,
`--grace-period=0`, `helm uninstall`, `flux suspend`, database drop/restore)
carries an adjacent one-line constraint comment naming why it is safe here.
Scripts and constraint-style comments only; manifests keep their own comment
policy ([`gitops.md`](./gitops.md)).
