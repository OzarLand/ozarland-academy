---
title: Database operations
description: The 2026.1 mariadb-backup and mariadb-recovery command lines, what their playbooks run, and the risk item and fact-sheet sections behind them.
tags: [mariadb, mariadb-backup, mariadb-recovery, risk]
impact: [recovery]
---

# Database operations

The command lines of the MariaDB backup (`mariadb-backup`) and of the Galera cluster recovery (`mariadb-recovery`) in
2026.1, with what changed since 2025.1 and what has held since 2025.1. What the two playbooks do in detail is described in the sections listed under
[Related](#related).

> [!WARNING]
> `mariadb-recovery` stops every MariaDB node, even healthy ones, and bootstraps from the highest seqno: a full DB
> outage ([R18](../risk/risk-register.md#r18)). The stop and the seqno comparison run only when
> `mariadb_recover_inventory_name` is not set; with `-e mariadb_recover_inventory_name=<host>` the playbook bootstraps
> from that host directly (`roles/mariadb/tasks/recover_cluster.yml:7-99`,
> `roles/mariadb/tasks/recover_cluster.yml:101-103`) [CODE]. The precautions of R18 are "Only when the cluster is
> fully down; identify the node with the highest seqno manually first".

```bash
kolla-ansible mariadb-backup -i multinode               # full (default) or --incremental
kolla-ansible mariadb-recovery -i multinode             # ONLY when the whole Galera cluster is down
```

**Since 2025.1: the command names** [CODE]. The Python command line registers `mariadb-backup` and
`mariadb-recovery`, with hyphens (`pyproject.toml:51-52`); the 2024.1 names `mariadb_backup` and `mariadb_recovery` are not
registered any more, so scripts and cron entries that call them must be updated. `mariadb-backup` runs
`mariadb-backup.yml` with `kolla_action=backup` and `mariadb_backup_type` set by `--full` (default) or `--incremental`
(`kolla_ansible/cli/commands.py:465-495`); `mariadb-recovery` runs `mariadb-recovery.yml` with `kolla_action=deploy`
(`kolla_ansible/cli/commands.py:498-509`), and the playbook itself sets `mariadb_recover: true`
(`mariadb-recovery.yml:12-13`). **Since 2026.1:** the two playbook files are renamed with hyphens too
(`mariadb_backup.yml` and `mariadb_recovery.yml` in 2025.1); a wrapper that calls `ansible-playbook` on the old file
names must be updated. **Still holds in 2026.2:** both plays set `max_fail_percentage`, from
`mariadb_backup_max_fail_percentage` or `mariadb_recovery_max_fail_percentage`, then `kolla_max_fail_percentage`, then
100 (`mariadb-backup.yml:4-7`, `mariadb-recovery.yml:4-7`); with the default 100 nothing changes ([Write config first,
apply in controlled batches §1.3](controlled-batches.md#13-stop-a-rolling-run-on-failures-max_fail_percentage)).

**Backup.** [CODE] The backup runs on the first host of each MariaDB shard group (`mariadb_backup_host`,
`roles/mariadb/defaults/main.yml:87`; one shard, hence the first `mariadb` host, unless `mariadb_shard_id` is set per
host, `group_vars/all/mariadb.yml:30-39`). **Since 2026.1:** only hosts of the default shard qualify
(`mariadb_backup_possible`, `roles/mariadb/defaults/main.yml:91`); in 2025.1 that limit applied with HAProxy only. It runs in a one-shot `mariabackup` container
started from the image of the running MariaDB container, or the configured image when there is none
(`roles/mariadb/tasks/backup.yml:2-35`), which writes to the `mariadb_backup` volume
(`roles/mariadb/tasks/backup.yml:31`) with `kolla_mariadb_backup.sh` (`roles/mariadb/tasks/backup.yml:16`). The play
runs the role only when `enable_mariabackup` is on (default `no`, `group_vars/all/mariadb.yml:3`; `mariadb-backup.yml:8-11`).
The backup's `my.cnf`, its `config.json` and the backup user are not created by the backup play: they come from the
config and post-deploy steps of a deploy or reconfigure run with `enable_mariabackup: yes`
(`roles/mariadb/tasks/config.yml:12-37`, `:67-77`, `roles/mariadb/tasks/register.yml:38-76`, `mariadb.yml:86-90`) [CODE]. The
backup schema (`mysql`) and the backup user's privileges are the same as in 2025.1
(`roles/mariadb/defaults/main.yml:88`, `roles/mariadb/tasks/register.yml:52-53`,
`roles/mariadb/tasks/register.yml:72-73`).

**Since 2025.1** [CODE]:

- **The backup reads the backup host itself.** The client in `backup.my.cnf` connects to `api_interface_address` and
  `mariadb_port` (`roles/mariadb/templates/backup.my.cnf.j2:5-6`), that is the MariaDB server of the node whose datadir
  the container mounts at `/var/lib/mysql` (`roles/mariadb/tasks/backup.yml:30`). In 2024.1 it went through
  `database_address`, the internal FQDN, so with ProxySQL the server it talked to could be another node. **Changed in
  2026.1:** the backup user is always `backup_shard_<id>` (`roles/mariadb/defaults/main.yml:89`); the 2025.1 `backup`
  user of the HAProxy mode is gone with that mode.
- **New file layout in the `mariadb_backup` volume** (kolla `kolla/docker/mariadb-server/backup.sh:7-52`). A full
  backup goes to `full-<dd-mm-YYYY-epoch>/mysqlbackup-<dd-mm-YYYY-epoch>.qp.xbc.xbs.gz` and its path is recorded in
  `last_full_file` (`:9-21`); 2024.1 wrote `mysqlbackup-<date>.qp.xbc.xbs.gz` at the top of the volume and recorded the
  date in `last_full_date`. An incremental backup now unpacks the last full backup to a temporary directory, takes a
  delta against it with `--incremental-basedir` and writes it to `incr-<time>-since-<full date>/` (`:25-52`); it
  **fails with "No full backup file found."** when `last_full_file` does not exist (`:28-31`). Consequence: after an
  upgrade from 2024.1, take a full backup before the first incremental one, and update any tooling that reads
  `last_full_date` or expects the old file names. The script is unchanged in 2026.2 (kolla `kolla/docker/mariadb-server/backup.sh`,
  identical to 2025.1). [NOT AVAILABLE] The restore steps for the new layout, and the disk
  space the temporary copy of the full backup needs; to be confirmed by the community.
- **The replica variable is not used.** With ProxySQL `group_vars/all/mariadb.yml:42` sets `mariadb_backup_target` to
  `replica`, but no task reads it, and the kolla image's `kolla_mariadb_backup_replica.sh` (kolla
  `kolla/docker/mariadb-server/Dockerfile.j2:56`) is still never called in 2026.1: the backup task runs
  `kolla_mariadb_backup.sh` ([fact sheet B
  §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities),
  item 13).

**Recovery.** [CODE] The recovery play applies the whole role with `kolla_action=deploy`, so config and
check-containers run first, then `bootstrap.yml` skips the fail-fast guards and includes `recover_cluster.yml`
(`roles/mariadb/tasks/deploy.yml:1-15`, `roles/mariadb/tasks/bootstrap.yml:1-13`,
`roles/mariadb/tasks/lookup_cluster.yml:20-27`). Without a given host, every node is stopped, runs a
`mariadb_wsrep_recovery` one-shot with `--wsrep-recover`, and the seqno read from its log is compared across the shard
group; the host that sees no larger seqno writes its name to a file on the Ansible control host
(`roles/mariadb/tasks/recover_cluster.yml:7-99`). The bootstrap host gets `safe_to_bootstrap: 1` in `grastate.dat`,
starts with `--wsrep-new-cluster` and is set primary; the others start, then the bootstrap host is restarted normally
(`roles/mariadb/tasks/recover_cluster.yml:105-243`), and the run ends with `check.yml`
(`roles/mariadb/tasks/recover_cluster.yml:245-246`). **Since 2026.1** [CODE]:

- The primary is set through the config file, not a SQL statement: before it starts, the bootstrap host's `galera.cnf`
  is rendered with `pc.bootstrap=yes` in `wsrep_provider_options` (`roles/mariadb/tasks/recover_cluster.yml:118-132`,
  `roles/mariadb/templates/galera.cnf.j2:34`), and rendered again without it before its normal restart
  (`roles/mariadb/tasks/recover_cluster.yml:200-215`). 2025.1 ran `SET GLOBAL wsrep_provider_options='pc.bootstrap=yes'`
  with the root password on the command line of `docker exec`.
- Before the bootstrap host restarts, every other node must report `Synced`, 30 tries 10 s apart; the code comment
  says a restart during an IST leaves the joiner disconnected. **Changed in 2026.2:** the other nodes are restarted
  one at a time, each waiting for its port and for `Synced` before the next starts
  (`roles/mariadb/tasks/recover_cluster.yml:187-198`, `roles/mariadb/tasks/recover_cluster_slave.yml:1-44`); 2026.1
  started them all, then waited.
- The final `check.yml` queried through the internal VIP in 2026.1. **Changed in 2026.2:** it asks each node for its
  Galera state and asserts `Primary`, `Synced`, ready and connected (`roles/mariadb/tasks/check.yml:6-47`), so it can
  end green while the VIP does not serve the database, as in 2025.1.

**Since 2025.1:** The log copy and `grastate.dat` use `container_engine_volumes_path`
(`roles/mariadb/tasks/recover_cluster.yml:51`, `roles/mariadb/tasks/recover_cluster.yml:109`;
`group_vars/all/common.yml:72-74`).

- The restarts loop only over the services enabled and mapped to the host
  (`roles/mariadb/tasks/recover_cluster.yml:228`, `roles/mariadb/tasks/recover_cluster.yml:228`), so a disabled
  clustercheck is no longer started on recovery; the 2024.1 bug is fixed (2026.1 has no clustercheck at all).
- **A deploy can now run the recovery.** `deploy.yml` imports `recover_cluster.yml` when `migration_flag` is defined
  (`roles/mariadb/tasks/deploy.yml:8-12`), which the container-engine migration sets
  (`migrate-container-engine.yml:13-18`). That migration therefore stops every MariaDB node and bootstraps the cluster
  again, with the same outage as `mariadb-recovery`. [NOT AVAILABLE] How long the database is unavailable during a
  migration; to be confirmed by the community.

## Related

- [R18](../risk/risk-register.md#r18) — `mariadb-recovery`: what happens, blast radius and precautions
- [R15](../risk/risk-register.md#r15) — after `kolla-ansible stop`, MariaDB needs `mariadb-recovery`
- [Fact sheet E
  §9](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#9-mariadb-backupyml-and-mariadb-recoveryyml-playbook-level-only)
  — the two playbooks: the backup runs only on the first host of the shard group and requires
  `enable_mariabackup: yes` (default `no`, `group_vars/all/mariadb.yml:3`; `mariadb-backup.yml:8-11`); otherwise every task
  is skipped silently
- [Fact sheet B §1.3](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#13-task-flow-per-kolla_action) — the rows
  "backup" and "recovery" of the task flow, and the recovery steps in order
- [Fact sheet B
  §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities) —
  items 4 to 7, 9, 13 and 14: the fail-fast guards, what recovery and backup do, and the oddities
- [Write config first, apply in controlled batches](controlled-batches.md) — what `max_fail_percentage` does
- [Pre-execution checklist](pre-execution-checklist.md) — step 8 lists a MariaDB backup as rollback material
- [MariaDB/Galera](../components/mariadb.md) — the component page: fact sheet, tag, risks, service card
