---
title: "Known bugs and limitations"
description: "The bugs found in the operators and edpm-ansible at the studied commits, and the limitations of the lab, by area, with evidence and status."
tags: [bugs, limitations, galera, backup, dataplane, certificates, edpm-ansible, ovn, healthchecks, infra-operator, okd]
remember:
  - "<code>GaleraBackup</code> retention deletes nothing, and the backup and restore scripts run without <code>set -e</code>: read the output of a restore, not its exit code. <span class=\"ev ev-code\">CODE</span>"
  - "A failed <code>dnf</code> in the bootstrap of a CentOS Stream node passes; the play fails much later. <span class=\"ev ev-code\">CODE</span>"
  - "After a DNS outage of the control plane, the OVN agents of the compute nodes stay disconnected for about 15 minutes; restart them. <span class=\"ev ev-lab\">LAB</span>"
quiz:
  - q: "A <code>GaleraRestore</code> Job ends with exit code 0. Is the restore complete?"
    options: ["Yes", "Not necessarily: a file that fails to load is reported FAILED and the script still exits 0"]
    answer: 1
    explain: "The script sources a helper that runs <code>set +eu</code> <span class=\"ev ev-code\">CODE</span>; this was reproduced on the lab <span class=\"ev ev-lab\">LAB</span>."
    see: "bugs-at-the-studied-commits"
  - q: "The infra-operator crash-loops right after install on a cluster without frr-k8s. What is missing?"
    options: ["The MetalLB operator", "The <code>FRRConfiguration</code> definition, which its BGP controller watches without a check"]
    answer: 1
    explain: "Two other optional watches of the operator are guarded by a lookup in the REST mapper; this one is not <span class=\"ev ev-code\">CODE</span>."
    see: "bugs-at-the-studied-commits"
---

# Known bugs and limitations

The bugs found in the operators and in `edpm-ansible` at the commits the study reads, and the limitations of the lab,
by area, with the evidence and the status of each row. The bugs are those the lab ran into and the sources explain;
the open points are in [What is not known](what-is-not-known.md) and [Open questions](open-questions.md).

