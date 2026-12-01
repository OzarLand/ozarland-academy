---
title: Fact sheet B
description: "Fact sheet for MariaDB, RabbitMQ and Keystone in Kolla-Ansible 2026.2: Galera bootstrap, recovery, backup and rolling restart, RabbitMQ, Keystone fernet keys."
tags: [mariadb, rabbitmq, keystone, mariadb-backup, mariadb-recovery, handlers]
---

# Fact sheet B

Source: `kolla-ansible` at tag `22.2.0` (commit `4b493ef`), the kolla image repository at tag `22.2.0` (commit
`27e4241`) and ansible-core 2.21.7. Kolla-Ansible paths are relative to `ansible/` unless they start with
`kolla_ansible/`, `etc/`, `releasenotes/` or `doc/`.
Labels: **FACT** = read directly from source code (cited): kolla-ansible, the kolla image repository (cited as kolla
`kolla/docker/...`) or Ansible (cited as ansible-core 2.21.7 `lib/ansible/...`). **NOT AVAILABLE** = these sources do not
establish it, often because it depends on upstream MariaDB, ProxySQL, RabbitMQ, Keystone, HAProxy, Docker or Podman
behaviour that is not in them. The points marked NOT AVAILABLE are to be confirmed by the community.

The supported Ansible range is ansible-core 2.20 to 2.21 (`roles/prechecks/vars/main.yml:4-5`). Statements about
handler, serial and include semantics cite the ansible-core 2.21.7 source; ansible-core 2.20 is NOT AVAILABLE.

