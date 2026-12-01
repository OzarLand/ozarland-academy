---
title: "Galera (MariaDB)"
description: "The study of Galera on OKD: mariadb-operator, the active-passive Service, bootstrap from the reported seqno, databases and accounts, backup and restore."
tags: [galera, mariadb, bootstrap, backup, restore, databases, bugs]
---

# Galera (MariaDB)

This page is the starting point for Galera, run by `mariadb-operator` from the `Galera` resources that
`openstack-operator` creates out of `spec.galera.templates` (`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:520-562`)
[CODE]. The lab has two instances, `openstack` for the API databases and `openstack-cell1` for the cell, each with one
replica and a 5Gi volume (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:43-53`) [CODE]. Each
instance is a StatefulSet `<name>-galera` with parallel pod management and a volume claim template `mysql-db`
(`mariadb-operator/internal/mariadb/statefulset.go:44-63`) [CODE].

Three behaviours set it apart from the `mariadb` role of Kolla-Ansible [CODE]:

- **Active-passive behind one Service.** The Service of an instance selects a single pod by its name
  (`statefulset.kubernetes.io/pod-name`), first `<name>-galera-0`; a notification script run by Galera moves the
  selector when the cluster changes (`mariadb-operator/internal/mariadb/service.go:8-38`,
  `mariadb-operator/templates/galera/bin/mysql_wsrep_notify.sh:197-240`). The operator keeps the current value when it
  patches the Service (`mariadb-operator/internal/controller/galera_controller.go:700-708`). There is no HAProxy or
  ProxySQL in front.
- **Bootstrap is decided by the operator.** After a full stop it waits until every replica has reported its state,
  takes the node marked `safe_to_bootstrap`, otherwise the highest `seqno`
  (`mariadb-operator/internal/controller/galera_controller.go:130-184`). This replaces `kolla-ansible mariadb_recovery`.
- **`replicas` is 0 to 3, default 1.** An even value is accepted with a warning only
  (`mariadb-operator/api/v1beta1/galera_types.go:76-80`, `mariadb-operator/api/v1beta1/galera_webhook.go:185-194`). A
  PodDisruptionBudget of one unavailable pod is created only above one replica
  (`mariadb-operator/internal/controller/galera_controller.go:727-750`): the lab has none.

## Where to look

### Operate

- **Inspect:** `oc get galera -n openstack`, then the pod logs of container `galera`
  ([Inspect service status](../docs/operations/01-inspect-service-status.md)).
- **Restart:** delete the pod; every API that uses the instance fails while it is away. On the lab the single replica
  bootstrapped by itself in about 20 seconds after a pod deletion, a `kill -9` of `mysqld` and a node reboot
  [LAB: 2026-11-11].
- **Back up:** a `GaleraBackup` creates a CronJob, `@daily` by default, with `concurrencyPolicy: Forbid`
  (`mariadb-operator/api/v1beta1/galerabackup_types.go:27-39`,
  `mariadb-operator/internal/mariadb/backup/cronjob.go:15-27`) [CODE]. The script joins the cluster as a Galera
  arbitrator, has a member send a full state transfer to the backup pod, then runs `mysqldump --single-transaction`
  on that local copy (`mariadb-operator/templates/galerabackup/bin/backup_galera:57-110,223-260`) [CODE]. Procedure:
  [Backup and restore §5.2](../docs/lifecycle/05-backup-and-restore.md#52-database-backup-with-galerabackup).
- **Restore:** a `GaleraRestore` has a single field, `backupSource`
  (`mariadb-operator/api/v1beta1/galerarestore_types.go:24-28`), and only starts a pod built from the backup CronJob's
  template (`mariadb-operator/internal/controller/galerarestore_controller.go:219-256`) [CODE]. You run
  `restore_galera` in it with the files to load; the script removes the Service endpoint during the load and puts it
  back after (`mariadb-operator/templates/galerabackup/bin/restore_galera:140-189`) [CODE]. Both instances were
  restored this way on the lab [LAB: 2026-11-12]:
  [What does GaleraRestore really do?](../docs/knowledge-base/backup-and-restore-drills.md#what-does-galerarestore-really-do).

### Impact and risk

- **The database volume is the only copy.** With one replica the claim `mysql-db-<name>-galera-0` holds the only copy
  of every API database. The StatefulSet sets no volume claim retention policy
  (`mariadb-operator/internal/mariadb/statefulset.go:40-70`), so Kubernetes keeps the claims when the StatefulSet is
  deleted; deleting a claim deletes the data [CODE].
- **A restart is a full outage of the instance's APIs:** with one replica there is no other pod for the Service to
  select [CODE: the Service above].
- **Deleting a `MariaDBDatabase` does not drop the database:** the controller only removes its finalizers
  (`mariadb-operator/internal/controller/mariadbdatabase_controller.go:123-139`) [CODE]. Disabling a service therefore
  leaves its schema in Galera.
- **Node drain:** without a PodDisruptionBudget, a drain of the OKD node evicts the pod at once; on the single-node lab
  everything stops anyway ([OKD maintenance impact](../docs/lifecycle/06-okd-maintenance-impact.md)).

### Dependencies

- **Who uses it:** every service operator creates a `MariaDBDatabase` and a `MariaDBAccount` in the instance its
  section names; the account's password is the key `DatabasePassword` of the Secret `<account>-db-secret`
  (`mariadb-operator/api/v1beta1/mariadbaccount_types.go:38-53`,
  `mariadb-operator/api/v1beta1/mariadbdatabase_funcs.go:901,911`) [CODE].
- **Instances of the lab:** every service and cell0 name `openstack`, cell1 names `openstack-cell1`
  (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:90-236`) [CODE]. The lab has seven databases,
  `glance`, `keystone`, `neutron`, `nova-api`, `nova-cell0`, `nova-cell1` and `placement` [LAB: 2026-11-12].