> [!NOTE]
> **Key answers**
>
> - **Backups:** retention deletes nothing, the scripts lose `set -e`, and the restore exit handler is malformed
>   ([Galera](../components/galera.md#known-limits-and-open-points)) [CODE].
> - **Data plane:** certificates of a removed node can stay, a failed package install passes on CentOS Stream, the
>   metadata agent's health check always passes, and nothing acts on an unhealthy container
>   ([Data plane](../components/dataplane.md#known-limits-and-open-points)) [CODE].
> - **OVN agents after a DNS outage:** about 15 minutes before they reconnect by themselves [LAB: 2026-11-14].
> - **Platform:** infra-operator needs the `FRRConfiguration` definition, and a 4.22 cluster reports no update
>   ([OKD platform](../components/okd-platform.md#known-limits-and-open-points)) [CODE] [LAB: 2026-11-13].
> - **Lab limitations:** one node, no block or object storage, gateway failover needs three compute nodes, packages on
>   the compute nodes move ([Limitations of the lab](#limitations-of-the-lab)).

## Bugs at the studied commits

| Area | Issue | Evidence | Status |
|---|---|---|---|
| Galera backup | Retention lists the old backups with `find ... -print -prune` and deletes none; each backup also keeps a full copy of the database on its volume | `mariadb-operator/templates/galerabackup/bin/backup_galera:278-281` [CODE] | Present at `807dc39`; delete old backups yourself |
| Galera backup and restore | Both scripts start with `set -eu`, then source a helper whose second line is `set +eu`: a failed file is reported `FAILED` and the restore exits 0 | `mariadb-operator/templates/galerabackup/bin/backup_galera:3,167`, `mariadb-operator/templates/galerabackup/bin/restore_galera:3,125`, `mariadb-operator/templates/galera/bin/mysql_root_auth.sh:2` [CODE]; reproduced [LAB: 2026-11-12] | Present at `807dc39`; read the output, not the exit code |
| Galera restore | The exit handler sets the Service selector to `{$target_pod}`; if the script dies early, the Service may stay without endpoint | `mariadb-operator/templates/galerabackup/bin/restore_galera:58` [CODE] | Present at `807dc39`; check the selector after an unfinished restore |
| Data plane certificates | The certificates of nodes that left the NodeSet are deleted only while the NodeSet has an undeployed configuration; when an old deployment matches, the cleanup is skipped and cert-manager keeps renewing them | `openstack-operator/internal/dataplane/cert.go:90-91,305-360`, `openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:579-586` [CODE]; seen after both scale-ins [LAB: 2026-11-13] | Present at `fdd663b`; delete them by hand |
| Data plane bootstrap | The package task fails only on `redhat`, and the `rpm -V` check only on `%verify` in its error output: a `dnf` failure passes on CentOS Stream | `edpm-ansible/roles/edpm_bootstrap/tasks/packages.yml:44-64` [CODE]; the play stopped later on an LVM task [LAB: 2026-11-14] | Present at `d38e6bb` |
| Data plane health checks | The metadata agent's check is `true`; the units restart on exit only, so an `unhealthy` container is left as it is | `edpm-ansible/roles/edpm_neutron_metadata/files/healthchecks/ovn_metadata_agent/healthcheck:1-3`, `edpm-ansible/roles/edpm_container_manage/templates/systemd-service.j2:1-25` [CODE]; `ovn_controller` stayed `unhealthy` 8 to 15 minutes [LAB: 2026-11-14] | Present at `d38e6bb`; monitor the agent list |
| OVN agents and DNS | After a DNS outage of more than about a minute, the agents keep failing after the name resolves again, for about 15 minutes; the Unbound file mounted for them lowers only `cache-max-negative-ttl` | `edpm-ansible/roles/edpm_neutron_metadata/defaults/main.yml:30-37` [CODE]; cause and two candidate settings measured [LAB: 2026-11-14] | Present at `d38e6bb`; restart the two units after an outage |
| Data plane deletion | Deleting a running deployment needs the annotation `dataplane.openstack.org/confirm-delete=true`; the webhook warns that the nodes may be left inconsistent | `openstack-operator/api/dataplane/v1beta1/openstackdataplanedeployment_webhook.go:118-136`, `openstack-operator/api/dataplane/v1beta1/const.go:23-25` [CODE] | Behaviour at `fdd663b`; the annotation is not in the operator's documentation that the study read |
| Data plane scale-in | The operator does nothing on a node that leaves the NodeSet: compute service, agents, SSH host keys and the node's own state stay | `openstack-operator/internal/dataplane/deployment.go:62-140` [CODE]; [LAB: 2026-11-12] | Behaviour at `fdd663b`; follow the [scale-in steps](../components/dataplane.md#removing-a-node-scale-in) |
| infra-operator | The BGP controller watches `FRRConfiguration` with no check that the kind exists, while two other optional watches are guarded; without the definition the operator crash-loops | `infra-operator/internal/controller/network/bgpconfiguration_controller.go:355-365`, `infra-operator/internal/controller/rabbitmq/transporturl_controller.go:762`, `infra-operator/internal/controller/instanceha/instanceha_controller.go:878` [CODE]; [LAB: 2026-11-11] | Present at `cd6b239`; the lab installs the definition alone |
| OKD updates | A cluster installed with 4.22 keeps the release controller as update source and the channel `stable-scos-4`: `oc adm upgrade` reports no update, while the OKD update service offers 5.0 builds on its own channels | [LAB: 2026-11-13] | Seen on `4.22.0-okd-scos.10`; [OKD upgrade](../operations/okd-upgrade.md) |

## Limitations of the lab

| Limitation | What it means | Where |
|---|---|---|
| One OKD node | Any restart of `okd-0` stops the OpenStack control plane; a drain has nowhere to go | [OKD platform](../components/okd-platform.md), [R13](../risk/risk-register.md#r13), [R14](../risk/risk-register.md#r14) |
| No block or object storage | Cinder and Swift are disabled; instances use ephemeral disks | [Services not deployed](../components/not-deployed.md) |
| Local storage on one disk | Control plane data lives on the node's root volume; losing it loses the cloud | [R15](../risk/risk-register.md#r15) |
| Gateway failover | With two compute nodes, the loss of the gateway node cuts outbound traffic of instances without a floating IP; three nodes fail over by themselves | [LAB: 2026-11-13]; [Open questions](open-questions.md) |
| Planned gateway move | With more than one compute node, moving the router gateway leaves the router address unreachable until the chassis address mapping is removed on the new gateway node | [LAB: 2026-11-12]; [Open questions](open-questions.md) |
| No public connectivity for instances | Floating IPs are reachable inside the lab only | [Architecture](../installation/architecture.md) |
| Moving package repositories | The catalog is pinned by digest, but the compute node packages (`current-podified`, `antelope`) depend on the day of the deployment | [Versions](../reference/versions-and-validation.md) |
| EOL platform stream | OKD 4.22 receives no further builds | [OKD upgrade](../operations/okd-upgrade.md) |
| Password rotation is two steps | A new value in `osp-secret` rolls the service; the Keystone user keeps the old one until it is changed too | [R1](../risk/risk-register.md#r1) |
| The `update` service updates the host | A full package update of the compute node, kernel included, without a reboot | [R11](../risk/risk-register.md#r11) |
| Short-lived certificates during the first day | A cluster stopped during its first 24 hours and started after that comes back with expired node certificates | [OKD node maintenance](../operations/okd-node-maintenance.md) |
| One environment | Everything ran on one deployment, on one host cloud, with KVM on the compute node and behind an HTTPS proxy | [Method and limits](../reference/method-and-limits.md) |

## Related

- [What is not known](what-is-not-known.md) — what neither the sources nor the lab establish
- [Open questions](open-questions.md) — what the lab saw and could not explain
- [Risk register](../risk/risk-register.md) — the rated risks behind several rows
