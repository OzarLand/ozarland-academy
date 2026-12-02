---
title: MariaDB/Galera
description: "The 2026.2 study of MariaDB/Galera: MariaDB 11.4, ProxySQL only, no clustercheck, backup and recovery commands, tag impact, risks and open points."
tags: [mariadb, mariadb-backup, mariadb-recovery, proxysql, serial, inventory, risk, dependencies, bugs, unknowns]
---

# MariaDB/Galera

This page is the starting point for MariaDB/Galera, the `mariadb` role: one container, `mariadb`
(`roles/mariadb/defaults/main.yml:2-23`), on the control nodes of the example inventory (`inventory/multinode:77-78`),
selected by the tag `mariadb`. The role is not applied by a play of `site.yml` itself: `site.yml:144-145` imports
`mariadb.yml`, whose five plays all carry the tag
`mariadb`: apply the role (no `serial`), restart the hosts the handlers put in `mariadb_restart`, start those in
`mariadb_start` (both `serial: "33%"`), restart the bootstrap host, then post-configuration (`mariadb.yml:3-96`)
[CODE]. Each play sets `max_fail_percentage` (`mariadb.yml:8-11`, `:26-29`, `:45-48`, `:62-65`, `:79-82`), which changes
nothing unless the operator sets it ([Known limits and open points](#known-limits-and-open-points)).

**Changed in 2026.2** [CODE]:
- **Play order:** `mariadb.yml` is imported right after the `fluentd` play and before the `loadbalancer` play
  (`site.yml:127-148`); in 2026.1 it came after the loadbalancer play. The `mariadb` include of the loadbalancer
  play still configures ProxySQL through `loadbalancer-config` (`site.yml:283-288`,
  `roles/mariadb/tasks/loadbalancer.yml:1-7`), but the 2026.1 task there that created the monitor user on each shard
  before ProxySQL started, with `failed_when: false`, is gone; the monitor user is created by `register.yml` on the first node of each shard
  (`roles/mariadb/tasks/register.yml:20-36`). On a fresh deploy, ProxySQL and keepalived therefore start after the
  database cluster is up [CODE reasoning]. What the new order changes for a cloud switching from HAProxy to ProxySQL
  (the case the removed task's comment named) is [NOT AVAILABLE].
- **Check:** `kolla-ansible check -t mariadb` no longer goes through the VIP; it queries `wsrep_cluster_status`,
  `wsrep_local_state_comment`, `wsrep_ready` and `wsrep_connected` on each node's own address, retries for 60 s, and
  asserts `Primary`, `Synced`, `ON`, `ON` (`roles/mariadb/tasks/check.yml:6-47`).
- **Health check grace:** `mariadb_healthcheck_start_period` is `120` instead of the common default
  (`roles/mariadb/defaults/main.yml:57`).
- **Recovery:** `mariadb-recovery` restarts the other nodes one at a time from the bootstrap host, each followed by a
  port wait and a wait for `Synced` (`roles/mariadb/tasks/recover_cluster.yml:187-198`,
  `roles/mariadb/tasks/recover_cluster_slave.yml:1-44`); 2026.1 started them all at once and then waited.
- **Upgrade:** the 2026.1 task that removed any leftover `mariadb_clustercheck` container is gone
  (`roles/mariadb/tasks/upgrade.yml:1-26`).
- **Backup with TLS:** with `database_enable_tls_backend`, the CA directory is copied for `mariabackup` and
  `backup.my.cnf` sets `ssl_ca` (`roles/mariadb/tasks/copy-certs.yml:2-10`,
  `roles/mariadb/templates/backup.my.cnf.j2:7-9`). The kolla image no longer ships `backup_replica.sh`.
- **Volumes and logs:** `/etc/localtime` is no longer mounted (`roles/mariadb/defaults/main.yml:47-50`) and `TZ` is
  passed instead, so the first 2026.2 run recreates the container on every node through the restart plays
  ([F35](../reference/findings.md#f35)); `config.json` creates `/var/log/kolla/mariadb` (`mysql:kolla`, `2775`) and
  sets `0664` on its `*.log`.

**Since 2026.1** [CODE]:
- **ProxySQL only, no clustercheck** (commit `7beb0c8d8`): `enable_proxysql` follows `enable_mariadb`
  (`group_vars/all/proxysql.yml:2`; 2025.1 `"yes"`), the `mariadb_clustercheck` container
  and its variables are gone, and the only HAProxy entry left in `mariadb_services` is `mariadb_external_lb`, for an
  external database, enabled by `enable_external_mariadb_load_balancer` (`roles/mariadb/defaults/main.yml:11-23`;
  `group_vars/all/mariadb.yml:10`). The release note says the HAProxy and `clustercheck` backend for MariaDB is no
  longer supported (`releasenotes/notes/drop-clustercheck-and-haproxy-support-for-mariadb-4cbd7c8590a34981.yaml:8-12`).
  So with Kolla's own MariaDB, setting `enable_proxysql: false` leaves nothing in front of the database on the
  internal VIP [CODE reasoning]. In 2026.1, `upgrade` stopped and removed any `mariadb_clustercheck` container; 2026.2
  no longer does.
- **MariaDB 11.4:** kolla installs MariaDB from the 11.4 repositories (kolla `kolla/template/repos.yaml:43-44,94-95,164-165`;
  2025.1 used 10.11). MariaDB stays on 11.4 in 2026.2.
- **Health check:** the container runs MariaDB's `healthcheck.sh --connect --galera_online` with a new
  `healthcheck.cnf` that holds the monitor user (`roles/mariadb/defaults/main.yml:58-61`,
  `roles/mariadb/templates/healthcheck.cnf.j2:1-3`, `roles/mariadb/tasks/config.yml:93-107`; kolla
  `kolla/docker/mariadb-server/Dockerfile.j2:47-51`).
- **`galera.cnf`:** `innodb_flush_log_at_trx_commit = 0` and `innodb_autoinc_lock_mode = 2`
  (`roles/mariadb/templates/galera.cnf.j2:62-65`, [F30](../reference/findings.md#f30)); an optional operator hook,
  `wsrep-notify.sh` in `/etc/kolla/config/mariadb/`, becomes `wsrep_notify_cmd` (`roles/mariadb/tasks/config.yml:39-57`,
  `roles/mariadb/templates/galera.cnf.j2:47-49`).
- **Upgrade:** `upgrade.yml` switches the running nodes to `rsync` SST, renders the config, switches back to
  `mariabackup` and renders it again, all before the restart plays (`roles/mariadb/tasks/upgrade.yml:2-26`,
  [F31](../reference/findings.md#f31)).
- **Recovery:** `mariadb-recovery` no longer runs `SET GLOBAL wsrep_provider_options='pc.bootstrap=yes'` in the
  container; it renders `galera.cnf` with `pc.bootstrap=yes` on the bootstrap host, waits for every other node to be
  `Synced` before it restarts the bootstrap host, then renders it again without the option
  (`roles/mariadb/tasks/recover_cluster.yml:118-132`, `:200-215`; `roles/mariadb/templates/galera.cnf.j2:34`).
- **Check:** `kolla-ansible check -t mariadb` ran `SHOW DATABASES` through the internal VIP (changed again in 2026.2,
  above).
- **Image and volumes:** the image name is built from `docker_image_url` (`roles/mariadb/defaults/main.yml:41`), and the
  volume list no longer mounts `/etc/timezone` on Debian and Ubuntu.

**Since 2025.1** [CODE]:
- **Restarts:** no config task notifies; `check-containers.yml` imports `service-check-containers`, which notifies
  `Restart mariadb container` for a changed container (`roles/mariadb/tasks/check-containers.yml:2-4`); the handlers
  still only sort the hosts into the restart groups.
- **Checks and logins:** the WSREP waits use `kolla_toolbox mysql_query` against the node's own address
  (`roles/mariadb/tasks/restart_services.yml:31-53`); `check.yml` also runs the `service-check` role of
  `kolla-ansible check` (`roles/mariadb/tasks/check.yml:2-4`).
- **Configuration:** `galera.cnf` gains `innodb_log_file_size = 2048M` (`roles/mariadb/templates/galera.cnf.j2:67`;
  `group_vars/all/mariadb.yml:51`) and the container command becomes `/usr/bin/mariadbd-safe`
  (`roles/mariadb/templates/mariadb.json.j2:3`).
- **Commands:** `kolla-ansible mariadb-backup` and `kolla-ansible mariadb-recovery`, with hyphens
  (`pyproject.toml:51-52`); the backup now reads the backup host itself (`roles/mariadb/templates/backup.my.cnf.j2:5-6`).

The service card below summarises these plays. The lists below say where the study covers how to operate it, its
impact, its dependencies and the evidence, what to check around a run and what stays open; the service card follows
them.

## Where to look

### Operate

- **Scenario:** [Change control-plane membership
  §2](../operations/change-control-plane-membership.md#2-change-control-plane-membership-add-or-remove-a-controller)
- **Command:** [Database operations](../operations/database-operations.md), [Command quick lookup by
  tag](../operations/command-quick-lookup.md)
- **Batches and failures:** [Write config first, apply in controlled batches
  §1.3](../operations/controlled-batches.md#13-stop-a-rolling-run-on-failures-max_fail_percentage): what
  `max_fail_percentage` does to the MariaDB restart plays

### Impact and risk

- **What the tag executes (`mariadb`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) and [Tags
  §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `mariadb`
- **Risks:** [R9](../risk/risk-register.md#r9); `mariadb-recovery`: [R18](../risk/risk-register.md#r18)
- **First 2026.2 run after an upgrade from 2026.1** [CODE]: the image changes, the healthcheck start period changes,
  `/etc/localtime` leaves the volume list and `TZ` is added ([F35](../reference/findings.md#f35)). The check reports
  every MariaDB container as changed, the handler puts the host in `mariadb_restart`
  (`roles/mariadb/handlers/main.yml:59-65`), and it restarts in the `serial: "33%"` restart play (`mariadb.yml:19-36`).
  `upgrade` then runs `upgrade_mariadb` on all nodes at once (`mariadb.yml:92-96`,
  `roles/mariadb/tasks/post-upgrade.yml:2-24`). Both releases ship MariaDB 11.4; which 11.4 patch release each image
  carries is not set by these trees [NOT AVAILABLE].
- **A cloud that still sets `enable_proxysql: "no"` in `globals.yml`:** the HAProxy `mariadb` frontend is gone since
  2026.1 whatever the setting. If `globals.yml` still says `enable_proxysql: "no"`, the
  loadbalancer play renders no ProxySQL and no HAProxy frontend for MariaDB, and the services lose the database
  behind `database_address` [CODE reasoning]. Remove the setting before the upgrade so that ProxySQL follows
  `enable_mariadb`. The loadbalancer play then starts ProxySQL and removes `mariadb.cfg`
  (`roles/loadbalancer/tasks/config.yml:51-60`). In 2026.1 the switch was prepared for: the monitor user was created
  before ProxySQL started and `upgrade` removed `mariadb_clustercheck`. Both tasks are gone in 2026.2; the monitor user
  now comes only from the mariadb play, which runs before the loadbalancer play (above), and a leftover
  `mariadb_clustercheck` container stays [CODE reasoning]. So the switch is better done on 2026.1, before the upgrade.
  [NOT AVAILABLE] Whether client connections are cut during the switch;
  to be confirmed by the community.

### Dependencies

- **Dependencies:** [Component dependencies
  §1](dependencies.md#1-the-shared-substrate-what-every-openstack-service-uses), [Component dependencies
  §2](dependencies.md#2-infrastructure-components)
- **Load balancer:** the `mariadb` include of the loadbalancer play (`site.yml:283-288`) configures ProxySQL:
  `loadbalancer-config` skips `haproxy-config` for the `mariadb` project when ProxySQL is enabled
  (`roles/loadbalancer-config/defaults/main.yml:2`, `roles/loadbalancer-config/tasks/main.yml:2-10`), and the
  loadbalancer role then removes the HAProxy `mariadb.cfg` (`roles/loadbalancer/tasks/config.yml:51-60`) [CODE]. In
  2026.1 HAProxy has a MariaDB frontend only for an external database (`mariadb_external_lb`, above).
  ProxySQL gets one writer per shard (`max_writers: 1`), with weight 100 for the first host of the shard and 10 for the
  others (`roles/loadbalancer/templates/proxysql/proxysql.yaml.j2:80-116`) [CODE]; which node ProxySQL actually writes
  to is [NOT AVAILABLE]. The backend port is `mariadb_port` (`roles/loadbalancer/templates/proxysql/proxysql.yaml.j2:90`), which defaults to `database_port`
  (`group_vars/all/common.yml:363`, `group_vars/all/mariadb.yml:17`).
- **Users:** with ProxySQL the shard root user is `root_shard_<id>` and the backup user `backup_shard_<id>`
  (`roles/mariadb/defaults/main.yml:89,96`; `group_vars/all/mariadb.yml:43-44`), and the monitor user is `monitor`
  (`group_vars/all/mariadb.yml:23`) [CODE].

### Evidence

- **Fact sheet:** [fact sheet B
  §1](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#1-mariadb-ansiblerolesmariadb)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `mariadb`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour), [Kolla images
  §5.4](../concepts/kolla-images.md#54-mariadb-what-the-image-does-not-do)
- **Also:** handlers: [Tags §5](../risk/tags.md#5-role--handler-map-core-services)

### Before and after a run

- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 3 (batch size): **since 2025.1**,
  `reconfigure` and `upgrade` always pass `kolla_serial=0` (`kolla_ansible/cli/commands.py:22,151,300`;
  [F19](../reference/findings.md#f19)) and only `deploy -e kolla_serial=N` batches; mariadb ignores it anyway: its role
  play has no `serial` and its restart plays use a fixed `serial: "33%"` (`mariadb.yml:3-17`, `:25`, `:44`) [CODE].
- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 5 (health gates): before the run, check
  Galera: `wsrep_cluster_size`, `wsrep_local_state_comment=Synced`. Repeat after each batch. **Since 2025.1:**
  `kolla-ansible check -t mariadb` fails when a MariaDB container is missing or stopped (in 23.0.0 not when it is
  `unhealthy`, [F25](../reference/findings.md#f25)). **Changed in 2026.2:** it then queries each node directly and
  fails unless the node is `Primary`, `Synced`, ready and connected, after six tries 10 s apart at most
  (`roles/mariadb/tasks/check.yml:6-47`); 2026.1 ran `SHOW DATABASES` through the internal VIP instead. The check no
  longer tests ProxySQL; test the VIP path separately.
- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 8 (rollback material): a MariaDB backup
  (`kolla-ansible mariadb-backup`), which needs `enable_mariabackup: yes` (default `no`, `group_vars/all/mariadb.yml:3`;
  [Database operations](../operations/database-operations.md)).
- [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), row `mariadb`:
  safe on its own "only on a healthy, fully synced cluster"; prerequisite: every node `Synced`.
- [R9](../risk/risk-register.md#r9), precautions for a MariaDB config change or image change: check `wsrep_cluster_size`
  and `Synced` on all nodes before; take a backup (`mariadb-backup`); watch between batches.
- [R18](../risk/risk-register.md#r18), precautions for `mariadb-recovery`: only when the cluster is fully down; identify
  the node with the highest seqno manually first.
- [R22](../risk/risk-register.md#r22), inventory reordering (loadbalancer, mariadb, glance, nova-conductor, keystone
  groups): the first host of the default shard is the preferred writer, weight 100 in ProxySQL
  (`roles/loadbalancer/templates/proxysql/proxysql.yaml.j2:83-94`) [CODE]; the HAProxy mode is gone in 2026.1. Precautions: treat inventory order as configuration; never reorder
  casually.
- [fact sheet B
  §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities),
  item 4 (fail-fast guards): deploy and reconfigure abort if the cluster exists but no node answers on its port
  (multi-node), or if any node that answers is not `Synced` (`roles/mariadb/tasks/lookup_cluster.yml:38-45`,
  `roles/mariadb/tasks/lookup_cluster.yml:76-82`) [CODE]. `kolla-ansible stop` stops every node at once, so the next
  deploy/reconfigure fails until `mariadb-recovery` is run.
- **Since 2025.1, `migrate-container-engine`:** that command redeploys with `migration_flag`, which makes the mariadb
  role run the recovery path, stopping every MariaDB container, before the bootstrap
  (`migrate-container-engine.yml:13-18`; `roles/mariadb/tasks/deploy.yml:8-12`) [CODE]. Plan it as a full database
  outage.

### Known limits and open points

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), row `mariadb`: the restart batches
  have no `any_errors_fatal`; recovery stops healthy nodes. Status in 2026.2 [CODE]: the restart plays set
  `max_fail_percentage`, from `mariadb_max_fail_percentage`, then `kolla_max_fail_percentage`, then 100
  (`mariadb.yml:26-29`, `:45-48`); neither variable is defined in the 2026.2 tree (`etc/kolla/globals.yml:30-32` only
  shows `kolla_max_fail_percentage` commented out), so the value is 100. They still set no `any_errors_fatal`
  (`mariadb.yml:19-55`). With 100, ansible-core 2.21.7 never breaks the play on the percentage: it compares the failed
  hosts of the current batch with the batch size and breaks only above 1.0
  (`lib/ansible/plugins/strategy/linear.py:364-376`, `lib/ansible/executor/task_queue_manager.py:380-392`). So a node
  that fails its port or WSREP wait (`roles/mariadb/tasks/restart_services.yml:18-47`) marks only its own host failed;
  when that is every host of the batch (always so with three nodes, one host per batch,
  `lib/ansible/utils/helpers.py:23-30`), ansible-core ends the playbook and the later batches are not restarted
  (`lib/ansible/executor/playbook_executor.py:189-195`); when the batch has other hosts that succeed, the next batch
  still restarts its nodes ([R9](../risk/risk-register.md#r9)). With `-e mariadb_max_fail_percentage=0` (or
  `kolla_max_fail_percentage`), the first failed node of a batch ends the run before the next batch, whatever the
  batch size (`lib/ansible/plugins/strategy/linear.py:368-376`, `lib/ansible/executor/playbook_executor.py:185-187`)
  [CODE]. **No longer holds since 2025.1:** "clustercheck started even when disabled": recovery loops over the enabled,
  mapped services only (`roles/mariadb/tasks/recover_cluster.yml:228`; the other nodes, since 2026.2, through
  `recover_cluster_slave.yml:2-13`); since 2026.1 the clustercheck service is gone altogether. Whether the failed node is then still
  joining, and how large the quorum and availability risk is, [NOT AVAILABLE].
- [Q6](../troubleshooting/open-questions.md#q6): "MariaDB rolling restart under load with a failure in wave 1: do later
  waves proceed?" Control flow answered from the source [CODE], as in the row above. [NOT AVAILABLE] Whether the
  failed node is then still joining, whether that can leave a single Synced node acting as donor, and so how large the
  quorum and availability risk is.
- [What is not
  known](../troubleshooting/what-is-not-known.md#control-plane-haproxy-mariadb-rabbitmq-keystone-memcached-heat), row
  "MariaDB": the sources do not establish in which order `group_by` places the hosts in `mariadb_restart`
  (`roles/mariadb/handlers/main.yml:59-65`), hence in which batch node 0 restarts ([R9](../risk/risk-register.md#r9));
  how ProxySQL moves the writer while a node restarts; after a failed WSREP wait in a batch that does not stop the run,
  whether the failed node is then still joining; nor whether the DB containers come back as a non-primary cluster
  after a full stop. These points are to be confirmed by the community.
- [What is not known](../troubleshooting/what-is-not-known.md#signals-the-container-runtime-and-image-start-behaviour):
  the sources do not establish dumb-init signal forwarding for `mariadbd-safe` under the MariaDB image's own
  entrypoint (kolla `kolla/docker/mariadb-server/Dockerfile.j2:78-89`), whether xtrace writes one-shot secrets to the
  container's stderr, or the cost of the recursive chown on large trees (the MariaDB datadir among them).
- [fact sheet B
  §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities),
  "Operationally notable behaviour, risks and oddities". Checked against 2026.2 [CODE]:
  - reconfigure with a galera.cnf change: the handlers only sort hosts into `mariadb_restart` and `mariadb_start`
    (`roles/mariadb/handlers/main.yml:59-74`); the `mariadb.yml` restart plays restart them in `serial: "33%"`
    batches (`mariadb.yml:19-55`). **Still holds.**
  - clustercheck restart is not rolling. **No longer applies in 2026.2:** the clustercheck container and its handler
    are gone (`roles/mariadb/handlers/main.yml:59-74` is the end of the file).
  - WSREP-sync wait: 10 retries 6 s apart (`roles/mariadb/tasks/restart_services.yml:31-47`), skipped for a node that
    joins an existing cluster (`:48-53`). **Still holds,** now through `kolla_toolbox`.
  - fail-fast guards (`roles/mariadb/tasks/lookup_cluster.yml:38-45`, `:76-82`). **Still holds.**
  - recovery takes the whole cluster down: the stop task runs on every MariaDB host when no recovery host is given
    (`roles/mariadb/tasks/recover_cluster.yml:18-28`, `:18-26`). **Still holds.**
  - recovery assumptions: fixed `/tmp` files on the host (`roles/mariadb/tasks/recover_cluster.yml:48-67`) and on the
    Ansible control host (`:7-16`; `roles/mariadb/defaults/main.yml:76`). **Still holds.**
  - upgrade: `upgrade_mariadb` runs in the post-configuration play, which has no `serial`, so on all nodes at once
    (`mariadb.yml:74-96`, `roles/mariadb/tasks/post-upgrade.yml:2-24`). **Still holds.**
  - backup: **since 2025.1**, the client now connects to the backup host's own address
    (`roles/mariadb/templates/backup.my.cnf.j2:5-6`), run on the first shard host
    (`roles/mariadb/defaults/main.yml:87`).
  - credentials: **since 2025.1**, most logins go through `kolla_toolbox` module arguments
    (`roles/mariadb/tasks/restart_services.yml:31-42`). **Since 2026.1:** the recovery no longer runs
    `mariadb -uroot -p...` for `pc.bootstrap` (it goes into `galera.cnf`, above), but the upgrade's two SST switches do
    (`roles/mariadb/tasks/upgrade.yml:2-23`, with `no_log`).
  - scale-out restarts the whole cluster, batch by batch: `wsrep_cluster_address` lists every shard host
    (`roles/mariadb/templates/galera.cnf.j2:32`), so every existing node's `galera.cnf` changes and the compare
    notifies `Restart mariadb container`. **Still holds.**
  - **new:** `mariadb_backup_target` is defined but never read (`group_vars/all/mariadb.yml:42`;
    `roles/mariadb/tasks/backup.yml:16`); in 2026.2 the kolla image no longer ships the replica backup script at all.
- [Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences), items 10 and 16: recursive chown on data volumes
  at every start, the MariaDB datadir among them (`roles/mariadb/templates/mariadb.json.j2:63-67`) [CODE]; MariaDB has
  no automatic Galera recovery.
- [R20](../risk/risk-register.md#r20): a Glance reconfigure or deploy toggles the global MariaDB
  `log_bin_trust_function_creators` 1→0 around db sync (`roles/glance/tasks/bootstrap_service.yml:2-56`) [CODE].
  **Still holds in 2026.2.**

### Since 2025.1

- **ProxySQL by default, no clustercheck by default** (the only choice in 2026.2); its removal on `upgrade`, present in
  2026.1, is gone in 2026.2 ([Impact and risk](#impact-and-risk)).
- **Restart decision moved to `service-check-containers`**; the handlers listen to `Restart mariadb container` and lost
  their `config` guard (`roles/mariadb/handlers/main.yml:59-74`) [CODE].
- **WSREP waits and checks through `kolla_toolbox mysql_query`** to the node itself (`roles/mariadb/tasks/lookup_cluster.yml:22-74`,
  `roles/mariadb/tasks/restart_services.yml:31-53`) [CODE]; in 2026.1 the check went through the VIP again, and in 2026.2 it queries each node again (above).
- **`galera.cnf` and command:** 2 GB InnoDB redo log, TLS lines with ProxySQL backend TLS, `mariadbd-safe`
  (`roles/mariadb/templates/galera.cnf.j2:13-17,67`; `roles/mariadb/templates/mariadb.json.j2:3,25-43`) [CODE].
- **Monitor user** with `USAGE,REPLICATION CLIENT` (`roles/mariadb/tasks/register.yml:34`; the second creation in
  `loadbalancer.yml` is gone in 2026.2) [CODE].
- **Recovery** no longer starts disabled services (`roles/mariadb/tasks/recover_cluster.yml:228`) [CODE]; the lookup
  message names `mariadb-recovery` (`roles/mariadb/tasks/lookup_cluster.yml:40`).
- **Container engine migration** goes through recovery ([Before and after a run](#before-and-after-a-run)).

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- BEGIN GENERATED: tools/service_cards.py mariadb -->

| Item | Value |
|---|---|
| Play | mariadb.yml (`import_playbook` at site.yml:145; 5 plays) |
| Tags | mariadb |
| Play host patterns | mariadb, mariadb_restart, mariadb_start, mariadb_bootstrap_restart |
| Node types in play (example inventory) | control |
| Node types running its containers | – |
| Containers | `mariadb` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Configure mariadb → task: Check mariadb containers → task: Import tasks from recover_cluster.yml (if) → task: Bootstrap mariadb service |
| Task files | backup.yml, bootstrap.yml, bootstrap_cluster.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, loadbalancer.yml, lookup_cluster.yml, main.yml, post-deploy.yml, post-upgrade.yml, precheck.yml, pull.yml, reconfigure.yml, recover_cluster.yml, recover_cluster_slave.yml, register.yml, restart_services.yml, stop.yml, upgrade.yml |
| Templates | `backup.my.cnf.j2`, `galera.cnf.j2`, `healthcheck.cnf.j2`, `hostname.j2`, `mariabackup.json.j2`, `mariadb.json.j2` |
| Handlers (definition order) | Starting first MariaDB container; Wait for first MariaDB service port liveness; Wait for first MariaDB service to sync WSREP; Ensure MariaDB is running normally on bootstrap host; Restart MariaDB on existing cluster members; Start MariaDB on new nodes |
| Key variables | `enable_mariadb`, `mariadb_*`, `database_address`, `enable_external_mariadb_load_balancer` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Database operations](../operations/database-operations.md) — the `mariadb-backup` and `mariadb-recovery` command
  lines
- [Change control-plane membership](../operations/change-control-plane-membership.md) — Galera membership changes
  restart all DB nodes
- [Stop and destroy](../operations/stop-and-destroy.md) — after `kolla-ansible stop`, MariaDB needs `mariadb-recovery`
- [HAProxy + Keepalived](haproxy-keepalived.md) — the database is reached through the internal VIP and ProxySQL
- [Write config first, apply in controlled batches](../operations/controlled-batches.md) — `serial` and
  `max_fail_percentage` across plays
- [Pre-execution checklist](../operations/pre-execution-checklist.md) — the eight checks before every production run
- [Components](index.md) — the other component pages