- **Order:** Galera is part of the infrastructure that the control plane creates before the services
  ([Reconciliation flow §1](../concepts/reconciliation-flow.md#1-how-the-order-is-decided)); in a minor update it comes
  after RabbitMQ ([§4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)).

### Evidence

- The restores of both instances, the inconsistencies they leave in Nova, Neutron and OVN, and their repair:
  [Backup and restore drills](../docs/knowledge-base/backup-and-restore-drills.md) [LAB: 2026-11-12].
- The unclean-stop scenario: [Galera and RabbitMQ runbook, scenario A](../docs/troubleshooting/galera-and-rabbitmq.md#scenario-a-galera-pod-not-ready-after-an-unclean-stop).

### Before and after a change

- Before any change of the `galera` section, an image update or an OKD node operation, take a backup and copy it off
  the cluster ([Backup and restore](../docs/lifecycle/05-backup-and-restore.md)).
- After: `oc get galera -n openstack` shows `Ready`, and the Service of each instance selects a running pod:
  `oc get svc openstack -n openstack -o jsonpath='{.spec.selector}'`.

### Known limits and open points

- **Backup retention deletes nothing.** The script lists the files older than `retention` with
  `find ... -print -prune` and never deletes them
  (`mariadb-operator/templates/galerabackup/bin/backup_galera:278-281`) [CODE]. The backup volume fills up; remove old
  files yourself.
- **Backup and restore run without `set -e`.** Both scripts start with `set -eu`, then source `mysql_root_auth.sh`,
  whose second line is `set +eu` (`mariadb-operator/templates/galerabackup/bin/backup_galera:3,167`,
  `mariadb-operator/templates/galerabackup/bin/restore_galera:3,125`,
  `mariadb-operator/templates/galera/bin/mysql_root_auth.sh:2`) [CODE]. A file that fails to load is reported
  `FAILED` and the restore still exits 0; this was reproduced on the lab [LAB: 2026-11-12]
  ([What happens when a restore file fails to load?](../docs/knowledge-base/backup-and-restore-drills.md#what-happens-when-a-restore-file-fails-to-load)).
  Read the output of a restore, not its exit code.
- **The exit handler of the restore is malformed.** It sets the selector to `{$target_pod}`, braces misplaced
  (`mariadb-operator/templates/galerabackup/bin/restore_galera:58`) [CODE]; if the script dies before its end, the
  Service may stay without endpoint. Check the selector after a restore that did not finish.
- How the operator behaves when two of three replicas are lost at once was not tried; the lab has one replica
  [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `mariadb-operator` (`openstack-operators` namespace) |
| Resources | `Galera`; `MariaDBDatabase`, `MariaDBAccount` (created by the service operators); `GaleraBackup`, `GaleraRestore` |
| Section of `OpenStackControlPlane` | `spec.galera.templates.<instance>` |
| Instances on the lab | `openstack`, `openstack-cell1` |
| Workload | StatefulSet `<instance>-galera`, parallel pod management |
| Storage | Claim template `mysql-db`, claims `mysql-db-<instance>-galera-<n>` |
| Service | `<instance>`, port 3306, one active pod selected by name |
| Bootstrap | Chosen by the operator: `safe_to_bootstrap`, else highest `seqno`, once every replica has reported |
| Disruption budget | Only above one replica, one pod unavailable |
| Backup | `GaleraBackup` CronJob, `@daily` by default, `concurrencyPolicy: Forbid` |

## Related

- [RabbitMQ](rabbitmq.md) — the other stateful infrastructure component
- [Configuration, secrets and data](../concepts/configuration-secrets-and-data.md#databases-and-database-accounts) — the
  accounts and their Secrets
- [Backup and restore](../docs/lifecycle/05-backup-and-restore.md) — the procedures
- [Galera (Kolla-Ansible 2026.1)](../../day2/2026.1/components/mariadb/) — the same component deployed by
  Kolla-Ansible