**What changed in 2026.2, in one paragraph (FACT):** **MariaDB:** the `mariadb` playbook is imported before the
loadbalancer play (`site.yml:144-148`); the loadbalancer include no longer creates the monitor user
(`roles/mariadb/tasks/loadbalancer.yml:1-7`); the post-deploy check asks each node for its Galera state instead of
going through the VIP (`roles/mariadb/tasks/check.yml:6-47`); recovery restarts the other nodes one at a time
(`roles/mariadb/tasks/recover_cluster_slave.yml:1-44`); the health check start period is 120 s
(`roles/mariadb/defaults/main.yml:57`); `upgrade` no longer removes `mariadb_clustercheck`; with backend TLS the
backup gets the CA. **RabbitMQ:** RabbitMQ 4.3 (kolla `kolla/docker/rabbitmq/Dockerfile.j2:27-30`), the precheck
accepts the backend certificate again, the start wait retries. **Keystone:** the API container is `keystone_api`
(service key `keystone-api`), `upgrade` removes `keystone` on all hosts first ([F34](../findings.md#f34)), and
`update_keystone_service_user_passwords` defaults to `false` ([F36](../findings.md#f36)). In all three roles
`/etc/localtime` is no longer mounted and `TZ` is passed ([F35](../findings.md#f35)), and the log directories come
from `config.json` `directories` with `0664` log files.

**What changed in 2026.1, in one paragraph (FACT):** the play structure is the same: MariaDB and RabbitMQ are applied
by their own playbooks, which `site.yml` imports (`site.yml:144-145,521-522`), the role handlers only fill `group_by`
groups and separate plays restart them in `serial: "33%"` batches (`mariadb.yml:1-96`, `rabbitmq.yml:1-72`), and
`service-check-containers` decides every restart, as in 2025.1 (`roles/service-check-containers/tasks/main.yml:4-42`).
**MariaDB:** ProxySQL is the only internal database load balancer and `enable_proxysql` follows `enable_mariadb`; the
`mariadb_clustercheck` container, its image and the HAProxy `mariadb` frontend are gone, and `upgrade` removed the
2025.1 clustercheck containers (`group_vars/all/proxysql.yml:2`; `roles/mariadb/defaults/main.yml:2-23`; commit
`7beb0c8d8`). The image moves to MariaDB 11.4 and the container health
check to MariaDB's `healthcheck.sh` (kolla `kolla/template/repos.yaml:43-44`, `kolla/docker/mariadb-server/Dockerfile.j2:47-51`;
`roles/mariadb/defaults/main.yml:58-61`). `galera.cnf` gains `innodb_flush_log_at_trx_commit = 0`
([F30](../findings.md#f30)) and an optional `wsrep_notify_cmd`; `upgrade` switches the SST method around its config
pass ([F31](../findings.md#f31)); recovery sets `pc.bootstrap` through `galera.cnf`; the post-deploy check went through
the VIP again (`roles/mariadb/templates/galera.cnf.j2:34,47-49,62-65`).
**RabbitMQ:** one image, RabbitMQ 4.2; a monitoring user that HAProxy's management check uses; a stream retention
policy; a prefetch of 50 in every service; a version check driven by `rabbitmq_allowed_upgrades`
(`roles/rabbitmq/defaults/main.yml:20-30,91-102,131-138`;
`group_vars/all/common.yml:296`). **Keystone:** the API runs under uWSGI instead of Apache, federation moves to a
`keystone_httpd` container, and HAProxy checks `GET /healthcheck` (`roles/keystone/templates/keystone-startup.sh.j2:22`;
`roles/keystone/defaults/main.yml:20-23,47-54`). The CLI commands are unchanged (`mariadb-backup`, `mariadb-recovery`,
`rabbitmq-reset-state`, `pyproject.toml:51-52,60`), but the two MariaDB playbooks are renamed `mariadb-backup.yml` and
`mariadb-recovery.yml`. On Debian and Ubuntu every container of the three roles loses its `/etc/timezone` mount.

---

## 0. Shared context that applies to all three roles

| Topic | Fact | Evidence |
|---|---|---|
| Action dispatch | `tasks/main.yml` = `include_tasks: "{{ kolla_action }}.yml"`. mariadb first puts every `mariadb` host into its shard group (`mariadb_shard_<id>` via `add_host`, shard 0 by default); rabbitmq adds `when: inventory_hostname in groups[role_rabbitmq_groups]` | `roles/mariadb/tasks/main.yml:2-10`, `group_vars/all/mariadb.yml:27-40`, `roles/keystone/tasks/main.yml:2-3`, `roles/rabbitmq/tasks/main.yml:2-4` |
| `common` dependency | None. The three roles have no `meta/` directory. In 2026.2 `common` is four plays (logs, kolla_toolbox, cron, fluentd), all tagged `common` plus their own tag (`site.yml:84-140`), so they run only in an untagged run or with their tags | `ls roles/{mariadb,rabbitmq,keystone}` (no `meta`) |
| `common_run` guard | Still absent: no `common_run` anywhere in `ansible/`. The `mariadb-recovery` and `mariadb-backup` commands run playbooks that contain only the mariadb role (`mariadb-recovery.yml:1-13`, `mariadb-backup.yml:1-11`; `mariadb_recovery.yml` and `mariadb_backup.yml` in 2025.1), so `common` does not run. The CLI passes `kolla_action=deploy` for recovery and `kolla_action=backup -e mariadb_backup_type=...` for backup | `kolla_ansible/cli/commands.py:465-509` |
| Serial | The CLI sets `kolla_serial` only for `reconfigure` and `upgrade`, and **only to the constant `ANSIBLE_SERIAL = 0`**, after the user's `-e`, so neither action can be batched ([F19](../findings.md#f19)). Other actions leave it unset. The MariaDB and RabbitMQ restart plays ignore it anyway: they use a fixed `serial: "33%"` | `kolla_ansible/cli/commands.py:22,151,300`; `mariadb.yml:25,44`; `rabbitmq.yml:37` |
| `max_fail_percentage` | Every play of the three playbooks, and the keystone play, sets `max_fail_percentage: {{ <svc>_max_fail_percentage \| default(kolla_max_fail_percentage) \| default(100) }}`. With the default 100 it never stops a play early: ansible-core breaks the play only when the failed hosts of the current batch exceed that share of the batch size, and it clears the failed-host list before each batch | `mariadb.yml:8-11,26-29,45-48,62-65,79-82`; `rabbitmq.yml:8-11,38-41,58-61`; `mariadb-recovery.yml:4-7`; `mariadb-backup.yml:4-7`; `site.yml:542-545`; ansible-core 2.21.7 `lib/ansible/plugins/strategy/linear.py:364-378`, `lib/ansible/executor/task_queue_manager.py:380-392` |
| Who notifies a restart | **Since 2025.1.** Config tasks have no `notify`. `check-containers.yml` = `import_role: service-check-containers`, which runs `compare_container` for each enabled, mapped service and then notifies `Restart <key> container` for each changed one; the handlers lost their `kolla_action != "config"` guard, since `genconfig` no longer notifies anything | `roles/mariadb/tasks/check-containers.yml:2-4`, `roles/rabbitmq/tasks/check-containers.yml:2-4`, `roles/keystone/tasks/check-containers.yml:2-4`; `roles/service-check-containers/tasks/main.yml:4-42` |
| What `compare_container` sees | Parameters (image, volumes, environment, healthcheck, labels, command, ...) and, through `kolla_set_configs --check` inside the running container, the files listed in `config.json` and the command. Any non-zero `--check` exit other than 137 is an error, exit 1 is "changed"; every `set_configs.py` error class uses exit 1 | `roles/service-check-containers/tasks/main.yml:8-26`; `module_utils/kolla_docker_worker.py:147-186`; kolla `kolla/docker/base/set_configs.py:42-45,64-69,234-256` |
| Config strategy | `config_strategy: "COPY_ALWAYS"`, so `recreate_or_restart_container` restarts the container when its parameters are unchanged, and recreates it when they differ | `group_vars/all/common.yml:177`; `module_utils/kolla_docker_worker.py:358-380` |
| Graceful stop | Effective stop timeout is **60 s** (`docker_graceful_timeout`), passed through `docker_common_options` (`library/kolla_container.py:318,364-396`; `group_vars/all/common.yml:55,67`). With Docker, a container with a systemd unit is stopped and restarted through that unit, whose `ExecStop` is `/usr/bin/<engine> stop <name> -t <graceful_timeout>` (`module_utils/kolla_docker_worker.py:456-476`; `module_utils/kolla_systemd_worker.py:33`). For MariaDB the image still runs `dumb-init` without `--single-child`, and its comment says that mysqld_safe ignores SIGTERM and that TERM is then sent to all subprocesses, including mysqld (kolla `kolla/docker/mariadb-server/Dockerfile.j2:78-89`). NOT AVAILABLE: the dumb-init and mysqld_safe behaviour itself, and so whether mysqld shuts down cleanly within the 60 s | `group_vars/all/common.yml:55` |
| Bootstrap containers | `kolla_container` defaults `remove_on_exit: True`, so `detach: False` bootstrap/upgrade containers are stopped and removed after they exit. With Docker they use `restart_policy: oneshot` and get no systemd unit. Containers started with a `BOOTSTRAP` label are later recreated because `compare_labels` sees a difference | `library/kolla_container.py:319`; `module_utils/kolla_docker_worker.py:355-356,397-399,422-424`; `module_utils/kolla_container_worker.py:344-359` |
| `compare_environment` | Checks only that the *desired* env keys exist with equal values. Extra env vars on the running container (for example `BOOTSTRAP_ARGS`) are not detected; labels are what force the recreate | `module_utils/kolla_container_worker.py:484-496` |
| First 2026.2 check | The unit text is unchanged ([F16](../findings.md#f16) concerns units that 2024.1 wrote), but the first 2026.2 check of every container of the three roles reports a change: new image, a volume list without `/etc/localtime` and a `TZ` variable ([F35](../findings.md#f35)); MariaDB also gets a new health check start period, and `keystone` is replaced by `keystone_api` (3.6). For MariaDB and RabbitMQ that notification only fills the restart groups, so the restart is batched by the restart plays; for Keystone it restarts the containers through the handlers (3.5) | `module_utils/kolla_systemd_worker.py:161-174`; `module_utils/kolla_container_worker.py:63-87` |
| Handler order | Ansible runs handlers in the order they are **defined in `handlers/main.yml`**, not in notify order: at a flush each host walks a copy of the play's handler list and runs those it was notified for. Under the default `linear` strategy each handler is queued on every notified host before the results are awaited. This matters for the keystone handlers and for the order in which the mariadb `group_by` handlers fill their groups | ansible-core 2.21.7 `lib/ansible/executor/play_iterator.py:210-215,427-446`, `lib/ansible/plugins/strategy/linear.py:131,194,237` |
| Loadbalancer config | The loadbalancer play (`site.yml:147-391`; hosts `loadbalancer` + `&enable_loadbalancer_True`, `serial: kolla_serial`) runs `include_role ... tasks_from: loadbalancer` for each service. `loadbalancer-config` now renders the HAProxy fragment and, with `enable_proxysql`, the ProxySQL users and rules of the service | `site.yml:147-152`; `roles/loadbalancer-config/tasks/main.yml:2-10` |
| Batch semantics of `serial: "33%"` | The batch size is `int(0.33 × N)`, at least 1, where N is the number of hosts the restart play targets: 1 host per batch up to 6 hosts, 2 for 7 to 9, 3 for 10 to 12. If every host of a batch fails, the playbook stops and later batches do not run; if only some fail, the next batch runs (with the default `max_fail_percentage` of 100) | ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:170-195,260-300`, `lib/ansible/utils/helpers.py:23-32` |

Play order in `site.yml` (relevant subset): loadbalancer `site.yml:147` -> opensearch `:393` -> letsencrypt `:406` -> valkey
`:427` -> **mariadb** (`import_playbook: mariadb.yml`, `:442-443`) -> memcached `:445` -> **rabbitmq** (`import_playbook:
rabbitmq.yml`, `:521-522`) -> etcd `:524` -> **keystone `:536`** -> everything else (glance `:564` onward). **Changed in
2026.1:** opensearch now runs before mariadb. Keystone still runs after its DB, cache and MQ dependencies, and before
every service that registers with Keystone.

---

## 1. MariaDB (`ansible/roles/mariadb`)

### 1.1 Plays, hosts, tags, serial

| Play | Lines | Hosts | Tags | Serial | Notes |
|---|---|---|---|---|---|
| `Apply role mariadb` (**since 2026.2 before the loadbalancer play**, `site.yml:144-145`) | `mariadb.yml:3-17` | `mariadb` + `&enable_mariadb_True` | `mariadb` | **none** | `gather_facts: false` (facts come from `gather-facts.yml`, `site.yml:2-3`) |
| `Restart mariadb services` | `mariadb.yml:19-36` | `mariadb_restart` + `&enable_mariadb_True` | `mariadb` | **`"33%"`** | runs `restart_services.yml` on the hosts that handler 5 grouped (1.5) |
| `Apply role loadbalancer` -> `include_role mariadb tasks_from: loadbalancer` | `site.yml:283-288` | `loadbalancer` + `&enable_loadbalancer_True` (`:147-152`) | `mariadb` | loadbalancer play has `serial: kolla_serial` (`:152`) | `when: enable_mariadb or enable_external_mariadb_load_balancer`. **Changed in 2026.2:** only renders the ProxySQL (or external HAProxy) configuration through `loadbalancer-config` (`roles/mariadb/tasks/loadbalancer.yml:1-7`); the 2026.1 task that ensured the monitor user here first is gone, and the user is created only by `register.yml` (`roles/mariadb/tasks/register.yml:20-36`) |
| `Start mariadb services` | `mariadb.yml:38-55` | `mariadb_start` + `&enable_mariadb_True` | `mariadb` | **`"33%"`** | same task file, hosts grouped by handler 6 |
| `Restart bootstrap mariadb service` | `mariadb.yml:57-72` | `mariadb_bootstrap_restart` + `&enable_mariadb_True` | `mariadb` | none | the first-bootstrap host only (handler 4) |
| `Apply mariadb post-configuration` | `mariadb.yml:74-96` | `mariadb` + `&enable_mariadb_True` | `mariadb` | none | `post-deploy.yml` (`register.yml`, `check.yml`) for deploy/reconfigure/upgrade; `post-upgrade.yml` for upgrade |
| `Recover mariadb` | `mariadb-recovery.yml:1-13` | `mariadb` (no `enable_` intersection) | `mariadb` | none | play var `mariadb_recover: true`; role `when: enable_mariadb`. Sets no `gather_facts`, so the implicit fact gathering applies (ansible-core 2.21.7 `lib/ansible/executor/play_iterator.py:293-306`). The CLI (`kolla-ansible mariadb-recovery`) passes `kolla_action=deploy` (`kolla_ansible/cli/commands.py:498-509`). The playbook has no restart plays |
| `Backup MariaDB` | `mariadb-backup.yml:1-11` | `mariadb` | `mariadb` | none | role `when: enable_mariabackup`. The CLI (`kolla-ansible mariadb-backup`, `--full` by default or `--incremental`) passes `kolla_action=backup` and `mariadb_backup_type` (`kolla_ansible/cli/commands.py:465-495`) |

Every play of the table also sets `max_fail_percentage` (section 0). **2024.1 form:** the commands `mariadb_recovery` and
`mariadb_backup` with underscores; `pyproject.toml:51-52` registers only the hyphenated names. **Since 2026.1:** the
playbook files themselves are hyphenated too (`mariadb_recovery.yml` and `mariadb_backup.yml` in 2025.1).

**What the absence of `kolla_serial` means (FACT plus reasoning):**
- `kolla_serial` is still **ignored** for MariaDB. The role play handles all mariadb hosts in one batch, and the restart
  plays use their own `serial: "33%"`.
- This is required by the design. `lookup_cluster.yml` uses `group_by` and the `mariadb_shard_<id>_*` groups across the
  whole cluster in one pass (port liveness, WSREP state, volume existence) to decide bootstrap, fail-fast and which
  hosts are restarted or started (`roles/mariadb/tasks/lookup_cluster.yml:2-82`). Under serial these groups would only
  describe the current batch.
- Rolling behaviour comes from the **restart plays** (`serial: "33%"`, see 1.5), not from the handlers.
- `--limit` still narrows the plays: Ansible applies the limit when it resolves a play's hosts (ansible-core 2.21.7
  `lib/ansible/executor/playbook_executor.py:267`, `lib/ansible/inventory/manager.py:418-420`), and a `group_by` group
  only receives the hosts that ran the task (`lib/ansible/plugins/action/group_by.py:42-52`,
  `lib/ansible/inventory/manager.py:718`). Group-derived decisions then only see the limited hosts (for
  example `mariadb_cluster_exists` is computed from `groups[mariadb_shard_group + '_had_volume_True']` among play
  hosts). The "existing but stopped" check uses the full shard length `groups[mariadb_shard_group] | length > 1`, filled
  by `add_host` from `groups['mariadb']` (`roles/mariadb/tasks/main.yml:2-7`, `lookup_cluster.yml:38-45`). FACT from these lines:
  `--limit` to a single new node on an existing cluster makes that node treat the cluster as new
  (`mariadb_cluster_exists=false`, `lookup_cluster.yml:11-18`), so in the `Start mariadb services` play it waits for
  WSREP Synced with only a 60 s budget (`restart_services.yml:31-53`).

### 1.2 `mariadb_services` (`ansible/roles/mariadb/defaults/main.yml:2-47`)

In 2026.2 the dict spans `roles/mariadb/defaults/main.yml:2-23` (the heading keeps its earlier range so that links stay
stable). **Since 2026.1:** one service only; the `mariadb-clustercheck` service, its image, volumes and handler are
gone (commit `7beb0c8d8`).

| Key | container_name | group | enabled | Notable |
|---|---|---|---|---|
| `mariadb` | `mariadb` | `{{ mariadb_shard_group }}` (`mariadb_shard_0` by default) | `true` | Image `<docker_image_url>mariadb-server` (`:41`), MariaDB 11.4 (kolla `kolla/template/repos.yaml:43-44`). Volumes: `/etc/kolla/mariadb`, `/etc/localtime`, `mariadb_datadir_volume:/var/lib/mysql` (default `mariadb`, `group_vars/all/mariadb.yml:25`), `kolla_logs` (`:47-51`); no `/etc/timezone` any more. **Since 2026.1:** no environment (the 2025.1 `MYSQL_USERNAME`, `MYSQL_PASSWORD`, `MYSQL_HOST` and `AVAILABLE_WHEN_DONOR` served clustercheck); container health check `healthcheck.sh --defaults-file .../healthcheck.cnf --connect --galera_online` when healthchecks are enabled (`roles/mariadb/defaults/main.yml:54-70`; the image installs MariaDB's script, kolla `kolla/docker/mariadb-server/Dockerfile.j2:47-51`; `healthcheck.cnf` holds the monitor user and password, `roles/mariadb/templates/healthcheck.cnf.j2:1-3`). HAProxy: only `mariadb_external_lb`, enabled by `enable_external_mariadb_load_balancer` (default `false`, `group_vars/all/mariadb.yml:10`), `mode tcp`, client/server timeouts 3600 s, `custom_member_list` = `external_haproxy_members`, where only the first host is active and the others are `backup` (`:11-23`, `:34-36`). The internal HAProxy `mariadb` frontend of 2025.1 is gone: ProxySQL is the internal database load balancer, and the loadbalancer role removes `services.d/mariadb.cfg` ([fact sheet A, 1.4](a-infra-lb-ovn.md#14-config-files-generated-ansibleroleshaproxytasksconfigyml)) |

Other defaults: `database_max_timeout: 120` (`roles/mariadb/defaults/main.yml:29`); `mariadb_service: "{{ mariadb_services['mariadb'] }}"` is used by
recovery (`:76`); recovery temp file `/tmp/kolla_mariadb_recover_inventory_name_<shard>` (`:77`);
`mariadb_wsrep_sst_method: "mariabackup"` (`roles/mariadb/defaults/main.yml:82`, since 2026.1); `mariadb_backup_host: "{{ groups[mariadb_shard_group][0] }}"`
(`roles/mariadb/defaults/main.yml:87`); backup schema `mysql` (`roles/mariadb/defaults/main.yml:88`); backup user `backup_shard_<id>` (`roles/mariadb/defaults/main.yml:89`; `group_vars/all/mariadb.yml:44`); shard
root user `root_shard_<id>` (`roles/mariadb/defaults/main.yml:96`; `group_vars/all/mariadb.yml:43`), both without the 2025.1 HAProxy-mode variants.
Ports: 3306 (`group_vars/all/database.yml:7`), wsrep 4567, IST 4568, SST 4444 (`group_vars/all/mariadb.yml:17-20`); the
clustercheck port 4569 is gone. `enable_mariabackup: false` (`group_vars/all/mariadb.yml:3`).
`mariadb_innodb_log_file_size_mb: 2048` (`group_vars/all/mariadb.yml:51`, since 2025.1), and `mariadb_backup_target:
replica` (`group_vars/all/mariadb.yml:42`), which no file of the 2026.2 tree reads (grep finds only its definition) (1.8,
item 13).

### 1.3 Task flow per `kolla_action`

| Action | Task files (in order) | Key behaviour |
|---|---|---|
| **deploy** | role play: `deploy.yml`: `config.yml` -> `check-containers.yml` -> `recover_cluster.yml` [only with `migration_flag`, see below] -> `bootstrap.yml` (= `lookup_cluster.yml` -> `bootstrap_cluster.yml` [only if no cluster and host is `groups[mariadb_shard_group][0]`] -> `recover_cluster.yml` [only if `mariadb_recover`]); handlers at the end of the play. Then the restart, start and bootstrap-restart plays, then post-configuration: `register.yml` -> `check.yml` | `roles/mariadb/tasks/deploy.yml:1-15`, `bootstrap.yml:1-13`, `post-deploy.yml:1-4`; `mariadb.yml:3-90` |
| **reconfigure** | `import_tasks: deploy.yml` (identical to deploy) | `roles/mariadb/tasks/reconfigure.yml:2-3` |
| **upgrade** | role play: `upgrade.yml` = **since 2026.1:** `SET GLOBAL wsrep_sst_method='rsync'` on each running node, `deploy.yml` with `mariadb_wsrep_sst_method: rsync`, `SET GLOBAL wsrep_sst_method='mariabackup'`, `deploy.yml` again with the default ([F31](../findings.md#f31)); the 2026.1 removal of `mariadb_clustercheck` that followed is gone in 2026.2; restart plays; post-configuration: `post-deploy.yml`, then **"Run upgrade in MariaDB container"** (`upgrade_mariadb`, `KOLLA_UPGRADE`, `DB_HOST=api_interface_address`, `DB_PORT`, `detach: False`) on **every** mariadb host, in a play without `serial`, with no `run_once` and no image-changed condition. The image appends the output to `mariadb-upgrade.log` (kolla `kolla/docker/mariadb-server/extend_start.sh:47-57`), now with `mariadb-upgrade` | `roles/mariadb/tasks/upgrade.yml:1-26`, `roles/mariadb/tasks/post-upgrade.yml:1-24`; `mariadb.yml:74-96` |
| **deploy-containers** | `check-containers.yml` -> `lookup_cluster.yml` (prerequisite for the handlers; comment `# handlers prerequisite`). Handlers at the end of the role play, then the restart plays. No post-configuration (`when` lists deploy/reconfigure/upgrade only) | `roles/mariadb/tasks/deploy-containers.yml:1-7`; `mariadb.yml:90` |
| **pull** | `service-images-pull` (pulls `mariadb`; no clustercheck image in 2026.1) | `roles/mariadb/tasks/pull.yml` |
| **stop** | `service-stop`: `stop_container` for each enabled, mapped service **on all hosts at once**, unless the name is in `skip_stop_containers` | `roles/mariadb/tasks/stop.yml`, `roles/service-stop/tasks/main.yml:2-14` |
| **precheck** | `service-precheck` (inventory group exists) plus free-port checks for 3306/4567/4568/4444, only if no `mariadb` container is listed | `roles/mariadb/tasks/precheck.yml:1-57` |
| **check** | **Since 2025.1:** `kolla-ansible check` exists again (`kolla_ansible/cli/commands.py:526`). `check.yml` = `service-check` (fails if a container of the role is missing or not running; the unhealthy test finds nothing in 23.0.0, [F25](../findings.md#f25)). **Changed in 2026.2:** then a `kolla_toolbox mysql_query` of `wsrep_cluster_status`, `wsrep_local_state_comment`, `wsrep_ready` and `wsrep_connected` at the host's own address (`api_interface_address`, `mariadb_port`) as `mariadb_shard_database_user`, with the CA when `database_enable_tls_backend`, 6 retries x 10 s, a `rescue` that fails with the last result, and an assert of `Primary`, `Synced`, `ON`, `ON`. 2026.1 ran `SHOW DATABASES;` through `database_address`, the VIP. It runs on **every** mariadb host, in post-configuration and at the end of recovery | `roles/mariadb/tasks/check.yml:1-47`; `roles/service-check/tasks/main.yml:3-40`; `roles/mariadb/tasks/recover_cluster.yml:245-246` |
| **config** (genconfig) | `config.yml`. Nothing notifies, so nothing restarts | `roles/mariadb/tasks/config.yml:1-112` |
| **backup** | `backup.yml`: one-shot `mariabackup` container (`detach: False`, `remove_on_exit: True`) on `mariadb_backup_host` only (and only if `mariadb_backup_possible`), using the image of the running `mariadb` container when there is one, mounting `mariadb:/var/lib/mysql` and `mariadb_backup:/backup` and running `kolla_set_configs && /usr/local/bin/kolla_mariadb_backup.sh` with `BACKUP_TYPE` | `roles/mariadb/tasks/backup.yml:1-35`; `roles/mariadb/defaults/main.yml:91` |
| **recovery** (`mariadb-recovery`) | `kolla_action=deploy` with `mariadb_recover=true`, so `deploy.yml` runs and `bootstrap.yml` includes `recover_cluster.yml`. The port and WSREP block of `lookup_cluster.yml` is **skipped** (`when: not mariadb_recover`). `mariadb_recovery.yml` has no restart and no post-configuration plays, so `register.yml` does not run; `recover_cluster.yml` ends with `check.yml` | `roles/mariadb/tasks/lookup_cluster.yml:20-22`, `roles/mariadb/tasks/bootstrap.yml:11-13`, `roles/mariadb/tasks/recover_cluster.yml:245-246`; `mariadb-recovery.yml:1-13` |
| **migrate-container-engine** | **Since 2025.1.** `kolla-ansible migrate-container-engine` runs `site.yml` with `kolla_action: deploy` and `migration_flag` (`migrate-container-engine.yml:13-18`). `deploy.yml` then imports `recover_cluster.yml` with `mariadb_cluster_exists: true` **before** `bootstrap.yml`, and `lookup_cluster.yml` skips its `create_volume` (`deploy.yml:8-12`; `lookup_cluster.yml:2-9`). So every MariaDB container is stopped and the cluster is rebuilt from the largest seqno under the new engine, as in a recovery (1.3, Recovery). NOT AVAILABLE: what the `container-engine-migration` role does to the volumes before that | `migrate-container-engine.yml:1-22` |

#### `lookup_cluster.yml` (runs on deploy, reconfigure, upgrade and deploy-containers)

1. `create_volume mariadb`, unless `migration_flag` is set. If the volume already existed (not changed), the host joins
   group `mariadb_shard_<id>_had_volume_True` (`:2-15`).
2. `mariadb_cluster_exists = groups[mariadb_shard_group + '_had_volume_True'] is defined` (`:17-19`).
3. Unless recovering: `wait_for` port 3306 with `search_regex: MariaDB`, `timeout: 10`, `ignore_errors`, then
   `group_by mariadb_shard_<id>_port_alive_{True,False}` (`roles/mariadb/tasks/lookup_cluster.yml:20-36`).
4. **Fail fast** with "MariaDB cluster exists but is stopped. Please start it using kolla-ansible mariadb-recovery" if
   the shard has more than one node, the cluster exists and no node is alive (`roles/mariadb/tasks/lookup_cluster.yml:38-45`).
5. On alive nodes, `kolla_toolbox mysql_query` `SHOW STATUS LIKE "wsrep_local_state_comment"`, then
   `group_by mariadb_shard_<id>_sync_status_<state>` (`roles/mariadb/tasks/lookup_cluster.yml:47-74`).
6. **Fail fast** with "MariaDB cluster is not synced" unless *every* alive node is `Synced` (`roles/mariadb/tasks/lookup_cluster.yml:76-82`). So a reconfigure
   refuses to run while any node is Donor or Joining.

With `migration_flag`, step 1 is skipped and `mariadb_volume` stays undefined; `mariadb_volume is not changed` is then
true, so every host lands in `_had_volume_True` (`:10,13-14`). NOT AVAILABLE: whether that is the intent; it is what the
expression gives.

#### First bootstrap (`bootstrap_cluster.yml`)

- On `groups[mariadb_shard_group][0]` only, when no host had a volume: run `bootstrap_mariadb` (`KOLLA_BOOTSTRAP`,
  `DB_ROOT_PASSWORD`, `DB_MAX_TIMEOUT`), `detach: False`, notify **`Bootstrap MariaDB cluster`**, and
  `set_fact bootstrap_host` (`roles/mariadb/tasks/bootstrap_cluster.yml:1-27`).

#### Recovery (`recover_cluster.yml`), in order

All lines below are in `roles/mariadb/tasks/recover_cluster.yml`.

1. Fail if no cluster volume exists ("MariaDB cluster was not found. Is your inventory correct?") (`roles/mariadb/tasks/recover_cluster.yml:2-5`).
2. Delete every `/tmp/kolla_mariadb_recover_inventory_name_*` file on the **controller** (`delegate_to: localhost`,
   `run_once`, `with_fileglob`), only when `mariadb_recover_inventory_name` is not given (`:7-16`).
3. The following block is skipped if `mariadb_recover_inventory_name` is supplied with `-e`, which lets the operator
   force the bootstrap host (`:18-21`):
   - **Stop the `mariadb` container on every host** (`:22-28`), `ignore_missing`. This happens even if some nodes are
     healthy, so running recovery on a partially-up cluster causes a full DB outage.
   - Run `mariadb_wsrep_recovery` with `BOOTSTRAP_ARGS=--wsrep-recover`, `detach: false` (`:30-46`).
   - Copy `<container_engine_volumes_path>/kolla_logs/_data/mariadb/mariadb.log` to `/tmp/mariadb_tmp.log` on the host,
     take the seqno of the last `Recovered position` line in the whole file with `awk` (`:48-59`), and delete the copy
     (`:61-67`). `seqno = stdout_lines[0]` (`:69-72`). The path follows the engine (`group_vars/all/common.yml:74`). NOT
     AVAILABLE: whether an empty parse makes that host fail and so drops it from the play.
   - Each host compares its seqno against every other host of its shard, using a bash regex guard. A host with **no
     larger peer** writes its own name to the controller temp file of its shard (`:74-94`). On a tie, every tied host
     writes and the last writer wins (harmless when the seqnos are equal).
   - Every host reads the chosen name with `lookup('file', ...)` (`:96-99`).
4. `bootstrap_host = mariadb_recover_inventory_name` (`:101-103`). On that host,
   `lineinfile grastate.dat safe_to_bootstrap: 1`, editing the volume path on the host directly (`:105-116`).
5. **Since 2026.1:** on every host, `galera.cnf` is rendered again, with `primary_host_on_recovery` true on the
   bootstrap host only, which adds `pc.bootstrap=yes;` to its `wsrep_provider_options` (`:118-132`;
   `roles/mariadb/templates/galera.cnf.j2:34`).
6. On the bootstrap host: start a `mariadb` container with `BOOTSTRAP_ARGS: --wsrep-new-cluster`, label `BOOTSTRAP` and
   `restart_policy: oneshot` -> wait for the port -> wait, through `kolla_toolbox mysql_query`, for `wsrep_evs_state` to
   report `OPERATIONAL` (10 x 6 s) (`roles/mariadb/tasks/recover_cluster.yml:134-185`). **Since 2026.1:** no `SET GLOBAL
   wsrep_provider_options='pc.bootstrap=yes'` with the root password on the `docker exec` command line any more.
7. **"Restart slave MariaDB container(s)"**: `start_container` on all other hosts **at once**, for the enabled, mapped
   services, then wait for the port (`:187-216`). **Since 2026.1:** then wait until each of them reports `Synced`,
   30 x 10 s, because a restart of the bootstrap host during an IST leaves the joiner disconnected, says the comment
   (`:218-240`).
8. **Since 2026.1:** render the bootstrap host's `galera.cnf` again without `pc.bootstrap` (`:242-257`).
9. **"Restart master MariaDB container(s)"**: `recreate_or_restart_container` on the bootstrap host (drops the bootstrap
   args and label), then waits for the port (`:259-285`). Finally `check.yml` (`:287-288`).
10. Handlers notified by `check-containers` do nothing for `Restart mariadb container`: they need the `_port_alive_*`
   groups, which recovery never creates (`roles/mariadb/handlers/main.yml:59-74`), and `mariadb-recovery.yml` has no
   restart plays anyway. The 2025.1 handler 7 (`Restart mariadb-clustercheck container`) is gone in 2026.1.

### 1.4 Config files generated (`ansible/roles/mariadb/tasks/config.yml`)

**Since 2025.1:** no task of `config.yml` notifies. A changed file reaches the containers only through the compare
of `check-containers.yml` (section 0), which reads the files listed in `config.json`.

| Destination (`/etc/kolla/...`) | Source / merge order | Seen by the compare | Lines |
|---|---|---|---|
| `mariadb/` dir | (directory), only for enabled, mapped services | n/a | `roles/mariadb/tasks/config.yml:2-10` |
| `mariabackup/` dir | only if `enable_mariabackup` and the host is `mariadb_backup_host` | n/a | `:12-22` |
| `mariabackup/my.cnf` | `merge_configs`: `roles/mariadb/templates/backup.my.cnf.j2` + `/etc/kolla/config/backup.my.cnf` + `/etc/kolla/config/mariadb/<host>/backup.my.cnf`. **Since 2025.1:** the template contains backup user/password and `host={{ api_interface_address }}`, `port={{ mariadb_port }}`, i.e. the backup host itself instead of the VIP | no (one-shot container) | `roles/mariadb/tasks/config.yml:24-37`; `roles/mariadb/templates/backup.my.cnf.j2:1-6` |
| `mariadb/wsrep-notify.sh` | **Since 2026.1:** templated from `/etc/kolla/config/mariadb/wsrep-notify.sh` when that file exists on the deploy host (checked once, `delegate_to: localhost`); `galera.cnf` then sets `wsrep_notify_cmd` | yes, when present | `roles/mariadb/tasks/config.yml:39-57`; `roles/mariadb/templates/mariadb.json.j2:18-24` |
| `mariadb/config.json` | `roles/mariadb/templates/mariadb.json.j2`. **Since 2025.1:** the command is `/usr/bin/mariadbd-safe`, and with `database_enable_tls_backend` the CA, certificate and key are copied to `/etc/mariadb/certs/` (`roles/mariadb/templates/mariadb.json.j2:3,25-43`). **Since 2026.1:** `healthcheck.cnf` and `wsrep-notify.sh` entries (`:11-24`). It still recursively chowns `/var/log/kolla/mariadb` and `/var/lib/mysql` on every `COPY_ALWAYS` start, the bootstrap, upgrade and `--wsrep-recover` one-shots included (`roles/mariadb/templates/mariadb.json.j2:63-67`; [Kolla images §5.4](../../concepts/kolla-images.md#54-mariadb-what-the-image-does-not-do)) | yes (file and command) | `roles/mariadb/tasks/config.yml:59-65` |
| `mariabackup/config.json` | `roles/mariadb/templates/mariabackup.json.j2` | no | `roles/mariadb/tasks/config.yml:67-77` |
| `mariadb/galera.cnf` | `merge_configs`: `roles/mariadb/templates/galera.cnf.j2` + `/etc/kolla/config/galera.cnf` + `/etc/kolla/config/mariadb/<host>/galera.cnf` | yes | `roles/mariadb/tasks/config.yml:79-91` |
| `mariadb/healthcheck.cnf` | **Since 2026.1:** `merge_configs`: `roles/mariadb/templates/healthcheck.cnf.j2` (monitor user and password) + `/etc/kolla/config/healthcheck.cnf` + `/etc/kolla/config/mariadb/<host>/healthcheck.cnf`, when healthchecks are enabled | yes | `roles/mariadb/tasks/config.yml:93-107` |
| certificates | `copy-certs.yml` = `service-cert-copy` when `database_enable_tls_backend`, which is on only with ProxySQL and `kolla_enable_tls_backend` (`group_vars/all/common.yml:366`); **since 2026.1:** included only when `mariadb_copy_certs` (CA copy or backend TLS, `roles/mariadb/defaults/main.yml:105`) | yes, when listed in `config.json` | `roles/mariadb/tasks/config.yml:109-112`; `roles/mariadb/tasks/copy-certs.yml:12-17` |

The clustercheck xinetd file is still not generated (`roles/mariadb/templates/`).

Notable `galera.cnf.j2` contents (`roles/mariadb/templates/galera.cnf.j2`):
- `wsrep_cluster_address=gcomm://` lists **all** hosts of the shard group when there are two or more, and is empty on a
  single node (`roles/mariadb/templates/galera.cnf.j2:32`). Adding or removing a DB node therefore changes galera.cnf on every node of the shard, which
  triggers a batched restart of the whole shard.
- `innodb_buffer_pool_size` is 40 % of `ansible_facts.memtotal_mb`, capped at 8192M (`:56-61`). The file depends on
  facts, so a RAM change causes a restart.
- **Since 2025.1:** `innodb_log_file_size = '2048M'` by default (`:67`; `group_vars/all/mariadb.yml:51`), the TLS lines
  when `database_enable_tls_backend` (`:13-17`), and `mariadb_wsrep_extra_provider_options` appended to
  `wsrep_provider_options` (`:34`).
- `wsrep_sst_method={{ mariadb_wsrep_sst_method }}` (default `mariabackup`) and `wsrep_sst_auth={{ database_user }}:{{
  database_password }}` (root credentials) (`:43-44`); `max_connections=10000` (`:51`).
- **Since 2026.1:** `pc.bootstrap=yes;` at the start of `wsrep_provider_options` when `primary_host_on_recovery` is
  true, set only by the recovery (`roles/mariadb/templates/galera.cnf.j2:34`); `wsrep_notify_cmd = /usr/local/bin/wsrep-notify.sh` when the operator's
  script exists (`:47-49`); `innodb_flush_log_at_trx_commit = 0` and `innodb_autoinc_lock_mode = 2` (`:62-65`,
  [F30](../findings.md#f30)).

**First 2026.1 run (FACT plus reasoning):** the 2025.1 `galera.cnf` had neither InnoDB option, the 2025.1 `config.json`
had no `healthcheck.cnf`, and the image, the health check and, on Debian and Ubuntu, the volume list change, so the
compare reports every `mariadb` container changed on the first 2026.1 run that renders these files. The restart is the
batched one of 1.5. NOT AVAILABLE: whether 10.11 and 11.4 nodes coexist in one Galera cluster during the batches.

### 1.5 Handlers (`ansible/roles/mariadb/handlers/main.yml`), in definition order

| # | Name | listen | Action / logic | Lines |
|---|---|---|---|---|
| 1 | Starting first MariaDB container | `Bootstrap MariaDB cluster` | `start_container mariadb` with `BOOTSTRAP_ARGS: --wsrep-new-cluster`, label `BOOTSTRAP`, `restart_policy: oneshot` | `roles/mariadb/handlers/main.yml:2-20` |
| 2 | Wait for first MariaDB service port liveness | `Bootstrap MariaDB cluster` | `wait_for` 3306 `search_regex MariaDB`, retries 10, delay 6 | `:23-34` |
| 3 | Wait for first MariaDB service to sync WSREP | `Bootstrap MariaDB cluster` | **since 2025.1:** `kolla_toolbox mysql_query` as `database_user` to the host's own address, until `Synced`, 10 x 6 s, with no `no_log` | `:36-52` |
| 4 | Ensure MariaDB is running normally on bootstrap host | `Bootstrap MariaDB cluster` | `group_by mariadb_bootstrap_restart` | `:54-57` |
| 5 | **Restart MariaDB on existing cluster members** | `Restart mariadb container` | `group_by mariadb_restart` for hosts in `<shard>_port_alive_True` | `:59-65` |
| 6 | Start MariaDB on new nodes | `Restart mariadb container` | `group_by mariadb_start` for hosts in `<shard>_port_alive_False` that are not `bootstrap_host` | `:67-74` |

**Since 2026.1:** the seventh handler of 2025.1, `Restart mariadb-clustercheck container`, is gone with the
service; the file ends at line 74.

**Since 2025.1:** handlers 5 and 6 listen to `Restart mariadb container`, the name `service-check-containers`
builds from the key `mariadb` (`roles/service-check-containers/tasks/main.yml:42`), and no handler has the
`kolla_action != "config"` guard any more.

The monitor user is created by `register.yml` in post-configuration (`roles/mariadb/tasks/register.yml:20-36`); **since
2026.2** no longer also by the loadbalancer play.

`restart_services.yml` (run by the three restart plays of `mariadb.yml`): `recreate_or_restart_container mariadb` ->
wait for port 3306 (`timeout 60`, `retries 10`, `delay 6`) -> wait, through `kolla_toolbox mysql_query`, for WSREP
`Synced` (**10 x 6 s = about 60 s budget**). The WSREP wait is skipped for new nodes joining an existing cluster ("we
don't want to wait for new nodes to fully sync") (`roles/mariadb/tasks/restart_services.yml:1-53`).

**Rolling semantics (FACT, from the plays and the Ansible source):** the role play only fills the groups.
`Restart mariadb services` then runs `restart_services.yml` on the hosts of `mariadb_restart` in batches of
`serial: "33%"`, and `Start mariadb services` does the same for `mariadb_start` (`mariadb.yml:19-55`). The batch size is
`int(0.33 × N)`, at least 1 (section 0): with up to 6 hosts to restart, **one node at a time**, each waiting for port +
Synced before the next batch starts; with 7 to 9 hosts, 2 at a time; with 10 to 12, 3 at a time. That stays below a
third of the nodes, so a majority stays up while one batch restarts. NOT AVAILABLE: the order of the batches, which
follows the order in which `group_by` added the hosts to `mariadb_restart` (ansible-core 2.21.7
`lib/ansible/inventory/manager.py:718`; `lib/ansible/executor/playbook_executor.py:267`), and so in which
batch node 0 restarts.
- **Failure mode:** if one node fails its port or 60 s WSREP-sync wait (for example a long IST/SST), only *that host* is
  marked failed. When that is every host of the batch (always so with up to 6 nodes, one host per batch), ansible-core
  stops the playbook and the later batches are not restarted; when other hosts of the batch succeed, the next batch
  still restarts its nodes (ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:189-195`). The restart plays
  set `max_fail_percentage`, default 100, which adds no stop; an operator value (`mariadb_max_fail_percentage` or
  `kolla_max_fail_percentage`) lower than the failed share of a batch stops the play at that batch
  (`mariadb.yml:26-29,45-48`; ansible-core 2.21.7 `lib/ansible/plugins/strategy/linear.py:364-378`). They set no
  `any_errors_fatal`. NOT AVAILABLE: whether the failed node is then still joining, whether that can leave a single
  Synced node acting as donor, and so how large the quorum and availability risk is.

**Handler and play order consequences (FACT):**
- *First deploy:* `check-containers` notifies `Restart mariadb container` on every host (no container exists yet, so the
  compare reports a change), and the bootstrap host additionally gets `Bootstrap MariaDB cluster`. Order: handlers 1-3
  (bootstrap node up with `--wsrep-new-cluster` and Synced) -> 4 groups the bootstrap node -> 5 groups nothing (no alive
  nodes) -> 6 groups all other nodes. Then the `Start mariadb services` play starts the other nodes in 33 % batches,
  each waiting for Synced (the cluster did not exist), then `Restart bootstrap mariadb service` recreates the bootstrap
  node as a normal one (the `BOOTSTRAP` label differs), then post-configuration creates the users and runs `check.yml`.
  NOT AVAILABLE: what `compare_container` reports for a container that does not exist yet; the sequence above assumes it
  reports a change, as the first deploy needs.
- *Scale-out:* `Restart mariadb services` restarts the existing members first, batch by batch (their
  `wsrep_cluster_address` changed), then `Start mariadb services` starts the new nodes in batches without waiting for
  SST to finish.

### 1.6 Bootstrap, DB and registration; what re-runs on reconfigure

- `bootstrap_mariadb` runs **only** when no host had a `mariadb` volume and only on `groups[mariadb_shard_group][0]`
  (`bootstrap.yml:5-9`). It does not re-run on reconfigure.
- `register.yml` **runs on every deploy/reconfigure/upgrade** (post-configuration play), on the first host of the shard,
  logging in at that host's own `api_interface_address` (not the VIP): it creates the shard root user
  (`root_shard_<id>`, password re-applied, `*.*:ALL,GRANT`) and the monitor user with `USAGE,REPLICATION CLIENT`
  (`roles/mariadb/tasks/register.yml:1-36`); **since 2026.1:** the monitor password is always set, and the CA is
  passed when `database_enable_tls_backend`. When `enable_mariabackup` is set it also, on
  `mariadb_backup_host`, creates the backup user (`append_privs`, password re-applied) with
  `RELOAD,PROCESS,LOCK TABLES,BINLOG MONITOR` on `*.*` plus `CREATE,ALTER,INSERT` on `mysql.mariadb_backup_history`, and
  grants `CREATE,INSERT,SELECT` on `mysql.*` (`:38-76`).
- `check.yml` runs on every deploy/reconfigure/upgrade, on every mariadb host, through the VIP (1.3).
- `lookup_cluster.yml` checks (port, WSREP, fail-fast) run on every deploy/reconfigure/upgrade/deploy-containers.
- Backup prerequisite: `my.cnf`, the backup user and the `mariabackup` config are created only by deploy/reconfigure
  with `enable_mariabackup: yes`. `kolla-ansible mariadb-backup` itself runs only `backup.yml`. A reconfigure is
  therefore required after enabling backups (`roles/mariadb/tasks/config.yml:12-37,67-77`,
  `roles/mariadb/tasks/register.yml:38-76`, `roles/mariadb/tasks/backup.yml:1-35`).

### 1.7 Dependencies

- **Explicit:** none in role metadata (no `meta/`). The loadbalancer play must have configured the database front end
  (ProxySQL users and rules), through `loadbalancer-config` (`roles/mariadb/tasks/loadbalancer.yml:2-7`;
  `roles/loadbalancer-config/tasks/main.yml:2-10`).
- **Implicit:**
  - `lookup_cluster.yml`, `restart_services.yml` and `register.yml` log in at the node's own address
    (`roles/mariadb/tasks/lookup_cluster.yml:59`, `roles/mariadb/tasks/restart_services.yml:38`,
    `roles/mariadb/tasks/register.yml:9`), since 2025.1. In 2026.1 `check.yml` logged in at `database_address`, the VIP;
    **since 2026.2** it logs in at the node's own address too (`roles/mariadb/tasks/check.yml:16`), so the post-deploy
    step and the end of a recovery no longer test ProxySQL. The services log in at `database_address`
    (`group_vars/all/common.yml:361`).
  - `kolla_toolbox` (from `common`) for the `mysql_query` and `mysql_user` modules, which now carry the WSREP waits as
    well.
  - Facts: `hostname` (`wsrep_node_name`) and `memtotal_mb`.
- **Consumers:** the tasks of 27 roles use `kolla_toolbox mysql_db` (29 in 2025.1)
  (`grep -l "module_name: mysql_db" roles/*/tasks/*.yml`). The services log in at `database_address`, the VIP (for
  example `roles/keystone/defaults/main.yml:79`). Which backend receives writes now depends on ProxySQL's Galera host
  groups ([fact sheet A](a-infra-lb-ovn.md)); the HAProxy mode, where writes went to the first host of the default
  shard, is gone in 2026.1.

### 1.8 Operationally notable behaviour, risks and oddities

1. **Reconfigure with a galera.cnf change.** The compare notifies every node, and the restart is batched by
   `Restart mariadb services` (`serial: "33%"`: 1 node at a time up to 6 nodes, `mariadb.yml:19-36`). Each batch waits
   for the port and `Synced` before the next. NOT AVAILABLE: how ProxySQL (the default) moves the writer away from a
   restarting node and back, and whether in-flight client connections are dropped at each step.
2. **No longer applies in 2026.2:** the non-rolling clustercheck restart of the HAProxy mode. The clustercheck container,
   its handler and the HAProxy mode are gone (1.2, 1.5).
3. **WSREP-sync wait is only about 60 s** (`restart_services.yml:31-53`, 10 x 6 s at `:45-46`; handlers `:36-52`). A
   restart that needs IST or SST longer than that fails the host, and see the failure-mode note in 1.5.
4. **Fail-fast guards.** Reconfigure aborts if the cluster is fully stopped (multi-node) or any alive node is not Synced
   (`lookup_cluster.yml:38-45,76-82`). `kolla-ansible stop` stops every node at once (`service-stop`), so **the next
   deploy/reconfigure fails** until `kolla-ansible mariadb-recovery` is run.
5. **Recovery takes the whole cluster down.** It stops all `mariadb` containers unconditionally
   (`recover_cluster.yml:22-28`), starts all non-bootstrap nodes at once (concurrent SST/IST load on the single
   bootstrap node, `:187-216`), and restarts the bootstrap node after the others have only opened their port
   (`:259-285`). **Since 2026.1:** it now waits until every other node reports `Synced` before that restart
   (`:218-240`), which the code comment ties to aborted ISTs; how long a large SST takes against that 300 s budget is
   NOT AVAILABLE. **Since 2025.1:** `migrate-container-engine` goes through the same path on every MariaDB node (1.3).
6. **No longer holds in 2026.2:** the recovery bug of 2024.1. "Restart slave/master MariaDB container(s)" now loop over
   `mariadb_services | select_services_enabled_and_mapped_to_host` (`roles/mariadb/tasks/recover_cluster.yml:228,228`),
   so recovery no longer tries to start a disabled `mariadb_clustercheck`; in 2026.1 the service is gone.
7. **Recovery assumptions.** It relies on the engine's volume directory on the host (`recover_cluster.yml:51,109`;
   `group_vars/all/common.yml:74`), a fixed `/tmp/mariadb_tmp.log` on each host (`roles/mariadb/tasks/recover_cluster.yml:48-67`) and a fixed temp file per shard on
   the controller (`roles/mariadb/defaults/main.yml:76`), and it deletes every shard's temp file first (`recover_cluster.yml:7-16`),
   so concurrent recoveries from one controller would collide.
8. **Upgrade.** `mariadb-upgrade` (`upgrade_mariadb`) runs on **all nodes concurrently** and on every upgrade, even when
   the image is unchanged, in the post-configuration play after the batched restarts (`mariadb.yml:74-96`,
   `roles/mariadb/tasks/post-upgrade.yml:2-24`). NOT AVAILABLE: whether concurrent `mariadb-upgrade` on Galera nodes
   conflicts. **Since 2026.1:** the role play first sets the SST method to `rsync` and back around its config pass
   ([F31](../findings.md#f31); `roles/mariadb/tasks/upgrade.yml:2-26`). The 2026.1 removal of `mariadb_clustercheck`
   is gone in 2026.2, so a container left from 2025.1 stays.
9. **Backup.** It runs only on `mariadb_backup_host`, the first host of the shard (`roles/mariadb/defaults/main.yml:87`;
   `roles/mariadb/tasks/backup.yml:33-35`), and `my.cnf` now points the client at that host's own address (`roles/mariadb/templates/backup.my.cnf.j2:5-6`), so the
   tool reads the server whose files it copies. **Since 2025.1:** the image's `kolla_mariadb_backup.sh` writes
   `mysqlbackup-<date>.qp.xbc.xbs.gz` under `full-<date>/` (kolla `kolla/docker/mariadb-server/backup.sh:7-21`), and
   kolla-ansible always runs it (`roles/mariadb/tasks/backup.yml:16`). The 2026.1 image also shipped
   `kolla_mariadb_backup_replica.sh`, never called; **the 2026.2 image no longer ships it**. **Since 2026.2:** with
   `database_enable_tls_backend` the CA is copied for `mariabackup` and `backup.my.cnf` sets `ssl_ca`
   (`roles/mariadb/tasks/copy-certs.yml:2-10`, `roles/mariadb/templates/backup.my.cnf.j2:7-9`). Kolla-Ansible does not schedule or
   rotate backups (no such task in `roles/mariadb/tasks/`).
10. **Credentials.** Since 2025.1 most root logins go through `kolla_toolbox`. **Since 2026.1:** the module now
    pushes an inventory and a playbook with the module arguments into the `kolla_toolbox` container through
    `put_archive` and runs `ansible-runner` with only the directory path on its command line
    (`library/kolla_toolbox.py:267-326`, `:371-435`), so the password no longer appears in a process's arguments. The
    tasks `roles/mariadb/tasks/lookup_cluster.yml:52-65`, `roles/mariadb/tasks/restart_services.yml:31-47`,
    `roles/mariadb/tasks/check.yml:8-26` and handler 3 still have no `no_log`. NOT AVAILABLE: what Ansible prints of
    those arguments at a given verbosity. The recovery no longer runs `mariadb -uroot -p...`, but the upgrade's two SST
    switches do, with `no_log` (`roles/mariadb/tasks/upgrade.yml:2-23`), and `galera.cnf` carries `wsrep_sst_auth` with
    the root password (`roles/mariadb/templates/galera.cnf.j2:44`).
11. **Scale-out restarts the whole cluster**, batch by batch (`wsrep_cluster_address`, `roles/mariadb/templates/galera.cnf.j2:32`).
12. **Oddity: hard-coded volume name.** The containers mount `mariadb_datadir_volume` (`roles/mariadb/defaults/main.yml:49`), but
    `lookup_cluster.yml` creates and tests the named volume `mariadb` (`roles/mariadb/tasks/lookup_cluster.yml:2-9`), and the backup
    container mounts `mariadb:/var/lib/mysql` (`roles/mariadb/tasks/backup.yml:30`). NOT AVAILABLE: what bootstrap detection and backup do
    when an operator sets `mariadb_datadir_volume` to another name or a host path.
13. **New oddity: `mariadb_backup_target` is never read.** `group_vars/all/mariadb.yml:42` sets it to `replica` with ProxySQL,
    but no role, template or playbook of the 2026.2 tree uses it, and the 2026.2 image has no replica backup script
    (item 9). NOT AVAILABLE: whether an operator setting it expects a replica backup that does not happen.
14. **Holds again in 2026.2, by design:** the 2025.1 check queried each node's own address; 2026.1 queried
    `database_address`, the VIP; 2026.2 asks each node for its Galera state (`roles/mariadb/tasks/check.yml:6-47`), so a
    deploy no longer fails when ProxySQL does not serve the database, and nothing in the role tests the VIP path.

---

<a id="2-rabbitmq-ansiblerolesrabbitmq-used-twice"></a>

## 2. RabbitMQ (`ansible/roles/rabbitmq`)

**Still no longer holds:** "used twice". There is one broker cluster, and `rabbitmq.yml` has three plays
(`rabbitmq.yml:1-72`).

### 2.1 Plays, hosts, tags, serial

| Play | Lines | Hosts | Tags | Serial | Role vars |
|---|---|---|---|---|---|
| loadbalancer -> `include_role rabbitmq tasks_from: loadbalancer` | `site.yml:352-360` | loadbalancer | `rabbitmq` | loadbalancer play serial | `vars: role_rabbitmq_cluster_cookie: (null), role_rabbitmq_groups: (null)`, blanked so the lazily templated `rabbitmq_services` does not fail; `when: enable_rabbitmq` |
| `Apply role rabbitmq` | `rabbitmq.yml:3-29` | `rabbitmq` + `&enable_rabbitmq_True` | `rabbitmq` | **none** | `import_role` with `vars:` `role_rabbitmq_cluster_cookie: rabbitmq_cluster_cookie`, `_cluster_port: 25672`, `_epmd_port: 4369`, `_groups: rabbitmq`, `_management_port: 15672`, `_monitoring_user/_password`, `_password`, `_port: 5672` (5671 with TLS), `_prometheus_port: 15692`, `_user` (`rabbitmq.yml:18-29`; `group_vars/all/rabbitmq.yml:15-19`) |
| `Restart rabbitmq services` | `rabbitmq.yml:31-51` | `rabbitmq_restart` + `&enable_rabbitmq_True` | `rabbitmq` | **`"33%"`** | runs `restart_services.yml` |
| `Apply rabbitmq post-configuration` | `rabbitmq.yml:53-72` | `rabbitmq` + `&enable_rabbitmq_True` | `rabbitmq` | none | `post-deploy.yml` (`rabbitmqctl enable_feature_flag all`) for deploy/reconfigure/upgrade |

- `enable_rabbitmq` defaults to yes when either `om_rpc_transport` or `om_notify_transport` is `rabbit`
  (`group_vars/all/rabbitmq.yml:2`).
- `project_name` is `rabbitmq` (`roles/rabbitmq/vars/main.yml:2`), so the container, the config directory
  `/etc/kolla/rabbitmq`, the log dir and the restart group `rabbitmq_restart` all use that name
  (`roles/rabbitmq/defaults/main.yml:4,12,16`; `roles/rabbitmq/handlers/main.yml:4`).
- **What the absence of `kolla_serial` means:** `kolla_serial` is ignored. The role play handles every node in one
  batch; restarts come from the restart play with a fixed `serial: "33%"`.
- `--tags rabbitmq` (or `--skip-tags rabbitmq`) affects the broker plays and the loadbalancer fragment together.
- **Commands, since 2025.1:** there is no `kolla-ansible rabbitmq-upgrade` command any more (`pyproject.toml:39-65`
  lists none). The playbook `rabbitmq-upgrade.yml` still exists and still builds the image name
  `rabbitmq-<rabbitmq_version_suffix with dots replaced by dashes>`, now from `docker_image_url`
  (`rabbitmq-upgrade.yml:19-23`). **Since 2026.1:** the kolla image repository has one image, `rabbitmq`; 2025.1 had
  `rabbitmq` with RabbitMQ 4.0 (Erlang 26.2) and `rabbitmq-4-1` with RabbitMQ 4.1 (Erlang 27), and 2026.1 RabbitMQ 4.2.
  **Since 2026.2:** RabbitMQ 4.3 and Erlang 27 (kolla `kolla/docker/rabbitmq/Dockerfile.j2:27-30`).
  `kolla-ansible rabbitmq-reset-state` runs `rabbitmqctl stop_app`, `force_reset` (**since 2026.1:** or `reset` when
  `force_reset` fails), `start_app` and `await_online_nodes` on **every** rabbitmq host, with no `serial` and no
  `max_fail_percentage` (`kolla_ansible/cli/commands.py:451-462`; `rabbitmq-reset-state.yml:1-9`;
  `roles/rabbitmq/tasks/reset-state.yml:1-24`).

### 2.2 `rabbitmq_services` (`ansible/roles/rabbitmq/defaults/main.yml:2-44`)

In 2026.2 the dict spans `roles/rabbitmq/defaults/main.yml:2-30` (the heading keeps its earlier range so that links stay
stable).

| Key | container_name | group | enabled | Notable |
|---|---|---|---|---|
| `rabbitmq` | `{{ project_name }}` (`rabbitmq`) | `{{ role_rabbitmq_groups }}` | `true` | `environment`: `KOLLA_CONFIG_STRATEGY`, **`RABBITMQ_CLUSTER_COOKIE: role_rabbitmq_cluster_cookie`**, `RABBITMQ_LOG_DIR`. `bootstrap_environment` adds `KOLLA_BOOTSTRAP` (`:8-16`). Data volume `{{ rabbitmq_datadir_volume }}:/var/lib/rabbitmq/` (`:55`), default `rabbitmq` (`group_vars/all/rabbitmq.yml:13`). Healthcheck `healthcheck_rabbitmq` when healthchecks are enabled (`roles/rabbitmq/defaults/main.yml:40-51`). HAProxy: only `rabbitmq_management` (http, 15672, `host_group: rabbitmq`, internal only); **since 2026.1:** `tls_backend` follows `rabbitmq_enable_tls`, and the backend checks `GET /api/overview` with HTTP basic authentication as `rabbitmq_monitoring_user` (`roles/rabbitmq/defaults/main.yml:20-30`). **AMQP 5672 is not load-balanced**: clients get every broker in `transport_url`. No `/etc/timezone` mount any more, and **since 2026.2** no `/etc/localtime` either (`:53-56`) |

Other defaults (`roles/rabbitmq/defaults/main.yml`): `rabbitmq_pid_file: /var/lib/rabbitmq/mnesia/rabbitmq.pid` (`roles/rabbitmq/defaults/main.yml:62`),
`rabbitmq_server_additional_erl_args: "+S 2:2 +sbwt none ..."` (`:64`),
`rabbitmq_cluster_partition_handling: "pause_minority"` (`:68`), `rabbitmq_version_suffix: ""` (`:119`). The HA policy
settings are still defined (`:73-89`), but **no template reads them**: `definitions.json.j2` has no HA policy branch
(2.4). **Since 2026.1:** the stream retention sizes `rabbitmq_stream_max_segment_size_bytes` and
`rabbitmq_stream_segment_max_age` (`:92-103`) and `rabbitmq_allowed_upgrades` (`:132-139`). `rabbitmq_copy_certs`
(`kolla_copy_ca_into_containers` or TLS) and `rabbitmq_enable_tls_backend` (`:124-125`), since 2025.1.

**Erlang cookie:** comes from the `passwords.yml` key `rabbitmq_cluster_cookie` (`etc/kolla/passwords.yml:181`). It is
passed to the broker container as the env `RABBITMQ_CLUSTER_COOKIE` (`roles/rabbitmq/defaults/main.yml:11,15`). The
`kolla_toolbox` role also writes it to `{{ node_config_directory }}/kolla-toolbox/rabbitmq-erlang.cookie` when
`enable_rabbitmq` is set, and `kolla_toolbox` copies it to `/var/lib/rabbitmq/.erlang.cookie` at every `COPY_ALWAYS`
start (`roles/kolla_toolbox/tasks/config.yml:28-36`, `roles/kolla_toolbox/templates/kolla-toolbox.json.j2:9-14`). That
happens only when the `kolla_toolbox` play runs (an untagged run, `-t common` or `-t kolla-toolbox`, `site.yml:98-111`).
The kolla image writes `/var/lib/rabbitmq/.erlang.cookie` **only** when `KOLLA_BOOTSTRAP` is set (kolla
`kolla/docker/rabbitmq/extend_start.sh:7-18`; see
[Kolla images §4](../../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run)), that is
only in the `rabbitmq_bootstrap` container, which runs only when the volume was just created
(`roles/rabbitmq/tasks/bootstrap.yml:2-8,26`). The file persists in the data volume (`roles/rabbitmq/defaults/main.yml:55`). Because the cookie is in
the env, `compare_container` still picks up a cookie change and causes a **batched** recreate, but the recreated
brokers keep their old `.erlang.cookie` file. NOT AVAILABLE (it depends on whether `rabbitmq-server` itself reads
`RABBITMQ_CLUSTER_COOKIE`, which is not in these sources): whether a partition occurs during the roll, or whether the
change is silently not applied to existing brokers while `kolla_toolbox` and any broker bootstrapped later on a fresh
volume get the new cookie.

### 2.3 Task flow per `kolla_action`

| Action | Flow | Evidence |
|---|---|---|
| **deploy** | `version-check.yml` (`run_once`, delegated to the first rabbitmq host, tag `rabbitmq-version-check`; when a `rabbitmq` container is listed it fails unless the step is one minor version, a jump listed in `rabbitmq_allowed_upgrades` (since 2026.1) or no step, and on a downgrade) -> `remove-ha-all-policy.yml` (always since 2025.1: clears an `ha-all` policy if one exists) -> `config.yml` -> `check-containers.yml` -> `bootstrap.yml`; handlers at the end of the role play; then the restart play and post-configuration (`enable_feature_flag all`) | `roles/rabbitmq/tasks/deploy.yml:1-15`, `roles/rabbitmq/tasks/version-check.yml:1-102` (`:66-95` step gate, `:97-102` downgrade, `:2-20` scope), `roles/rabbitmq/tasks/remove-ha-all-policy.yml:1-32`; `rabbitmq.yml:31-72` |
| **reconfigure** | = deploy | `roles/rabbitmq/tasks/reconfigure.yml:2-3` |
| **bootstrap.yml** | `create_volume {{ project_name }}`. **Only when that volume was just created** on that host: run `rabbitmq_bootstrap` with `bootstrap_environment`, `detach: False` | `roles/rabbitmq/tasks/bootstrap.yml:1-26` |
| **upgrade** | `version-check.yml` -> `remove-ha-all-policy.yml` -> `config.yml` -> `feature-flags.yml` (on the running brokers, before their restart) -> `check-containers.yml`; then the restart play (drained, batched) and post-configuration. There is no bootstrap step and **no cluster-wide stop** | `roles/rabbitmq/tasks/upgrade.yml:1-15` |
| **deploy-containers** | `check-containers.yml` only. Handlers at the end of the role play, then the restart play | `roles/rabbitmq/tasks/deploy-containers.yml` |
| **pull** | `service-images-pull` | `roles/rabbitmq/tasks/pull.yml` |
| **stop** | `service-stop`: all nodes **at once** | `roles/rabbitmq/tasks/stop.yml` |
| **precheck** | group check, free ports, and `getent ahostsv4/6 <hostname>` for every rabbit host, failing unless every line resolves to that host's api IP (nodename `rabbit@<hostname>`); TLS files when TLS is on (2026.1 no longer accepted `kolla_tls_backend_cert`/`_key`, which 2025.1 accepted; **since 2026.2** they are accepted again as the last candidates). When a `rabbitmq` container exists: list the queues and assert that every queue except `reply_` and `_fanout` ones is a quorum queue, that `reply_` (and `_fanout` without stream fanout) queues are quorum, and that `_fanout` queues are streams while stream fanout is on. **Since 2025.1:** these asserts no longer depend on any switch, the `ha-all` policy assert is gone, and the `prechecks` role no longer compares HA and quorum ([F17](../findings.md#f17)). **Since 2026.1:** with stream fanout on, the two retention values are validated | `roles/rabbitmq/tasks/precheck.yml:1-186` (`:63-79`, `:81-109`, `:111-165`, `:167-186`) |
| **check** | **Since 2025.1:** `check.yml` = `service-check` (container missing or not running fails; the unhealthy test finds nothing in 22.2.0, [F25](../findings.md#f25)), run by `kolla-ansible check` | `roles/rabbitmq/tasks/check.yml:2-4`; `kolla_ansible/cli/commands.py:526` |
| **config** | `config.yml`. Nothing notifies | `roles/rabbitmq/tasks/config.yml:1-107` |

### 2.4 Config files (`ansible/roles/rabbitmq/tasks/config.yml`)

All files go into `/etc/kolla/{{ project_name }}/`. Except `config.json`, each file uses **`with_first_found`**, which
means a **full replacement** of the template, not a merge:
`/etc/kolla/config/rabbitmq/<inventory_hostname>/<file>` -> `/etc/kolla/config/rabbitmq/<file>` -> the role template.
**Since 2025.1:** none of them notifies; the compare of `check-containers.yml` sees each one through `config.json`
and notifies `Restart rabbitmq container`.

| File | Template highlights | Lines |
|---|---|---|
| `config.json` | `rabbitmq.json.j2`: `/usr/sbin/rabbitmq-server`. Copies the config files, **since 2025.1** the CA bundle to `/var/lib/kolla/share/ca-certificates` when `rabbitmq_copy_certs`, and on every `COPY_ALWAYS` start recursively chowns `/var/lib/rabbitmq` (the data volume, mnesia included); **since 2026.2** it creates `/var/log/kolla/rabbitmq` (`rabbitmq:kolla`, `2775`) and sets its `*.log` files to `0664` instead of chowning that directory recursively (`roles/rabbitmq/templates/rabbitmq.json.j2:2,53-57,59-82`) | `config.yml:12-18` |
| `rabbitmq-env.conf` | `RABBITMQ_NODENAME=rabbit@<hostname>`, `RABBITMQ_DIST_PORT=role_rabbitmq_cluster_port`, `RABBITMQ_PID_FILE`, `ERL_EPMD_ADDRESS=api ip`, `ERL_EPMD_PORT=role_rabbitmq_epmd_port` | `config.yml:20-32`; `roles/rabbitmq/templates/rabbitmq-env.conf.j2:1-10` |
| `rabbitmq.conf` | `listeners.tcp.1 = api_ip:role_rabbitmq_port` (`listeners.ssl.1` with TLS); **`cluster_partition_handling = pause_minority`**; management listener (**since 2026.1:** TLS with `rabbitmq_enable_tls`, `roles/rabbitmq/templates/rabbitmq.conf.j2:13-17`); `management.load_definitions = /etc/rabbitmq/definitions.json`; `cluster_formation.peer_discovery_backend = rabbit_peer_discovery_classic_config` with every host in `groups[role_rabbitmq_groups]` | `config.yml:34-46`; `roles/rabbitmq/templates/rabbitmq.conf.j2:3-26` |
| `erl_inetrc` | `{inet6,true}` for IPv6 | `config.yml:48-60` |
| `advanced.config` | `inet_dist_use_interface` and `inet_dist_listen_min/max = role_rabbitmq_cluster_port` | `config.yml:62-74`; `roles/rabbitmq/templates/advanced.config.j2:2-8` |
| `definitions.json` | vhost `/`; user `role_rabbitmq_user` (administrator) plus the monitoring user (tag `monitoring`, read-only), which **2026.1 enables by default** (`rabbitmq_monitoring_user: openstack-monitoring`, `group_vars/all/rabbitmq.yml:8`). The `ha-all` branch is gone since 2025.1; **since 2026.1:** a `stream-retention-policy` for streams while stream fanout is on, `"policies": []` otherwise | `roles/rabbitmq/tasks/config.yml:76-88`; `roles/rabbitmq/templates/definitions.json.j2:1-31` (users `:6-13`, policies `:14-30`) |
| `enabled_plugins` | `rabbitmq_management`, plus `rabbitmq_prometheus` when Prometheus is enabled | `config.yml:90-102`; `roles/rabbitmq/defaults/main.yml:107-114` |
| certificates | `copy-certs.yml` = `service-cert-copy` when `rabbitmq_copy_certs` (**since 2025.1**: also for the CA alone, without RabbitMQ TLS) | `roles/rabbitmq/tasks/config.yml:104-107`; `roles/rabbitmq/tasks/copy-certs.yml:2-6` |

**Oddity, still harmless:** the override paths are hard-coded to `/etc/kolla/config/rabbitmq/...` and do not include
`{{ project_name }}`; with a single broker they apply to `rabbitmq` (`config.yml:29-30`).

**`definitions.json` on the first 2026.1 run (FACT plus reasoning):** the file changes on every 2025.1 cloud that kept
the defaults: the monitoring user appears, and with stream fanout on (the default) the retention policy replaces
`"policies": []` (`roles/rabbitmq/templates/definitions.json.j2:6-30`). The compare therefore reports every broker
changed, and the brokers restart in the drained, batched restart play; the image changes anyway. RabbitMQ reads the
file through `management.load_definitions` (`roles/rabbitmq/templates/rabbitmq.conf.j2:18`). NOT AVAILABLE: whether the
restarted brokers import the new user and policy into the existing cluster. If the user is missing, HAProxy's
management check fails on every backend and the management API is not served through the VIP; AMQP is not behind
HAProxy and is not affected by that check.

### 2.5 Handlers (`ansible/roles/rabbitmq/handlers/main.yml`), in definition order

| # | Name | listen | Logic | Lines |
|---|---|---|---|---|
| 1 | Restart rabbitmq container | (name) | `group_by {{ project_name }}_restart`. **Since 2025.1:** no `kolla_action != "config"` guard | `roles/rabbitmq/handlers/main.yml:2-4` |

Still holds in 2026.2: there is no first-node-first rule.

`roles/rabbitmq/tasks/restart_services.yml` (run by the restart play): `kolla_container_facts get_containers rabbitmq` -> if that container
is listed: **with more than one rabbitmq host, put the node into maintenance mode** (`community.rabbitmq.rabbitmq_upgrade`
`action: drain`, through `kolla_toolbox`); **since 2025.1, with a single host, `rabbitmqctl stop_app` instead** ->
`recreate_or_restart_container` (with env) -> `<engine> exec <c> rabbitmqctl wait --timeout 60
/var/lib/rabbitmq/mnesia/rabbitmq.pid`. There is **no cluster-membership, partition or quorum check**
(`roles/rabbitmq/tasks/restart_services.yml:1-51`). `get_containers` calls `client.containers.list()` without
`all=True` (`library/kolla_container_facts.py:163-179`). NOT AVAILABLE: whether the Docker and Podman clients then list
stopped containers, and so whether the drain step runs for a stopped broker.

**Rolling semantics (FACT, from the plays and the Ansible source):** `Restart rabbitmq services` runs
`restart_services.yml` on the hosts of `rabbitmq_restart` in `serial: "33%"` batches (`rabbitmq.yml:31-51`); the play's `max_fail_percentage` defaults to 100 (`rabbitmq.yml:38-41`): **one node
at a time** with up to 6 notified nodes, 2 with 7 to 9 (section 0). Restart time grows linearly with N. Only notified
hosts are in the group. If every host of a batch fails (for example the `--timeout 60` wait), the playbook stops before
the next batch (ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:189-195`). NOT AVAILABLE: the order of
the batches, which follows the order in which `group_by` added the hosts
(`lib/ansible/inventory/manager.py:718`).

### 2.6 Bootstrap and registration

- The cluster/user bootstrap is declarative. Users, vhosts and policies come only from `definitions.json`, which is
  loaded at node boot (`roles/rabbitmq/templates/rabbitmq.conf.j2:18`). There is no `rabbitmq_user` task in the role, so a **changed
  `rabbitmq_password` takes effect only through a restart** (batched, via the restart play). The role's `rabbitmqctl`
  calls are limited to the version check, the `ha-all` removal, feature flags, the single-node `stop_app`, the wait and
  `reset-state` (`roles/rabbitmq/tasks/version-check.yml:24`, `roles/rabbitmq/tasks/remove-ha-all-policy.yml:23,30`,
  `roles/rabbitmq/tasks/feature-flags.yml:3`, `roles/rabbitmq/tasks/restart_services.yml:25,51`,
  `roles/rabbitmq/tasks/reset-state.yml:1-25`); the precheck adds a read-only `list_queues`
  (`roles/rabbitmq/tasks/precheck.yml:119`). **Since 2026.1:** `reset-state` runs `rabbitmqctl force_reset` and falls
  back to `rabbitmqctl reset` when it fails, because `force_reset` is not supported with Khepri
  (`roles/rabbitmq/tasks/reset-state.yml:7-15`); the version check also starts a one-shot `rabbitmq_version_check`
  container from the new image (`roles/rabbitmq/tasks/version-check.yml:28-47`).
- The `rabbitmq_bootstrap` container runs only on hosts whose volume is newly created (`roles/rabbitmq/tasks/bootstrap.yml:26`). It does not
  re-run on reconfigure.
- Per-service users and vhosts are created only by the `service-rabbitmq` role
  (`roles/service-rabbitmq/tasks/main.yml:1-45`), which in 2026.1 is still used only by `nova-cell`
  (`roles/nova-cell/tasks/rabbitmq.yml:10,21`). Every other service shares the `openstack` user on vhost `/`
  (`group_vars/all/common.yml:267-285`).

### 2.7 Dependencies

- **Explicit:** none in role metadata (no `meta/`).
- **Implicit:**
  - Hostnames must resolve to the api IP on every node (precheck), because nodenames are `rabbit@<hostname>`.
  - Facts (`hostname`).
  - `kolla_toolbox` (from `common`) for the drain step and `service-rabbitmq`.
  - HAProxy, only for the management UI.
- **Consumers:** the templates of 23 roles render (25 in 2025.1) `rpc_transport_url`, which lists **every** host in
  `groups['rabbitmq']` (`group_vars/all/common.yml:274-277,287-290`; `grep -l rpc_transport_url roles/*/templates`). Keystone is one of
  them (`roles/keystone/templates/keystone.conf.j2:4,53`). Every one of them renders `rabbit_quorum_queue`,
  `rabbit_transient_quorum_queue` and `use_queue_manager` unconditionally, as in 2025.1 (for example
  `roles/keystone/templates/keystone.conf.j2:61-76`).

### 2.8 Operationally notable behaviour, risks and oddities

1. **Reconfigure with a config change** drains and restarts the brokers in `serial: "33%"` batches, one node at a time
   with up to 6 nodes. At most one node is down at a time in that case, so a 3-node cluster keeps 2/3 and stays above
   the `pause_minority` threshold. The restart only runs `rabbitmqctl wait --timeout 60` and has no quorum check
   (`roles/rabbitmq/tasks/restart_services.yml:10-51`). NOT AVAILABLE: whether the next node may be stopped while the quorum queues of the
   freshly restarted node are still catching up.
2. **Upgrade = full outage of the message bus** still does not hold: `upgrade.yml` has no stop step
   (`roles/rabbitmq/tasks/upgrade.yml:1-15`); an image change goes through the same drained, batched restart play as a
   reconfigure (`rabbitmq.yml:31-51`). **Since 2026.1:** the version check accepts the next minor version, the
   same version, or a jump listed in `rabbitmq_allowed_upgrades` (3.13 to 4.0, 4.1 or 4.2; 4.0 to 4.1 or 4.2;
   `roles/rabbitmq/defaults/main.yml:131-138`), and refuses a downgrade
   (`roles/rabbitmq/tasks/version-check.yml:66-102`). The new version is read from a one-shot container of the new image
   (`roles/rabbitmq/tasks/version-check.yml:28-47`). The 2026.1 image ran RabbitMQ 4.2 and the 2026.2 image
   runs 4.3 (kolla `kolla/docker/rabbitmq/Dockerfile.j2:27-30`), so the upgrade is a standard minor step; a cloud still
   on 4.0 or 4.1 is refused, as the list was not extended. The 2025.1 failure
   message that sent operators to the removed `kolla-ansible rabbitmq-upgrade` command is gone. The check runs only
   when a `rabbitmq` container is listed on the first rabbitmq host, and can be skipped with the tag
   `rabbitmq-version-check` (`roles/rabbitmq/tasks/version-check.yml:2-20`). NOT AVAILABLE: whether clients lose RPC
   while each node is drained and restarted on the 4.2 to 4.3 step (to be confirmed by the community).
3. **Uncontrolled full stop** (`kolla-ansible stop`, power loss) followed by deploy: the brokers come back through the
   batched restart play, one batch after another, each waiting `rabbitmqctl wait --timeout 60`. Which node starts first
   is NOT AVAILABLE (`group_by` order). NOT AVAILABLE (RabbitMQ semantics): whether a node that was not the last to stop
   waits for its peers' tables longer than 60 s. FACT: if it does, the wait fails, and with one node per batch (up to 6
   nodes) the playbook stops before the other nodes are started (section 0).
4. **Scaling the rabbitmq group changes `transport_url` in about 23 services**, so it restarts almost every OpenStack
   service cloud-wide when those plays run. It also changes `rabbitmq.conf` (classic_config node list,
   `roles/rabbitmq/templates/rabbitmq.conf.j2:23-26`) on every broker, which causes a batched restart.
5. **Password change.** `definitions.json` changes cause a batched broker restart in the rabbitmq plays. Consumers get
   the new password only when their own plays run later in `site.yml`. NOT AVAILABLE: whether there is an auth-failure
   window in between.
6. **Single-node broker, since 2025.1:** the restart stops the RabbitMQ application with `stop_app` before the
   container restart, instead of a drain (`roles/rabbitmq/tasks/restart_services.yml:22-28`).
7. The precheck runs `getent` for every rabbit host on every rabbit host, so it does N² lookups (`roles/rabbitmq/tasks/precheck.yml:63-79`).
8. **Quorum, transient quorum and stream fanout are always on ([F17](../findings.md#f17))**, as in 2025.1: every service
   renders `use_queue_manager = true`, `rabbit_quorum_queue = true`, `rabbit_transient_quorum_queue = true` and, by
   default, `rabbit_stream_fanout = true` (`roles/keystone/templates/keystone.conf.j2:61-76`;
   `group_vars/all/common.yml:298`). A 2025.1 cloud has already gone through that migration. **Since 2026.1:**
   `om_rabbitmq_qos_prefetch_count` goes from `"1"` to `"50"` (`group_vars/all/common.yml:296`; release note
   `releasenotes/notes/qos_prefetch_count_bump-141e9eea0ca6a663.yaml`). It is rendered as `rabbit_qos_prefetch_count`
   inside the stream-fanout block (`roles/keystone/templates/keystone.conf.j2:72-75`), in 24 templates of 23 roles, so
   on the first 2026.1 run the config of every one of those services changes and it restarts. The precheck still fails
   on classic `reply_` queues and non-stream `_fanout` queues while they exist (`roles/rabbitmq/tasks/precheck.yml:137-164`).
   NOT AVAILABLE: the effect of the larger prefetch on consumers (to be confirmed by the community).
9. **`ha-all` removal on every deploy.** `remove-ha-all-policy.yml` now runs unconditionally on deploy and upgrade
   (`roles/rabbitmq/tasks/deploy.yml:5-6`, `roles/rabbitmq/tasks/upgrade.yml:5-6`) and clears an `ha-all` policy from the first rabbitmq host when one exists
   (`roles/rabbitmq/tasks/remove-ha-all-policy.yml:18-32`). NOT AVAILABLE: what that does to a cloud that still relied on mirrored queues.
10. **Oddity: two volume names.** The broker mounts `rabbitmq_datadir_volume` (`roles/rabbitmq/defaults/main.yml:55`), but
    `bootstrap.yml` creates and tests the volume `{{ project_name }}` (`roles/rabbitmq/tasks/bootstrap.yml:2-8`). With the default both are
    `rabbitmq` (`group_vars/all/rabbitmq.yml:13`). NOT AVAILABLE: whether the cookie bootstrap runs for the real data volume
    when an operator sets another `rabbitmq_datadir_volume`.
11. **Since 2026.1: a monitoring user and an authenticated HAProxy check.** `rabbitmq_monitoring_user` defaults to
    `openstack-monitoring` (`group_vars/all/rabbitmq.yml:8`; 2025.1 set it to an empty string), so
    `definitions.json` now declares a second user with the `monitoring` tag and read-only permissions on `/`
    (`roles/rabbitmq/templates/definitions.json.j2:6-13`). The HAProxy backend of the management UI checks
    `GET /api/overview` with that user in a Basic `Authorization` header (`roles/rabbitmq/defaults/main.yml:20-30`). The
    password `rabbitmq_monitoring_password` already exists in a 2025.1 `passwords.yml`. Consequence (2026.1): the first 2026.1 run
    changed `definitions.json`, which restarted the brokers in batches, and changed the HAProxy config.

---

## 3. Keystone (`ansible/roles/keystone`)

### 3.1 Plays, hosts, tags, serial

| Play | Lines | Hosts | Tags | Serial |
|---|---|---|---|---|
| loadbalancer -> `include_role keystone tasks_from: loadbalancer` | `site.yml:259-264` | loadbalancer | `keystone` | loadbalancer serial |
| `Apply role keystone` | `site.yml:536-547` | `keystone` + `&enable_keystone_True` | `keystone` | **`serial: '{{ kolla_serial\|default("0") }}'`** (`:541`) |

What serial means here:
- With `kolla_serial` unset or 0 (all hosts), every keystone node is handled in **one batch** (ansible-core 2.21.7
  `lib/ansible/executor/playbook_executor.py:286-288`), and handlers restart **all keystone containers at once**
  (section 0, "Handler order"). **Since 2025.1:** `reconfigure` and `upgrade` always pass `kolla_serial=0`, after
  the user's `-e`, so for these two actions the play cannot be batched ([F19](../findings.md#f19)). Only `deploy -e
  kolla_serial=N` (and the other actions that leave it unset) still batch.
- With a batch size n, `run_once` tasks run **once per batch**: bootstrap container (db_sync), key distribution,
  register. Each batch is a separate run on the inventory restricted to that batch, and `run_once` sends a task only to
  the first host left (`playbook_executor.py:174-179`, `lib/ansible/plugins/strategy/linear.py:218-227`).
- Fernet bootstrap is blocked when not all hosts are in the batch (3.6).
- On a batched run, `Init` (expand/migrate) runs in the batch containing `groups['keystone'][0]` and `Finish`
  (contract) in the batch containing `groups['keystone'][-1]`; since `upgrade` can no longer be batched, both now run
  in the single batch.

### 3.2 `keystone_services` (`ansible/roles/keystone/defaults/main.yml:2-62`)

In 2026.2 the dict spans `roles/keystone/defaults/main.yml:2-65` (the heading keeps its earlier range so that links stay
stable).

| Key | container_name | group | enabled | Notable |
|---|---|---|---|---|
| `keystone-api` (**since 2026.2**; `keystone` before) | `keystone_api` (2026.1: `keystone`) | `keystone` | `true` | **Since 2026.2:** image `keystone-api`, config directory `/etc/kolla/keystone-api/` (`roles/keystone/defaults/main.yml:3-11`, `:110-112`); `upgrade` removes the old `keystone` container first ([F34](../findings.md#f34)). **Since 2026.1:** uWSGI, not Apache: `keystone-startup.sh` ends with `exec uwsgi /etc/keystone/keystone-api-uwsgi.ini` (`roles/keystone/templates/keystone-startup.sh.j2:22`), WSGI module `keystone.wsgi.api:application` (`roles/keystone/defaults/main.yml:11`). Volumes include **`keystone_fernet_tokens:/etc/keystone/fernet-keys`** and `/dev/shm`; `/etc/timezone` is no longer mounted, and since 2026.2 neither is `/etc/localtime` (`roles/keystone/defaults/main.yml:191-196`). HAProxy `keystone_internal` (`keystone_internal_port`, 5000) and `keystone_external` (`keystone_public_port`, 5000 unless the single external frontend is on) (`roles/keystone/defaults/main.yml:12-35`; `group_vars/all/keystone.yml:88,90`). **Since 2026.1:** both backends check `GET /healthcheck` and expect status 200, where 2025.1 had a bare `option httpchk` (`roles/keystone/defaults/main.yml:22-23,34-35`). Container healthcheck `healthcheck_curl` on `<api address>:<keystone_public_listen_port>/healthcheck` (`roles/keystone/defaults/main.yml:135-139`) |
| `keystone-fernet` | `keystone_fernet` | `keystone` | `true` | Runs cron with the rotation crontab. Healthcheck `fernet-healthcheck.sh` = `fernet-node-sync.sh --check && fernet-push.sh --check` (`roles/keystone/defaults/main.yml:169`; `roles/keystone/templates/fernet-healthcheck.sh.j2:6`). Shares the `keystone_fernet_tokens` volume (`roles/keystone/defaults/main.yml:44`) |
| `keystone-httpd` | `keystone_httpd` | `keystone` | `enable_keystone_federation` | **Since 2026.1.** Apache from the `httpd` image (`roles/keystone/defaults/main.yml:47-54`, `:114-116`), `-DFOREGROUND` (`roles/keystone/templates/keystone-httpd.json.j2:5`). It listens on `keystone_public_listen_port` (`roles/keystone/templates/httpd-keystone.conf.j2:19`) and passes requests to uWSGI on `127.0.0.1:keystone_wsgi_socket_port` (5001, `roles/keystone/defaults/main.yml:319`; `roles/keystone/tasks/config.yml:137-142`). No fernet volume (`roles/keystone/defaults/main.yml:198-200`) |
| `keystone-ssh` | `keystone_ssh` | `keystone` | `true` | `sshd -D` on `api_interface_address`, port `keystone_ssh_port` 8023 (`roles/keystone/templates/sshd_config.j2:1-2`, `group_vars/all/keystone.yml:93`). Shares the `keystone_fernet_tokens` volume (`roles/keystone/defaults/main.yml:63`) |

There is still no `keystone_token_provider`: `keystone.conf` sets `provider = fernet` unconditionally
(`roles/keystone/templates/keystone.conf.j2:31`), and the ssh and fernet containers are always enabled. **Since 2025.1:**
`keystone_copy_certs` (CA into containers or backend TLS) adds the CA bundle to all three `config.json` files, and
`keystone_database_enable_tls_internal` adds `?ssl_ca=` to the database URL (`roles/keystone/defaults/main.yml:308-312`;
`roles/keystone/templates/keystone.conf.j2:18`); `keystone_federation_oidc_forwarded_headers` and `_claim_delimiter` are new federation
options (`roles/keystone/defaults/main.yml:298-302`).

Relevant globals (`ansible/group_vars/all/`; in 2025.1 they were in the single `group_vars/all.yml`):

| Variable | Value | Line |
|---|---|---|
| `fernet_token_expiry` | 86400 | `group_vars/all/keystone.yml:28` |
| `fernet_token_allow_expired_window` | 172800 | `group_vars/all/keystone.yml:30` |
| `fernet_key_rotation_interval` | expiry + window = 259200 s (3 days) | `group_vars/all/keystone.yml:35` |
| `keystone_internal_url` | `keystone_internal_fqdn \| kolla_url(internal_protocol, keystone_internal_port)`, i.e. `<internal_protocol>://<internal VIP>:5000` | `group_vars/all/keystone.yml:8,11` |
| `keystone_public_url` | `keystone_external_fqdn \| kolla_url(public_protocol, keystone_public_port)` | `group_vars/all/keystone.yml:12` |
| `openstack_auth` | **Since 2026.1:** only `password: keystone_admin_password`; the auth URL, user, project and domains come from the cloud `kolla-admin-internal` (`openstack_auth_cloud`) of the toolbox `clouds.yaml`, which uses `keystone_internal_url` | `group_vars/all/common.yml:300-304`; `roles/kolla_toolbox/templates/clouds.yaml.j2:23-34` |
| `multiple_regions_names` | `[openstack_region_name]` | `group_vars/all/common.yml:322-323` |
| `keystone_default_user_role` | `member` | `group_vars/all/keystone.yml:37` |

### 3.3 Task flow per `kolla_action`

| Action | Flow | Evidence |
|---|---|---|
| **deploy** | `config.yml` -> `check-containers.yml` -> `clone.yml` (dev mode only) -> `bootstrap.yml` -> `flush_handlers` -> `distribute_fernet.yml` -> `register.yml` -> `register_identity_providers.yml` (federation only) | `roles/keystone/tasks/deploy.yml:1-28` |
| **reconfigure** | = deploy, so **bootstrap, distribution and registration all re-run** | `roles/keystone/tasks/reconfigure.yml:2-3` |
| **upgrade** | **since 2026.2:** stop and remove the old `keystone` container (`ignore_missing`, every host at once with `kolla_serial=0`, [F34](../findings.md#f34)) -> `config.yml` -> `check-containers.yml` -> set `log_bin_trust_function_creators=1` (`run_once`, on `groups['keystone'][0]`, as the shard root user, through `database_address`) -> notify `Init keystone database upgrade` on `[0]` -> notify `Finish keystone database upgrade` on `[-1]` -> `flush_handlers` -> set `log_bin_trust_function_creators=0` (`run_once`). **No** bootstrap or key distribution, no registration. Unchanged from 2024.1 | `roles/keystone/tasks/upgrade.yml:1-65`; `roles/keystone/defaults/main.yml:84` |
| **deploy-containers** | `check-containers.yml` | `roles/keystone/tasks/deploy-containers.yml` |
| **pull / stop** | `service-images-pull` / `service-stop` (all 3 containers, all hosts at once) | `roles/keystone/tasks/pull.yml`, `roles/keystone/tasks/stop.yml` |
| **precheck** | `service-precheck`; free ports `keystone_public_listen_port` (5000) and 8023, only where the containers are not running (**since 2026.2** the 5000 test is skipped when `keystone` or `keystone_api` exists); **assert `fernet_token_expiry` is an int between 0 and 604800** | `roles/keystone/tasks/precheck.yml:1-66` |
| **check** | **Since 2025.1:** `check.yml` = `service-check` (any of the three containers missing, not running or `unhealthy` fails), run by `kolla-ansible check` | `roles/keystone/tasks/check.yml:2-4`; `kolla_ansible/cli/commands.py:525-537` |
| **config** | `config.yml`. Nothing notifies, and the restart handlers have no `kolla_action != "config"` guard | `roles/keystone/handlers/main.yml:29-83` |

`bootstrap.yml` and `bootstrap_service.yml` (run on **every deploy/reconfigure**):
1. `mysql_db keystone` and `mysql_user keystone` with `keystone_database_password`, `append_privs` (`run_once`,
   `delegate_to: groups['keystone'][0]`, skipped with `use_preconfigured_databases`)
   (`roles/keystone/tasks/bootstrap.yml:1-38`). This re-asserts the DB user password on each run.
2. `kolla_container_facts get_containers keystone_fernet` -> **since 2025.1:**
   `group_by keystone_fernet_running_<True|False>`, from whether the container is **listed**, not from its `State`
   (`roles/keystone/tasks/bootstrap_service.yml:2-19`). `get_containers` lists with `containers.list()` and no
   `all=True` (`library/kolla_container_facts.py:163-179`). NOT AVAILABLE: whether the Docker and Podman clients list
   stopped containers there; the 2024.1 doubt about the Podman `State` value no longer applies.
3. Fail if no host has `keystone_fernet` running and not every keystone host is in `ansible_play_batch` ("Please run
   without --limit or --serial") (`roles/keystone/tasks/bootstrap_service.yml:23-32`).
4. **`bootstrap_keystone` container** (`KOLLA_BOOTSTRAP`). In the kolla image, `kolla_start` sources
   `kolla_extend_start`, which sees `KOLLA_BOOTSTRAP`, runs `sudo -H -u keystone keystone-manage db_sync` and exits 0
   without starting httpd (kolla `kolla/docker/base/start.sh:21-24`, `kolla/docker/keystone/keystone-api/extend_start.sh:41-46`; see
   [Kolla images §4](../../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run)).
   `EXTRA_KEYSTONE_MANAGE_ARGS` is empty by default (kolla `kolla/docker/keystone/keystone-api/extend_start.sh:21`) and
   kolla-ansible does not set it. It is `run_once` without `delegate_to` (first host of the batch) and runs **on every
   deploy/reconfigure** (`roles/keystone/tasks/bootstrap_service.yml:34-51`).
5. `bootstrap_keystone_fernet`: `keystone-manage fernet_setup`, `run_once`, `delegate_to: groups['keystone'][0]`, **only
   if no `keystone_fernet` container is listed on any play host** (`roles/keystone/tasks/bootstrap_service.yml:53-76`).

`distribute_fernet.yml` (every deploy/reconfigure):
- Wait for port 8023 on every host (`roles/keystone/tasks/distribute_fernet.yml:2-10`).
- **`<engine> exec -t keystone_fernet /usr/bin/fernet-push.sh`**, `run_once`, `delegate_to` = the first host in
  `keystone_fernet_running_True`, or `groups['keystone'][0]` when that group does not exist (`roles/keystone/tasks/distribute_fernet.yml:12-17`).

`register.yml` (every deploy/reconfigure):
- `<engine> exec keystone_api kolla_keystone_bootstrap <admin user> <admin pw> <project> admin <internal_url> <public_url> <region>`, once per region (`run_once`) (`roles/keystone/tasks/register.yml:2-14`).
- `service-ks-register` for the identity service and its endpoints (internal, public) (`roles/keystone/tasks/register.yml:16-22`;
  `roles/keystone/defaults/main.yml:242-250`). **Since 2026.1:** the `openstack.cloud` modules authenticate with
  `cloud: openstack_auth_cloud` from the toolbox `clouds.yaml` plus the password in `auth`
  (`roles/service-ks-register/tasks/main.yml:15-16`; `group_vars/all/common.yml:300-304`). **Since 2025.1:** `service-ks-register` uses the `openstack.cloud` modules
  (`catalog_service`, `endpoint`, `project`, `identity_user`, `identity_role`, `role_assignment`) with configurable
  retries (`roles/service-ks-register/tasks/main.yml:9,32,58,76,103,120`).
- `openstack.cloud.identity_role` `keystone_default_user_role` (`member`) (`roles/keystone/tasks/register.yml:24-36`), formerly `os_keystone_role`.

### 3.4 Config files (`ansible/roles/keystone/tasks/config.yml`)

**Since 2025.1:** no task notifies. The compare of `check-containers.yml` sees each file listed in the service's
`config.json` and notifies `Restart <svc> container` (section 0).

| Destination (`/etc/kolla/...`) | Source / merge order | Seen by the compare of | Lines |
|---|---|---|---|
| `<svc>/config.json` | `keystone-api.json.j2` / `keystone-ssh.json.j2` / `keystone-fernet.json.j2` / `keystone-httpd.json.j2` | the same service (command and entries) | `roles/keystone/tasks/config.yml:43-49` |
| `keystone-api/keystone.conf`, `keystone-fernet/keystone.conf` | `merge_configs`: `roles/keystone/templates/keystone.conf.j2` + `/etc/kolla/config/global.conf` + `/etc/kolla/config/keystone.conf` + `/etc/kolla/config/keystone/<svc>.conf` + `/etc/kolla/config/keystone/<host>/keystone.conf` | `keystone_api` / `keystone_fernet` | `roles/keystone/tasks/config.yml:51-67` |
| `keystone-api/keystone-startup.sh` | template. Waits up to 36 x 5 s (**3 min**) for fernet key `0`, then **`exec uwsgi /etc/keystone/keystone-api-uwsgi.ini`** (2025.1: `exec httpd/apache2`) | `keystone_api` | `roles/keystone/tasks/config.yml:69-77`; `roles/keystone/templates/keystone-startup.sh.j2:7-22` |
| `keystone-api/domains/*` | Created only if `/etc/kolla/config/keystone/domains` exists on the controller. Every file in it is **templated** (Jinja) into `/etc/kolla/keystone-api/domains/`. `keystone.conf` gains `[identity] domain_specific_drivers_enabled = true, domain_config_dir = /etc/keystone/domains`. **Since 2025.1:** a file added once `keystone.conf` already has the domain settings is seen as a change: `kolla_set_configs --check` finds the source file without its destination and exits 1 (kolla `kolla/docker/base/set_configs.py:179-183,234-256`), which the module reads as "changed" (`module_utils/kolla_docker_worker.py:171-176`), so `keystone` restarts | `keystone_api` | `roles/keystone/tasks/config.yml:31-36,79-112`; `roles/keystone/templates/keystone.conf.j2:23-27`; `roles/keystone/templates/keystone-api.json.j2:23-29` |
| `<keystone-api, keystone-fernet>/<policy file>` | First found in `/etc/kolla/config/keystone/` (`supported_policy_format_list`) | the same service | `roles/keystone/tasks/config.yml:12-29,114-123` |
| `keystone-api/keystone-api-uwsgi.ini` | **Since 2026.1.** Rendered by the shared `service-uwsgi-config` role: module `keystone.wsgi.api:application`, `keystone_api_workers` = `openstack_service_workers` = min(vCPU, 5) workers, HTTP on the api address and `keystone_listen_port`, or on `127.0.0.1` plus the socket port 5001 with federation; backend TLS only without federation (`roles/keystone/defaults/main.yml:213`, `group_vars/all/common.yml:325`). Copied to `/etc/keystone/keystone-api-uwsgi.ini` (`roles/keystone/templates/keystone-api.json.j2:31-32`). The 2025.1 file `wsgi-keystone.conf` and its overrides are no longer rendered or read | `keystone_api` | `roles/keystone/tasks/config.yml:130-150` |
| `keystone-httpd/httpd-keystone.conf` | **Since 2026.1**, federation only. `with_first_found`: `/etc/kolla/config/keystone/<host>/httpd-keystone.conf` -> `/etc/kolla/config/keystone/httpd-keystone.conf` -> template. The OIDC files go under `/etc/kolla/keystone-httpd/federation` (`roles/keystone/defaults/main.yml:265-268`) | `keystone-httpd` | `roles/keystone/tasks/config.yml:152-165`, `:125-128` |
| `keystone-api/keystone-paste.ini` | Only if `/etc/kolla/config/keystone/keystone-paste.ini` exists | `keystone_api` | `roles/keystone/tasks/config.yml:167-187` |
| (controller) cron generator | `python fernet_rotate_cron_generator.py -t <interval_s//60> -i <index in groups['keystone']> -n <len>`, `delegate_to: localhost`, per host | n/a (`changed_when: false`) | `roles/keystone/tasks/config.yml:189-204` |
| `keystone-fernet/{crontab, fernet-rotate.sh, fernet-node-sync.sh, fernet-push.sh, fernet-healthcheck.sh, id_rsa, ssh_config}` | templates (`id_rsa` = `{{ keystone_ssh_key.private_key }}`) | `keystone-fernet` | `roles/keystone/tasks/config.yml:206-223` |
| `keystone-ssh/{sshd_config, id_rsa.pub}` | templates (`id_rsa.pub` becomes `authorized_keys`) | `keystone-ssh` | `roles/keystone/tasks/config.yml:225-236` |

`keystone.conf.j2` highlights (`roles/keystone/templates/keystone.conf.j2`):
- `transport_url = rpc_transport_url` (`roles/keystone/templates/keystone.conf.j2:4`).
- `[database] connection` via `keystone_database_address`, `max_retries = -1`, plus `?ssl_ca=` with database TLS
  (`roles/keystone/templates/keystone.conf.j2:17-21`).
- `[token] provider = fernet`, `expiration`, `allow_expired_window` (`roles/keystone/templates/keystone.conf.j2:29-33`).
- `[fernet_tokens] max_active_keys = ceil((expiry + window) / rotation_interval) + 2`, which is **3** with the defaults
  (`roles/keystone/templates/keystone.conf.j2:42-45`).
- `[cache] backend = oslo_cache.memcache_pool`, `memcache_servers` = every `groups['memcached']` host
  (`roles/keystone/templates/keystone.conf.j2:47-50`).
- `[oslo_messaging_notifications]` uses `notify_transport_url` and driver `messagingv2` only when ceilometer or barbican
  topics are enabled, otherwise `noop` (`roles/keystone/templates/keystone.conf.j2:52-59`;
  `roles/keystone/defaults/main.yml:227-236`).
- `[oslo_messaging_rabbit]` renders `use_queue_manager = true`, `rabbit_quorum_queue = true` and
  `rabbit_transient_quorum_queue = true` unconditionally, plus `rabbit_stream_fanout` and `rabbit_qos_prefetch_count`
  with stream fanout (default on) (`roles/keystone/templates/keystone.conf.j2:61-76`; `group_vars/all/common.yml:298`).
  **Since 2026.1:** the prefetch value is 50 instead of 1 (`group_vars/all/common.yml:296`), so the rendered
  file changes on the first 2026.1 run.

### 3.5 Handlers (`ansible/roles/keystone/handlers/main.yml`). Order is load-bearing (comment `roles/keystone/handlers/main.yml:2-3`)

| # | Name | Logic | Lines |
|---|---|---|---|
| 1 | Init keystone database upgrade | `init_upgrade_database` container, `KOLLA_UPGRADE`, `run_once`, only when `kolla_action == upgrade` and the host is `groups['keystone'][0]` | `roles/keystone/handlers/main.yml:5-27` |
| 2 | Restart keystone-ssh container | `recreate_or_restart_container`. All notified hosts in the batch **in parallel** | `roles/keystone/handlers/main.yml:29-41` |
| 3 | Restart keystone-fernet container | same | `roles/keystone/handlers/main.yml:43-55` |
| 4 | Restart keystone-api container (since 2026.2; `keystone` before) | same: **no rolling, no wait for port or health** | `roles/keystone/handlers/main.yml:57-69` |
| 5 | Restart keystone-httpd container | **Since 2026.1.** Same; notified only where federation is on | `roles/keystone/handlers/main.yml:71-83` |
| 6 | Finish keystone database upgrade | `finish_upgrade_database`, `KOLLA_FINISH_UPGRADE`, `run_once`, `kolla_action == upgrade`. No host guard: it relies on being notified only on `groups['keystone'][-1]` (`roles/keystone/tasks/upgrade.yml:41-45`) | `roles/keystone/handlers/main.yml:85-106` |

**Since 2025.1:** the restart handlers are notified by `service-check-containers` under the names it builds from the
keys of `keystone_services` (`roles/service-check-containers/tasks/main.yml:42`), and have no
`kolla_action != "config"` guard. **Since 2026.1:** the `keystone_httpd` restart sits after the API restart and
before the database finish; the order of the other handlers is unchanged (`roles/keystone/handlers/main.yml:5-92`).

ansible-core 2.21.7 runs a `run_once` handler once and then clears it for every other host
(`lib/ansible/plugins/strategy/linear.py:218-227`).

### 3.6 Fernet key lifecycle (FACT unless marked)

The fernet templates and the cron generator are unchanged since 2024.1: between 22.2.0 and 23.0.0, as between 2025.1
and 22.2.0, the `diff` of
`roles/keystone/templates/crontab.j2`, `roles/keystone/templates/ssh_config.j2`, the other `fernet-*.j2` templates and
`roles/keystone/files/fernet_rotate_cron_generator.py` is empty, and `roles/keystone/templates/fernet-push.sh.j2` only
changed the indentation of its Jinja tags (commit 51eb7e05a), which does not change the rendered script.

- **Storage:** a per-host volume `keystone_fernet_tokens`, shared by the `keystone_api`, `keystone_fernet` and
  `keystone_ssh` containers (`roles/keystone/defaults/main.yml:44,63,196`).
- **Initial setup:** `keystone-manage fernet_setup` on `groups['keystone'][0]` only when no `keystone_fernet` container
  is *listed* anywhere in the play (`roles/keystone/tasks/bootstrap_service.yml:53-76`). The code comment admits the detection is imprecise:
  "This does not catch some cases ... Probably what we care about is the existence of Fernet key 0" (`roles/keystone/tasks/bootstrap_service.yml:11-15`). NOT
  AVAILABLE (Keystone upstream behaviour): whether `fernet_setup` is a no-op when key `0` already exists. On a
  **rebuilt `groups['keystone'][0]`** (empty volume), with every `keystone_fernet` container stopped and not listed (for
  example after `kolla-ansible stop`), a deploy runs `fernet_setup` on that node and then **pushes its key set with
  `rsync --delete` to every node** (`roles/keystone/tasks/bootstrap_service.yml:53-76`; `roles/keystone/tasks/distribute_fernet.yml:12-17`; `roles/keystone/templates/fernet-push.sh.j2:17-22`). NOT
  AVAILABLE: whether `fernet_setup` then generates brand-new keys and whether that invalidates all tokens; the code
  comment at `roles/keystone/tasks/bootstrap_service.yml:21-22` names this risk.
- **Rotation:** cron in `keystone_fernet` runs `fernet-rotate.sh` = `keystone-manage fernet_rotate` && `fernet-push.sh`
  (`roles/keystone/templates/fernet-rotate.sh.j2:6-8`). `fernet-push.sh` runs, for each other keystone host,
  `rsync -az ... --delete /etc/keystone/fernet-keys/ keystone@<host>:/etc/keystone/fernet-keys` over ssh port 8023,
  under `set -o errexit` (`roles/keystone/templates/fernet-push.sh.j2:3,17-22`). With `--check` it does the same as a dry run, which
  the container healthcheck uses (`roles/keystone/templates/fernet-push.sh.j2:6-15`).
- **Schedule:** the generator gives each host a weekly crontab (min hour * * dow) in round-robin with offset
  `interval * index` (`roles/keystone/files/fernet_rotate_cron_generator.py:39-94`; `roles/keystone/templates/crontab.j2:5-7`). It deliberately
  under-rotates across the week boundary (`roles/keystone/files/fernet_rotate_cron_generator.py:53-54,67`). Working through `generate()` for these inputs, which all take
  the day branch (offset `interval * index`, step `interval * hosts`, a job only while `time + interval <= 10080`;
  `roles/keystone/files/fernet_rotate_cron_generator.py:55-56,65-73`), gives:

  | Interval | Hosts | Result |
  |---|---|---|
  | 4320 min (default 3 days) | 3 | h0 = `Sun 00:00`, h1 = `Wed 00:00`, **h2 = no jobs**. Gaps 3 d / 4 d |
  | 4320 min | 5 | only h0 and h1 have jobs |
  | 1440 min | 3 | h0 Sun/Wed/Sat, h1 Mon/Thu, h2 Tue/Fri |

  Crons run in the container's local time. **Since 2026.2** `/etc/localtime` is no longer mounted
  (`roles/keystone/defaults/main.yml:41-44`) and `kolla_container` passes the host's zone as `TZ`
  (`ansible/module_utils/kolla_container_worker.py:726-749`); whether the image's cron daemon applies `TZ` to its
  schedule is NOT AVAILABLE, so a rotation schedule that relied on the host's local time is to be checked by the
  community ([F35](../findings.md#f35)).
- **Distribution on every deploy/reconfigure:** `fernet-push.sh` runs from the first running node
  (`roles/keystone/tasks/distribute_fernet.yml:12-17`), so that node's key set **overwrites** every other node (`--delete`).

### 3.7 Bootstrap, DB and registration: what re-runs on `reconfigure`

Re-runs every time:
- `mysql_db` and `mysql_user keystone`
- the `bootstrap_keystone` container (db_sync)
- the fernet-bootstrap check
- `fernet-push.sh`
- `kolla_keystone_bootstrap` for each region. The keystone image installs kolla
  `kolla/docker/keystone/keystone-api/keystone_bootstrap.sh` under that name (kolla `kolla/docker/keystone/keystone-api/Dockerfile.j2:35`).
  Called with seven arguments it runs in its "no ADMIN_URL modern mode" (kolla `kolla/docker/keystone/keystone-api/keystone_bootstrap.sh:19-30`) and runs
  `keystone-manage bootstrap` with the admin user, password, project, role, internal/public URLs, service name
  `keystone` and the region (kolla `kolla/docker/keystone/keystone-api/keystone_bootstrap.sh:46`). It counts eight 'already exists'/'exists'/'already has'/'skipping' patterns but
  reports unchanged only when the count is nine (kolla `kolla/docker/keystone/keystone-api/keystone_bootstrap.sh:51-63`); the script
  is identical to 2025.1's. NOT AVAILABLE (upstream `keystone-manage bootstrap` is not
  in these sources): whether the task can ever report unchanged, and whether `keystone-manage bootstrap` **resets the
  admin password to `keystone_admin_password`** if it differs.
- `service-ks-register` (identity service and endpoints)
- the `member` role

All of these are `run_once` per batch, except the cron generator, which runs on the controller once per host.

### 3.8 Dependencies

- **Explicit:** none in role metadata (no `meta/`).
- **Implicit, upstream:**
  - **MariaDB** via the VIP (`keystone_database_address`, `roles/keystone/defaults/main.yml:79`), ProxySQL by default.
  - **memcached**: `[cache]` (`roles/keystone/templates/keystone.conf.j2:47-50`). The memcached play (`site.yml:445`) runs before keystone
    (`site.yml:536`).
  - **RabbitMQ**: `transport_url` is always rendered, and notifications go out only if ceilometer or barbican is enabled
    (`roles/keystone/templates/keystone.conf.j2:4,52-59`).
  - **HAProxy VIP**: `keystone_internal_url` is the `auth_url` of the toolbox cloud `kolla-admin-internal` used for
    registration (`roles/kolla_toolbox/templates/clouds.yaml.j2:23-34`; `group_vars/all/common.yml:300-304`).
  - **kolla_toolbox** (`openstack.cloud` modules and, **since 2026.1**, its `clouds.yaml`,
    `roles/kolla_toolbox/tasks/config.yml:76-83`).
  - `passwords.yml` `keystone_ssh_key` (`etc/kolla/passwords.yml:149`).
- **Downstream:** see 3.10.

### 3.9 Operationally notable behaviour, risks and oddities

1. **Reconfigure with a config change** restarts `keystone_ssh`, then `keystone_fernet`, then `keystone`, then
   `keystone_httpd` with federation, each **on all keystone hosts simultaneously** (`roles/keystone/handlers/main.yml:29-83`), only for the containers the compare reported changed. The
   result is a brief **Keystone-wide API outage** when `keystone` itself changed. Nothing waits for the API to return
   before `register.yml` runs (which uses `run_once` plus `until`/retries inside `service-ks-register`,
   `roles/service-ks-register/tasks/main.yml:24-26`). The containers have a healthcheck (`roles/keystone/defaults/main.yml:131-146`),
   and HAProxy checks `GET /healthcheck` on the backends (`roles/keystone/defaults/main.yml:22-23,34-35`), but the
   handlers do not wait for either. NOT AVAILABLE:
   whether other services keep validating cached tokens via memcached during the restart. **Since 2025.1:** a
   rolling `reconfigure` is no longer possible, since `kolla_serial` is forced to 0 ([F19](../findings.md#f19)); only a
   `deploy -e kolla_serial=N -t keystone` still restarts batch by batch. On the first 2026.1 run the same all-at-once
   restart follows from the new image, the `keystone` start command (uWSGI), the volume list without `/etc/timezone`
   and the changed `keystone.conf` (prefetch, `roles/keystone/templates/keystone.conf.j2:61-76`), unless the upgrade
   already recreated the containers.
2. **What restarts keystone indirectly.** `keystone.conf` embeds every memcached host and every rabbitmq host
   (`roles/keystone/templates/keystone.conf.j2:4,50,53`), and the fernet crontab and `fernet-push.sh` embed the keystone host list and index.
   Adding or removing a memcached, rabbitmq or keystone node therefore restarts keystone, and keystone-fernet as well
   for keystone node changes.
3. **Fernet push has no partial-failure handling.** `set -o errexit` stops at the first unreachable peer, so later peers
   are not updated either (`roles/keystone/templates/fernet-push.sh.j2:3,17-22`). The next scheduled rotation runs on another node (round-robin,
   3.6), which may be one of the peers left with the *stale* set. That node runs `fernet_rotate` and then
   `fernet-push.sh`, whose `rsync --delete` overwrites the key set of each peer it reaches, stopping at the first
   failure (`roles/keystone/templates/fernet-rotate.sh.j2:6-8`, `roles/keystone/templates/fernet-push.sh.j2:3,17-22`). The reconfigure-time push from
   "first running node" works the same way. The `keystone_fernet` healthcheck (`fernet-push.sh --check`) reports such a
   failure as unhealthy (`roles/keystone/templates/fernet-healthcheck.sh.j2:6`), which `kolla-ansible check` now turns into a failure
   (3.3). NOT AVAILABLE (Keystone key handling): whether this removes the key that signed live tokens and so causes
   mass 401s.
4. **Bug in the cron generator hour calculation (still present).** In the day branch, `hour = time % HOUR_SPAN` is
   computed where `(time % DAY_SPAN) // HOUR_SPAN` was intended (`roles/keystone/files/fernet_rotate_cron_generator.py:68-70`). It is
   harmless when the interval is a whole number of days (the default). Otherwise it can **over-rotate**: with interval
   3600 min (60 h), h1 gets `day 2 00:00` instead of `day 2 12:00` after h0's `day 0 00:00`, a **48 h gap with a 60 h
   interval**. NOT AVAILABLE (Keystone key handling): whether, with `max_active_keys=3`, a key can then be deleted
   before the allow-expired window of tokens it signed has elapsed.
5. **The precheck validates the wrong variable (still present).** It asserts `fernet_token_expiry <= 604800`
   (`roles/keystone/tasks/precheck.yml:49-66`). The generator, however, is fed `fernet_key_rotation_interval` (= expiry + 2 d by default,
   `roles/keystone/tasks/config.yml:189-197`) and fails above 10080 min (`roles/keystone/files/fernet_rotate_cron_generator.py:59-62`). The generator exits 0 with
   `{"failed": true}` (`roles/keystone/files/fernet_rotate_cron_generator.py:31-36,116-117`), so the `command` task succeeds and **`set_fact cron_jobs` then errors on a
   missing key** outside check mode (`roles/keystone/tasks/config.yml:201-204`). Any `fernet_token_expiry` above 5 days with the default
   window passes precheck but breaks deploy.
6. **Under-rotation by design.** With 3 or more hosts and the 3-day default, only 2 hosts ever rotate. Rotations happen
   at a fixed local 00:00 on Sunday and Wednesday.
7. **Shared SSH key.** Every node gets the same `keystone_ssh_key`, and `ssh_config` sets `StrictHostKeyChecking no`,
   `UserKnownHostsFile /dev/null` (`roles/keystone/templates/ssh_config.j2:1-4`). NOT AVAILABLE: whether anyone holding the private key
   and reaching port 8023 on the API network can overwrite fernet keys as `fernet-push.sh` does
   (`roles/keystone/templates/fernet-push.sh.j2:20`), and whether that allows token forgery.
8. **Domain config cleanup.** Removing a file from `/etc/kolla/config/keystone/domains` is never propagated: no task
   deletes stale files in `/etc/kolla/keystone/domains/`. Under `COPY_ALWAYS` the stale file is copied back into the
   container at every start: `domains` is a directory entry (`roles/keystone/templates/keystone-api.json.j2:23-29`), so
   `kolla_set_configs` deletes `/etc/keystone/domains` and re-copies the whole host directory (kolla
   `kolla/docker/base/set_configs.py:150-172,644-652`; see
   [Kolla images §2.3](../../concepts/kolla-images.md#23-kolla_set_configs-copy-and-permissions)). NOT AVAILABLE
   (Keystone semantics): whether Keystone keeps loading the stale file as a domain config. The task also re-uses the
   variable name `register: keystone_domains` (`roles/keystone/tasks/config.yml:97,108`), which is an oddity.
9. **Upgrade.** All keystone APIs restart at once between `Init` (expand/migrate) and `Finish` (contract): `upgrade`
   can no longer be batched (section 0). The 2024.1 oddity of `log_bin_trust_function_creators` being reset at the end
   of every batch (`roles/keystone/tasks/upgrade.yml:50-65`) therefore no longer occurs through the CLI. NOT AVAILABLE: whether a cloud still
   has the admin endpoint that 2023.1 removed.
10. **Reconfigure re-asserts identity state.** It re-applies the admin credentials and endpoints, and the DB user
    password, from `passwords.yml` and globals. NOT AVAILABLE (`keystone-manage bootstrap` semantics): whether
    out-of-band changes are silently reverted.
11. **Oddity: queue-manager `processname` (still present, now always relevant).** `keystone.conf.j2` writes
    `processname` only when `service_name == 'keystone-api'` (`roles/keystone/templates/keystone.conf.j2:63-65`), but the template is rendered
    with `service_name` = `keystone` or `keystone-fernet` (`roles/keystone/tasks/config.yml:53`), so that line is never written, while
    `use_queue_manager = true` is always set (`roles/keystone/templates/keystone.conf.j2:62`). NOT AVAILABLE: what oslo.messaging's queue manager does
    without it.

### 3.10 Runtime dependency of other services on Keystone (grep across `ansible/roles/*/templates`)

| Measure | Count | Pattern |
|---|---|---|
| Roles with `www_authenticate_uri` (keystonemiddleware `[keystone_authtoken]`) | **22** | `www_authenticate_uri = {{ keystone_public_url }}` (22 lines, for example `roles/nova/templates/nova.conf.j2:114`); the same 22 roles have a `[keystone_authtoken]` section |
| Roles with `auth_url` | **26** | `auth_url = {{ keystone_internal_url }}` (59 lines in 24 roles), `auth_url: {{ keystone_internal_url }}` (4 lines in 2 roles), `auth_url: {{ keystone_public_url }}` (2 lines in 1 role). **Since 2026.1:** no template uses `openstack_auth.auth_url` any more, and `kolla_toolbox` renders `auth_url` in its `clouds.yaml` (`roles/kolla_toolbox/templates/clouds.yaml.j2:4,15,25,37,48`) |
| Roles with `memcache_servers` / `memcached_servers` | **23** | (25 `memcached_servers =` lines + 5 `memcache_servers =`) |
| Roles with `memcache_secret_key` | **21** | Token cache in memcached with `memcache_security_strategy = {{ memcache_security_strategy }}`, default `ENCRYPT` (for example `roles/nova/templates/nova.conf.j2:112-127`; `group_vars/all/memcached.yml:10`) |
| Roles that call `service-ks-register` | **27** (keystone included) | During their deploy/reconfigure they create services, endpoints, users, roles and grants through the toolbox cloud `kolla-admin-internal`, i.e. **`keystone_internal_url` on the internal VIP:5000** with `openstack_interface: internal`, `run_once`, with retries (`roles/service-ks-register/tasks/main.yml:9-26`; `roles/kolla_toolbox/templates/clouds.yaml.j2:23-34`; `group_vars/all/common.yml:300-304,330`) |

Every count is a recursive grep of the 22.2.0 templates (tasks for `service-ks-register`). Compared with 2025.1 (23, 29,
25, 22 and 30 roles), the drop comes from the roles removed in 2026.1: `zun` for `www_authenticate_uri`; `kuryr`, `venus`,
`zun` and `common` for `auth_url` (with `kolla_toolbox` added); `venus` and `zun` for memcached (`zun` for `memcache_secret_key`); `kuryr`, `venus` and
`zun` for `service-ks-register`.

Implications:
- FACT: the `[keystone_authtoken]` sections of 22 roles point keystonemiddleware at Keystone, and 21 roles keep its
  token cache in memcached. NOT AVAILABLE: whether those API services fail to authenticate requests while Keystone or
  memcached is unavailable.
- Keystone, via the internal endpoint, is a **hard deploy-time dependency** for the `deploy`/`reconfigure` of 27 roles.
- Every service's `memcached_servers` and `transport_url` embed the full memcached and rabbitmq host lists, so changes
  to those groups fan out as restarts across the whole control plane.
- **Since 2025.1:** `www_authenticate_uri` names the public Keystone URL; a 2025.1 cloud already renders it, so this
  does not change on the first 2026.1 run.

## Related

- [verification and errata for all sheets](index.md#verification-and-errata)
- [service index](../../components/index.md)
- [findings F16, F17 and F19](../findings.md#f16)
- [everything marked NOT AVAILABLE](../../troubleshooting/what-is-not-known.md)
