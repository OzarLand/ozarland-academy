---
title: Fact sheet B
description: "Fact sheet for MariaDB, RabbitMQ and Keystone: Galera bootstrap, recovery, backup and rolling restart, RabbitMQ, Keystone fernet keys."
tags: [mariadb, rabbitmq, keystone, mariadb-backup, mariadb-recovery, handlers]
---

# Fact sheet B

Source: `kolla-ansible` at tag `xena-eol` (commit `1eb757f`), the kolla image repository at tag `xena-eol` and
ansible-core 2.11.12. Kolla-Ansible paths are relative to `ansible/` unless they start with `tools/` or `etc/`.
Labels: **FACT** = read directly from source code (cited): kolla-ansible, the kolla image repository (cited as kolla
`docker/...`) or Ansible (cited as ansible-core 2.11.12 `lib/ansible/...`). **NOT AVAILABLE** = these sources do not
establish it, often because it depends on upstream MariaDB, RabbitMQ, Keystone, HAProxy or Docker behaviour that is not
in them.

The supported Ansible range is ansible-base 2.10 to ansible-core 2.11 (`roles/prechecks/vars/main.yml:4-5`,
`tools/kolla-ansible:58-59`). Statements about handler, serial and include semantics cite the ansible-core 2.11.12
source.

**What changed since Ussuri, in one paragraph (FACT):** MariaDB and RabbitMQ are still applied by ordinary plays of
`site.yml` (`site.yml:409-417,474-513`); the separate `mariadb.yml` and `rabbitmq.yml` playbooks with `serial: "33%"`
restart plays only arrive in 2023.1. The MariaDB restart handlers include `restart_services.yml` in four waves, by the
host's position in its group modulo 4 (`roles/mariadb/handlers/main.yml:51-78`); the RabbitMQ handlers restart the first
host, then the others one at a time (`roles/rabbitmq/handlers/main.yml:6-26`). RabbitMQ has no drain step, and
`upgrade` still stops the whole RabbitMQ cluster when the image changed (`roles/rabbitmq/tasks/upgrade.yml:28-46`).
MariaDB has shard groups but no ProxySQL (`mariadb_loadbalancer: "haproxy"`, `group_vars/all.yml:391`), no container
healthcheck, and the clustercheck container runs xinetd on every distribution (no socat variant in Xena); `wsrep-notify.sh` is
gone, and `mysql_upgrade` runs at the end of `upgrade.yml` (`roles/mariadb/tasks/upgrade.yml:4-26`). Keystone still has
the admin port 35357 and registers an admin endpoint on every deploy (`roles/keystone/defaults/main.yml:187-190`);
`keystone_token_provider` defaults to `fernet` (`group_vars/all.yml:884`), and a Keystone sanity check exists, off by
default (`roles/keystone/tasks/check.yml:2-12`). No role has a `meta/main.yml`
dependency on `common` (sections below).

---

## 0. Shared context that applies to all three roles

| Topic | Fact | Evidence |
|---|---|---|
| Action dispatch | `tasks/main.yml` = `include_tasks: "{{ kolla_action }}.yml"`. mariadb first puts every `mariadb` host into its shard group (`mariadb_shard_<id>` via `add_host`, shard 0 by default); rabbitmq adds `when: inventory_hostname in groups[role_rabbitmq_groups]` | `roles/mariadb/tasks/main.yml:2-9`, `group_vars/all.yml:386-390`, `roles/keystone/tasks/main.yml:2`, `roles/rabbitmq/tasks/main.yml:2-3` |
| `common` dependency | None. The three roles have no `meta/` directory. `common` is its own play, tagged `common` (`site.yml:91-102`), so it runs only in an untagged run or with `-t common` | `ls roles/{mariadb,rabbitmq,keystone}` (no `meta`) |
| `common_run` guard | Gone: no `common_run` anywhere in `ansible/`. The `mariadb_recovery` and `mariadb_backup` commands run playbooks that contain only the mariadb role (`mariadb_recovery.yml:1-9`, `mariadb_backup.yml:1-7`), so `common` does not run. The CLI passes `kolla_action=deploy` for recovery and `kolla_action=backup -e mariadb_backup_type=...` for backup | `tools/kolla-ansible:391-400` |
| Serial | `kolla_serial` is passed only for `upgrade` and `reconfigure`, from `ANSIBLE_SERIAL` (default 0 = all hosts). The comment says "Serial is not recommended and disabled by default". The mariadb, rabbitmq and keystone plays of `site.yml` do not set `serial` at all, so `ANSIBLE_SERIAL` does not batch them; the rolling behaviour of MariaDB and RabbitMQ comes from their handlers | `tools/kolla-ansible:246-248,462,471`; `site.yml:409-417,474-513` |
| Config strategy | `config_strategy: "COPY_ALWAYS"`, so `recreate_or_restart_container` restarts the container when its parameters are unchanged, and recreates it when they differ | `group_vars/all.yml:43`; `ansible/library/kolla_docker.py:889-911` |
| Graceful stop | Effective stop timeout is **60 s** (`docker_graceful_timeout`). `kolla_docker`'s `graceful_timeout` argument has no default in Xena, so the value from `docker_common_options` is used (`library/kolla_docker.py:1167,1214-1245`; `group_vars/all.yml:145,157`). Xena has no systemd units for containers: `stop_container` calls the Docker API `stop` with that timeout (`ansible/library/kolla_docker.py:1044-1057`), and the containers carry Docker's own restart policy `unless-stopped` (`group_vars/all.yml:122,155`; `ansible/library/kolla_docker.py:826-836`). The Ussuri erratum (10 s) in [Per-role fact sheets](index.md) does not apply to Xena. Docker's own stop behaviour (which signal, when it kills) is NOT AVAILABLE from these sources. For MariaDB the image runs `dumb-init` without `--single-child` (kolla `docker/mariadb/mariadb-server/Dockerfile.j2:64-75`). The image's comment says that mysqld_safe ignores SIGTERM and that, without `--single-child`, TERM is sent to all subprocesses, including mysqld (kolla `Dockerfile.j2:66-70`). NOT AVAILABLE: the dumb-init and mysqld_safe behaviour itself, and so whether mysqld shuts down cleanly within the 60 s | `group_vars/all.yml:145,157`; `library/kolla_docker.py:1167,1223` |
| Bootstrap containers | `kolla_docker` defaults `remove_on_exit: True`, so `detach: False` bootstrap/upgrade containers are stopped and removed after they exit. They use `restart_policy: no`. Containers started with a `BOOTSTRAP` label are later recreated because `compare_labels` sees a difference | `library/kolla_docker.py:1168`; `ansible/library/kolla_docker.py:913-953`; `ansible/library/kolla_docker.py:466-478` |
| `compare_environment` | Checks only that the *desired* env keys exist with equal values. Extra env vars on the running container (for example `BOOTSTRAP_ARGS`) are not detected; labels are what force the recreate | `ansible/library/kolla_docker.py:524-535` |
| Handler order | Ansible runs handlers in the order they are **defined in `handlers/main.yml`**, not in notify order: at a flush the strategy walks the play's handler list and runs each handler that has notified hosts. Each handler is queued on every notified host before the results are awaited. A handler that is an `include_tasks` with a loop yields one included file per distinct item, and each included file runs to its end, for its own hosts, before the next one starts. This matters for the keystone handlers and for the MariaDB restart waves | ansible-core 2.11.12 `lib/ansible/plugins/strategy/__init__.py:978-993,1025-1041,1043-1072`, `lib/ansible/playbook/included_file.py:52-57` |
| Loadbalancer config | The loadbalancer play (`site.yml:104-352`; hosts `loadbalancer` + `&enable_loadbalancer_True`, `serial: kolla_serial`) runs `include_role ... tasks_from: loadbalancer` for each service, only when `enable_haproxy` and `kolla_action in ['deploy','reconfigure','upgrade','config']` | `site.yml:104-109,350-352` |

Play order in `site.yml` (relevant subset): loadbalancer `site.yml:104` -> **mariadb** (`site.yml:409`) -> memcached
(`site.yml:419`) -> **rabbitmq and outward rabbitmq** (`site.yml:474,495`) -> **keystone** (`site.yml:537`) ->
everything else (glance `site.yml:620` onward). Keystone therefore runs after its DB, cache and MQ dependencies, and
before every service that registers with Keystone.

---

## 1. MariaDB (`ansible/roles/mariadb`)

### 1.1 Plays, hosts, tags, serial

| Play | Lines | Hosts | Tags | Serial | Notes |
|---|---|---|---|---|---|
| `Apply role loadbalancer` -> `include_role mariadb tasks_from: loadbalancer` | `site.yml:229-233` | `loadbalancer` + `&enable_loadbalancer_True` (`:104-109`) | `mariadb` | loadbalancer play has `serial: kolla_serial` (`:109`) | `when: enable_mariadb or enable_external_mariadb_load_balancer`. Only imports `haproxy-config` (`roles/mariadb/tasks/loadbalancer.yml:2-7`); the monitor user `haproxy` is created by `register.yml` (`roles/mariadb/tasks/register.yml:18-32`) |
| `Apply role mariadb` | `site.yml:409-417` | `mariadb` + `&enable_mariadb_True` | `mariadb` | **none** | `gather_facts: false` (facts come from `gather-facts.yml`, `site.yml:2`). The whole role runs in this play: config, containers, bootstrap, the restart handlers (flushed in `deploy.yml:8-9`), then `register.yml` and `check.yml`. There is no `mariadb.yml` playbook and no restart play in Xena |
| `Recover mariadb` | `mariadb_recovery.yml:1-9` | `mariadb` (no `enable_` intersection) | `mariadb` | none | play var `mariadb_recover: true`; role `when: enable_mariadb`. Uses implicit `gather_facts` (default on, ansible-core 2.11.12 `lib/ansible/executor/play_iterator.py:282-289`). CLI passes `kolla_action=deploy` (`tools/kolla-ansible:391-395`). The restart handlers find no `_port_alive_*` groups and restart nothing |
| `Backup MariaDB` | `mariadb_backup.yml:1-7` | `mariadb` | `mariadb` | none | role `when: enable_mariabackup`. CLI passes `kolla_action=backup` and `mariadb_backup_type=full/incremental` (`tools/kolla-ansible:396-400`) |

**What the absence of `kolla_serial` means (FACT plus reasoning):**
- The mariadb play has no `serial`, so `ANSIBLE_SERIAL`/`kolla_serial` does not batch MariaDB on `reconfigure` and
  `upgrade` (`site.yml:409-417`; the CLI only passes it, `tools/kolla-ansible:462,471`).
- This is required by the design. `lookup_cluster.yml` uses `group_by` and the `mariadb_shard_<id>_*` groups across the
  whole cluster in one pass (port liveness, WSREP state, volume existence) to decide bootstrap, fail-fast and which
  hosts are restarted or started (`roles/mariadb/tasks/lookup_cluster.yml:2-80`). Under serial these groups would only
  describe the current batch.
- Rolling behaviour comes from the **handlers**, which restart the nodes in four waves (see 1.5).
- `--limit` still narrows the play: Ansible applies the limit when it resolves a play's hosts (ansible-core 2.11.12
  `lib/ansible/executor/playbook_executor.py:277`, `lib/ansible/inventory/manager.py:397-400`), and a `group_by` group
  only receives the hosts that ran the task (`lib/ansible/plugins/action/group_by.py:48`). Group-derived decisions then
  only see the limited hosts (for example `mariadb_cluster_exists` is computed from
  `groups[mariadb_shard_group + '_had_volume_True']` among play hosts). The "existing but stopped" check uses the full
  shard length `groups[mariadb_shard_group] | length > 1`, filled by `add_host` from `groups['mariadb']`
  (`tasks/main.yml:2-7`, `lookup_cluster.yml:35-42`). FACT from these lines: `--limit` to a single new node on an
  existing cluster makes that node treat the cluster as new (`mariadb_cluster_exists=false`, `lookup_cluster.yml:10-17`),
  so its `Start MariaDB on new nodes` handler waits for WSREP Synced with only a 60 s budget
  (`restart_services.yml:28-46`).

### 1.2 `mariadb_services` (`ansible/roles/mariadb/defaults/main.yml:2-41`)

In Xena the dict spans `roles/mariadb/defaults/main.yml:2-47` (the heading keeps its earlier range so that links stay
stable).

| Key | container_name | group | enabled | Notable |
|---|---|---|---|---|
| `mariadb` | `mariadb` | `{{ mariadb_shard_group }}` (`mariadb_shard_0` by default) | `true` | Volumes: `/etc/kolla/mariadb`, named volume `mariadb:/var/lib/mysql`, hard-coded (there is no `mariadb_datadir_volume` variable in Xena), and `kolla_logs` (`defaults/main.yml:77-82`). No `environment` and **no container healthcheck** in Xena (`defaults/main.yml:3-35`). HAProxy `mariadb` (internal, enabled unless external LB): `mode tcp`, client/server timeouts 3600 s, `option httpchk` when clustercheck is enabled, otherwise no check option (`:10-23`). `custom_member_list` = `internal_haproxy_members`, built from the hosts of the default shard, where **only the first host is active and every other host is `backup`**: `{% if not loop.first %} backup{% endif %}`, `check port 4569` (3306 without clustercheck) `inter 2000 rise 2 fall 5` (`defaults/main.yml:58`; `group_vars/all.yml:387`). HAProxy `mariadb_external_lb` uses inventory hostnames as addresses (`defaults/main.yml:24-35,59`). There is no ProxySQL: `mariadb_loadbalancer` is the constant `"haproxy"` (`group_vars/all.yml:391`) |
| `mariadb-clustercheck` | `mariadb_clustercheck` | `{{ mariadb_shard_group }}` | `enable_mariadb_clustercheck` (defaults to `enable_haproxy`, `defaults/main.yml:119`) | Environment `MYSQL_USERNAME` (monitor user `haproxy`, `group_vars/all.yml:385`), `MYSQL_PASSWORD` empty, `MYSQL_HOST`, `AVAILABLE_WHEN_DONOR=1` (`defaults/main.yml:43-47`). On every distribution it runs `xinetd` with the `clustercheck` service file rendered by `config.yml`, which runs `clustercheck` as `mysql` per connection on `mariadb_clustercheck_port` 4569 (`templates/mariadb-clustercheck.json.j2:2-10`, `tasks/config.yml:85-98`, `templates/xinetd-clustercheck.j2:9-12`); Xena has no `socat` variant |

Other defaults: `database_max_timeout: 120` (`:53`); `mariadb_service: "{{ mariadb_services['mariadb'] }}"` is used by
the recovery and WSREP checks (`:95`); recovery temp file `/tmp/kolla_mariadb_recover_inventory_name_<shard>` (`:96`);
`mariadb_backup_host: "{{ groups[mariadb_shard_group][0] }}"` (`:110`); backup user `backup` (haproxy mode), schema
`PERCONA_SCHEMA` (`:111-112`); the backup image is `mariabackup_image_full`, the `mariadb-server` image at the
`mariadb_tag` (`:106-108`). Ports: 3306, wsrep 4567, IST 4568, SST 4444, clustercheck 4569
(`group_vars/all.yml:380-384`). `enable_mariabackup: "no"` (`group_vars/all.yml:674`).

### 1.3 Task flow per `kolla_action`

| Action | Task files (in order) | Key behaviour |
|---|---|---|
| **deploy** | role play: `deploy.yml`: `config.yml` -> `check-containers.yml` -> `bootstrap.yml` (= `lookup_cluster.yml` -> `bootstrap_cluster.yml` [only if no cluster and host is `groups[mariadb_shard_group][0]`] -> `recover_cluster.yml` [only if `mariadb_recover`]) -> **`meta: flush_handlers`** (the bootstrap and the restart waves run here, 1.5) -> `register.yml` -> `check.yml`, all in the one role play | `roles/mariadb/tasks/deploy.yml:2-13`, `bootstrap.yml:1-10` |
| **reconfigure** | `import_tasks: deploy.yml` (identical to deploy) | `tasks/reconfigure.yml:2` |
| **upgrade** | `upgrade.yml`: `import_tasks: deploy.yml` (so the restart waves, `register.yml` and `check.yml`), then **"Run upgrade in MariaDB container"** (`upgrade_mariadb`, `KOLLA_UPGRADE`, `DB_HOST=api_interface_address`, `detach: False`, `no_log`) on **every** mariadb host at once, with no `run_once` and no image-changed condition | `tasks/upgrade.yml:2-26` |
| **deploy-containers** | `check-containers.yml` -> `lookup_cluster.yml` (prerequisite for the handlers; comment `# handlers prerequisite`). The handlers run at the end of the play. No `register.yml` and no `check.yml` | `tasks/deploy-containers.yml:1-5` |
| **pull** | `service-images-pull` (pulls `mariadb` and `mariadb-clustercheck` if enabled) | `tasks/pull.yml`, `roles/service-images-pull/tasks/main.yml:1-16` |
| **stop** | `service-stop`: `stop_container` for each enabled, mapped service **on all hosts at once**, unless the name is in `skip_stop_containers` | `tasks/stop.yml`, `roles/service-stop/tasks/main.yml:1-12` |
| **precheck** | `service-precheck` (inventory group exists) plus free-port checks for 3306/4567/4568/4444, only if no `mariadb` container is running | `roles/mariadb/tasks/precheck.yml:1-54` |
| **check** | `kolla-ansible check` runs `check.yml` (`kolla_action=check`, `tools/kolla-ansible:387-390`); it also runs at the end of `deploy.yml` and at the end of recovery: from **every host of the default shard**, `docker exec mariadb mysql -h <VIP> -P 3306 -u <shard root user> -p<database_password> -e 'show databases;'`, 6 retries x 10 s | `roles/mariadb/tasks/check.yml:1-16`; `recover_cluster.yml:228` |
| **config** (genconfig) | `config.yml` (handlers guarded by `kolla_action != "config"`) | `handlers/main.yml:57,72,100` |
| **backup** | `backup.yml`: one-shot `mariabackup` container (`detach: False`, `remove_on_exit: True`, `restart_policy: no`) on `mariadb_backup_host` only (and only if `mariadb_backup_possible`), using `mariabackup_image_full` (the `mariadb-server` image at `mariadb_tag`, not the image of the running container), mounting `mariadb:/var/lib/mysql` and `mariadb_backup:/backup` and running `kolla_set_configs && /usr/local/bin/kolla_mariadb_backup.sh` with `BACKUP_TYPE` | `roles/mariadb/tasks/backup.yml:2-23`; `defaults/main.yml:106-108,114` |
| **recovery** (`mariadb_recovery`) | `kolla_action=deploy` with `mariadb_recover=true`, so `deploy.yml` runs and `bootstrap.yml` includes `recover_cluster.yml`. The port and WSREP block of `lookup_cluster.yml` is **skipped** (`when: not mariadb_recover`). `recover_cluster.yml` ends with `check.yml`; then, back in `deploy.yml`, the handlers are flushed and `register.yml` and `check.yml` run as in a deploy | `lookup_cluster.yml:80`, `bootstrap.yml:9-10`, `recover_cluster.yml:228`; `deploy.yml:8-13`; `mariadb_recovery.yml:1-9` |

#### `lookup_cluster.yml` (runs on deploy, reconfigure, upgrade and deploy-containers)

1. `create_volume mariadb`. If the volume already existed (not changed), the host joins group
   `mariadb_shard_<id>_had_volume_True` (`:2-13`).
2. `mariadb_cluster_exists = groups[mariadb_shard_group + '_had_volume_True'] is defined` (`:15-17`).
3. Unless recovering: `wait_for` port 3306 with `search_regex: MariaDB`, `timeout: 10`, `ignore_errors`, then
   `group_by mariadb_shard_<id>_port_alive_{True,False}` (`:19-33`).
4. **Fail fast** with "MariaDB cluster exists but is stopped. Please start it using kolla-ansible mariadb_recovery" if
   the shard has more than one node, the cluster exists and no node is alive (`:35-42`).
5. On alive nodes, `SHOW STATUS LIKE "wsrep_local_state_comment"`, then
   `group_by mariadb_shard_<id>_sync_status_<state>` (`:44-70`).
6. **Fail fast** with "MariaDB cluster is not synced" unless *every* alive node is `Synced` (`:72-78`). So a reconfigure
   refuses to run while any node is Donor or Joining.

#### First bootstrap (`bootstrap_cluster.yml`)

- On `groups[mariadb_shard_group][0]` only, when no host had a volume: run `bootstrap_mariadb` (`KOLLA_BOOTSTRAP`,
  `DB_ROOT_PASSWORD`, `DB_MAX_TIMEOUT`), `detach: False`, notify **`Bootstrap MariaDB cluster`**, and
  `set_fact bootstrap_host` (`roles/mariadb/tasks/bootstrap_cluster.yml:1-27`).

#### Recovery (`recover_cluster.yml`), in order

1. Fail if no cluster volume exists ("MariaDB cluster was not found. Is your inventory correct?") (`:2-5`).
2. Delete every `/tmp/kolla_mariadb_recover_inventory_name_*` file on the **controller** (`delegate_to: localhost`,
   `run_once`, `with_fileglob`) (`:7-15`).
3. The following block is skipped if `mariadb_recover_inventory_name` is supplied with `-e`, which lets the operator
   force the bootstrap host (`:91-92`):
   - **Stop the `mariadb` container on every host** (`:18-23`). This happens even if some nodes are healthy, so running
     recovery on a partially-up cluster causes a full DB outage.
   - Run `mariadb_wsrep_recovery` with `BOOTSTRAP_ARGS=--wsrep-recover`, `detach: false` (`:27-41`).
   - Copy `<docker_runtime_directory or /var/lib/docker>/volumes/kolla_logs/_data/mariadb/mariadb.log` to
     `/tmp/mariadb_tmp.log` on the host, then take the seqno of the last `Recovered position` line in the whole file
     with `awk` (`:43-52`), and delete the copy (`:54-60`). `seqno = stdout_lines[0]` (`:62-65`). NOT AVAILABLE: whether
     an empty parse makes that host fail and so drops it from the play.
   - Each host compares its seqno against every other host of its shard, using a bash regex guard. A host with **no
     larger peer** writes its own name to the controller temp file of its shard (`:67-86`). On a tie, every tied host
     writes and the last writer wins (harmless when the seqnos are equal).
   - Every host reads the chosen name with `lookup('file', ...)` (`:88-90`).
4. `bootstrap_host = mariadb_recover_inventory_name` (`:94-96`). On that host,
   `lineinfile grastate.dat safe_to_bootstrap: 1`, editing the Docker volume path on the host directly (`:98-108`).
5. On the bootstrap host: start a `mariadb` container with `BOOTSTRAP_ARGS: --wsrep-new-cluster`, label `BOOTSTRAP` and
   `restart_policy: no` -> wait for the port -> `SET GLOBAL wsrep_provider_options='pc.bootstrap=yes'` -> wait for
   `wsrep_evs_state` to report `OPERATIONAL` (10 x 6 s) (`:110-166`).
6. **"Restart slave MariaDB container(s)"**: `start_container` loops over `with_dict: mariadb_services` on all other
   hosts **at once**, then waits only for the **port**, not for WSREP Synced (`:168-196`).
7. **"Restart master MariaDB container(s)"**: `recreate_or_restart_container` on the bootstrap host (drops the bootstrap
   args and label), then waits for the port (`:198-226`). Finally `check.yml` (`:228`).
8. Handlers notified earlier by config/check-containers do nothing for `restart mariadb`: they need the `_port_alive_*`
   groups, which recovery never creates (`handlers/main.yml:54-56,69-71`), so the flush in `deploy.yml:8-9` restarts nothing
   through them. Handler 7 (`restart mariadb-clustercheck`) still runs on the hosts it was notified on
   (`handlers/main.yml:84-100`).

### 1.4 Config files generated (`ansible/roles/mariadb/tasks/config.yml`)

| Destination (`/etc/kolla/...`) | Source / merge order | Notifies | Lines |
|---|---|---|---|
| `mariadb/`, `mariadb-clustercheck/` dirs | (directory), only for enabled services | none | `:2-13` |
| `mariabackup/` dir | only if `enable_mariabackup` and the host is `mariadb_backup_host` | none | `:15-25` |
| `mariabackup/my.cnf` | `merge_configs`: `templates/backup.my.cnf.j2` + `/etc/kolla/config/backup.my.cnf` + `/etc/kolla/config/mariadb/<host>/backup.my.cnf`. The template contains backup user/password and `host={{ database_address }}` (**VIP**) | **none** | `:27-40`; `templates/backup.my.cnf.j2:1-6` |
| `<svc>/config.json` (both services) | `templates/{mariadb,mariadb-clustercheck}.json.j2`. `mariadb.json.j2` recursively chowns `/var/log/kolla/mariadb` and `/var/lib/mysql` on every `COPY_ALWAYS` start, the bootstrap, upgrade and `--wsrep-recover` one-shots included (`templates/mariadb.json.j2:12-23`; [Kolla images §5.4](../../concepts/kolla-images.md#54-mariadb-what-the-image-does-not-do)) | `restart <svc>` (`restart mariadb` / `restart mariadb-clustercheck`) | `:42-53` |
| `mariabackup/config.json` | `templates/mariabackup.json.j2` | none | `:55-65` |
| `mariadb/galera.cnf` | `merge_configs`: `templates/galera.cnf.j2` + `/etc/kolla/config/galera.cnf` + `/etc/kolla/config/mariadb/<host>/galera.cnf` | `restart mariadb` | `:67-83` |
| `mariadb-clustercheck/clustercheck` (xinetd service file) | `templates/xinetd-clustercheck.j2`, on every host with the clustercheck service | `restart mariadb-clustercheck` | `:85-98` |

`wsrep-notify.sh` is no longer generated: the role has no such template in Xena (`roles/mariadb/templates/`). The
xinetd clustercheck file of Ussuri still exists, on every clustercheck host.

Notable `galera.cnf.j2` contents:
- `wsrep_cluster_address=gcomm://` lists **all** hosts of the shard group when there are two or more, and is empty on a
  single node (`:29`). Adding or removing a DB node therefore changes galera.cnf on every node of the shard, which
  triggers a restart of the whole shard, wave by wave.
- `innodb_buffer_pool_size` is 40 % of `ansible_facts.memtotal_mb`, capped at 8192M (`:50-55`). The file depends on
  facts, so a RAM change causes a restart.
- `wsrep_sst_method=mariabackup` and `wsrep_sst_auth={{ database_user }}:{{ database_password }}` (root credentials)
  (`:2,40-41`); `max_connections=10000` (`:45`). There is no `wsrep_notify_cmd` any more: the Ussuri mechanism that
  renamed the `haproxy` user while a node was not Synced is gone, and HAProxy's view of a node comes only from the
  clustercheck HTTP check (or a plain TCP check without clustercheck, `defaults/main.yml:22,58`).

### 1.5 Handlers (`ansible/roles/mariadb/handlers/main.yml`), in definition order

| # | Name | listen | Action / logic | Lines |
|---|---|---|---|---|
| 1 | Starting first MariaDB container | `Bootstrap MariaDB cluster` | `start_container mariadb` with `BOOTSTRAP_ARGS: --wsrep-new-cluster`, label `BOOTSTRAP`, `restart_policy: no` | `:2-20` |
| 2 | Wait for first MariaDB service port liveness | `Bootstrap MariaDB cluster` | `wait_for` 3306 `search_regex MariaDB`, retries 10, delay 6 | `:23-34` |
| 3 | Wait for first MariaDB service to sync WSREP | `Bootstrap MariaDB cluster` | wait until `wsrep_local_state_comment == Synced`, 10 x 6 s | `:36-49` |
| 4 | **Restart MariaDB on existing cluster members** | `restart mariadb` | `include_tasks: restart_services.yml` with `loop: [0, 1, 2, 3]`, for hosts in `<shard>_port_alive_True` whose position in that group modulo 4 equals the loop item, unless `kolla_action == "config"` | `:51-64` |
| 5 | Start MariaDB on new nodes | `restart mariadb` | the same include and loop for hosts in `<shard>_port_alive_False` that are not `bootstrap_host`, unless `config` | `:65-78` |
| 6 | Ensure MariaDB is running normally on bootstrap host | `Bootstrap MariaDB cluster` | `include_tasks: restart_services.yml` on the bootstrap host (recreates it without the bootstrap arguments and label) | `:80-82` |
| 7 | Restart mariadb-clustercheck container | `restart mariadb-clustercheck` | `recreate_or_restart_container` on all notified hosts **at once**, unless `config` | `:84-100` |

The Ussuri handler "Creating haproxy mysql user" is gone: the monitor user `haproxy` (empty password) is created by
`register.yml` after the handler flush (`tasks/register.yml:18-32`).

`restart_services.yml` (included by handlers 4 to 6): `recreate_or_restart_container mariadb` -> wait for port 3306
(`timeout 60`, `retries 10`, `delay 6`) -> wait for WSREP `Synced` (**10 x 6 s = about 60 s budget**). The WSREP wait
is skipped for new nodes joining an existing cluster ("we don't want to wait for new nodes to fully sync")
(`roles/mariadb/tasks/restart_services.yml:1-46`).

**Rolling semantics (FACT, from the handlers and the Ansible source):** the four loop items of handler 4 give four
included files, one per item, and ansible-core runs each included file to its end, for its own hosts, before the next
(ansible-core 2.11.12 `lib/ansible/plugins/strategy/__init__.py:1043-1072`, `lib/ansible/playbook/included_file.py:52-57`).
Wave *k* holds the alive members at positions *k*, *k*+4, *k*+8 ... of `<shard>_port_alive_True`. With up to 4 nodes
to restart that is **one node at a time**, each waiting for port + Synced before the next wave; with 5 to 8 nodes, up to
2 at a time; with 9 to 12, up to 3. Handler 5 then does the same for the new nodes. NOT AVAILABLE: the order of the
hosts in the `group_by` group, which follows the order in which they reported their results, and so in which wave node
0, the active HAProxy backend, restarts.
- **Failure mode:** if one node fails its port or 60 s WSREP-sync wait (for example a long IST/SST), *that host* is
  marked failed and skips the rest of the play. The later waves still run: the included-file loop does not stop on a
  failed host, and the result it hands back stays true (ansible-core 2.11.12
  `lib/ansible/plugins/strategy/__init__.py:1025-1028,1043-1072`). The play sets neither `any_errors_fatal` nor
  `max_fail_percentage` (`site.yml:409-417`). This differs from 2023.1, where a failed batch of the restart play stops
  the playbook. NOT AVAILABLE: whether the failed node is then still joining, whether restarting the next node while it
  joins can leave a single Synced node acting as donor, and so how large the quorum and availability risk is.

**Handler order consequences (FACT):**
- *First deploy:* config/check-containers notify `restart mariadb` on every host, and the bootstrap host additionally
  gets `Bootstrap MariaDB cluster`. At the flush in `deploy.yml:8-9`: handlers 1-3 (bootstrap node up with
  `--wsrep-new-cluster` and Synced) -> 4 restarts nothing (no alive nodes) -> 5 starts all other nodes in waves, each
  waiting for Synced (the cluster did not exist) -> 6 recreates the bootstrap node as a normal one (the `BOOTSTRAP` label
  differs) -> 7. Then `register.yml` creates the users and `check.yml` runs.
- *Scale-out:* handler 4 restarts the existing members wave by wave (their `wsrep_cluster_address` changed), then handler
  5 starts the new nodes in waves without waiting for SST to finish.

### 1.6 Bootstrap, DB and registration; what re-runs on reconfigure

- `bootstrap_mariadb` runs **only** when no host had a `mariadb` volume and only on `groups[mariadb_shard_group][0]`
  (`bootstrap.yml:4-7`). It does not re-run on reconfigure.
- `register.yml` **runs on every deploy/reconfigure/upgrade** (after the handler flush in `deploy.yml`), on the first host of the shard,
  logging in at that host's own `api_interface_address` (not the VIP): it creates the shard root user (`root` in HAProxy
  mode, password re-applied, `*.*:ALL,GRANT`) and the monitor user. When `enable_mariabackup` is set it also, on
  `mariadb_backup_host`, creates `PERCONA_SCHEMA`, creates the backup user (`append_privs`, password re-applied) and
  grants on the schema (`roles/mariadb/tasks/register.yml:1-82`; `defaults/main.yml:124`). The Ussuri
  `wait_for_loadbalancer` step is gone.
- `check.yml` runs on every deploy/reconfigure/upgrade, from every default-shard host through the VIP, as the shard root
  user with `database_password` on the command line (`roles/mariadb/tasks/check.yml:1-16`).
- `lookup_cluster.yml` checks (port, WSREP, fail-fast) run on every deploy/reconfigure/upgrade/deploy-containers.
- Backup prerequisite: `my.cnf`, the backup user and the `mariabackup` config are created only by deploy/reconfigure
  with `enable_mariabackup: yes`. `kolla-ansible mariadb_backup` itself runs only `backup.yml`. A reconfigure is
  therefore required after enabling backups (`config.yml:15-65`, `register.yml:34-82`, `backup.yml`; the docs at
  `doc/source/admin/mariadb-backup-and-restore.rst` describe this step).

### 1.7 Dependencies

- **Explicit:** none in role metadata (no `meta/`). The loadbalancer play must have configured the `mariadb` frontend,
  which imports `haproxy-config` (`tasks/loadbalancer.yml:2-7`).
- **Implicit:**
  - The **VIP (haproxy + keepalived) must be up** for `check.yml`, which connects to `database_address` =
    `kolla_internal_fqdn` (`group_vars/all.yml:92`), so `deploy.yml` fails at its last step without the load balancer.
    `register.yml` connects to the node directly.
  - `kolla_toolbox` (from `common`) for the `mysql_user`/`mysql_db` modules.
  - Facts: `hostname` (HAProxy server names, `wsrep_node_name`) and `memtotal_mb`.
- **Consumers:** the tasks of 35 roles use `kolla_toolbox mysql_db`, the mariadb role's own `PERCONA_SCHEMA` task
  included (`grep -l "module_name: mysql_db" roles/*/tasks/*.yml`); the services log in at `database_address`, the VIP
  (for example `roles/keystone/tasks/bootstrap.yml:7`). Writes go to a single active backend, the first host of the
  default shard, because every other server is `backup` in HAProxy (`defaults/main.yml:58`).

### 1.8 Operationally notable behaviour, risks and oddities

1. **Reconfigure with a galera.cnf change.** Every node is notified, and the restart goes in the four waves of
   handler 4 (1 node at a time up to 4 nodes, `handlers/main.yml:51-64`). Each wave waits
   for the port and `Synced` before the next. The first host of the default shard is the **only active HAProxy backend**
   and is restarted in one of the waves (which one is NOT AVAILABLE, see 1.5). HAProxy checks each server with
   `inter 2000 rise 2 fall 5` (`defaults/main.yml:58`). NOT AVAILABLE: how long HAProxy takes to fail over to a backup
   node and back, and whether in-flight client connections are dropped at each step.
2. **Clustercheck restart is not rolling.** Handler 7 restarts `mariadb_clustercheck` on all notified nodes at once, in
   the role play (`handlers/main.yml:84-100`). HAProxy health checks for every backend go through port 4569 when
   clustercheck is enabled (`defaults/main.yml:22,58`). NOT AVAILABLE: whether HAProxy marks every backend down when
   that restart outlasts the `fall 5` x `inter 2000` check settings, which would mean a short total DB outage through
   the VIP.
3. **WSREP-sync wait is only about 60 s** (`restart_services.yml:28-46`, 10 x 6 s at `:38-39`; handlers `:36-49`). A
   restart that needs IST or SST longer than that fails the host, and see the failure-mode note in 1.5.
4. **Fail-fast guards.** Reconfigure aborts if the cluster is fully stopped (multi-node) or any alive node is not Synced
   (`lookup_cluster.yml:35-42,72-78`). `kolla-ansible stop` stops every node at once (`service-stop`), so **the next
   deploy/reconfigure fails** until `mariadb_recovery` is run.
5. **Recovery takes the whole cluster down.** It stops all `mariadb` containers unconditionally
   (`recover_cluster.yml:18-23`), starts all non-bootstrap nodes at once (concurrent SST/IST load on the single
   bootstrap node, `:168-196`), and restarts the bootstrap node after the others have only opened their port
   (`:198-226`). NOT AVAILABLE: whether restarting the bootstrap/donor node aborts a joiner's SST from it that is still
   running.
6. **Recovery bug:** "Restart slave/master MariaDB container(s)" loop over `with_dict: mariadb_services` with no
   `item.value.enabled` or group check (`recover_cluster.yml:168-181,198-211`). With `enable_mariadb_clustercheck: no`,
   recovery still tries to start a `mariadb_clustercheck` container: `kolla_docker` pulls the image if it is not
   present, then creates and starts the container (`ansible/library/kolla_docker.py:913-931`). If the pull returns
   an error, `kolla_docker` fails the task on that host (`ansible/library/kolla_docker.py:701-715`). FACT. In deploy and reconfigure the clustercheck
   container is handled only when enabled (`config.yml:42-53`, `check-containers.yml:11-14`).
7. **Recovery assumptions.** It relies on `/var/lib/docker` volume paths on the host (`recover_cluster.yml:45,102`), a
   fixed `/tmp/mariadb_tmp.log` on each host (`:43-60`) and a fixed temp file per shard on the controller
   (`defaults/main.yml:96`), and it deletes every shard's temp file first (`recover_cluster.yml:7-15`), so concurrent
   recoveries from one controller would collide.
8. **Upgrade.** `mysql_upgrade` (`upgrade_mariadb`) runs on **all nodes concurrently** and on every upgrade, even when
   the image is unchanged, at the end of `upgrade.yml`, after the restart waves (`tasks/upgrade.yml:2-26`). NOT AVAILABLE: whether concurrent `mysql_upgrade` on Galera nodes conflicts.
9. **Backup.** It runs only on the first host of the shard (reading that node's datadir, `defaults/main.yml:110`;
   `backup.yml:21-23`), but `my.cnf` points the client at `database_address`, the **VIP** (`backup.my.cnf.j2:5`). NOT
   AVAILABLE: whether, if HAProxy has failed over away from node 0, the backup tool connects to a different server than
   the one whose files it copies. Kolla does not schedule or rotate backups (docs).
10. **Credentials on the command line.** Root credentials appear in
    `docker exec ... mysql -uroot -p{{ database_password }}` command lines (`lookup_cluster.yml:47-51`,
    `restart_services.yml:30-34`, `recover_cluster.yml:145`, handlers `:38-42`) and in `check.yml`'s
    `-p{{ database_password }}` (`check.yml:7-10`). `no_log` hides the first ones from Ansible output but not from the
    host process list; `check.yml` has no `no_log` (`check.yml:5-16`).
11. **Scale-out restarts the whole cluster**, wave by wave (`wsrep_cluster_address`, `galera.cnf.j2:29`). Every time
    the loadbalancer play runs, `internal_haproxy_members` is also re-rendered in haproxy.

---

## 2. RabbitMQ (`ansible/roles/rabbitmq`), used twice

### 2.1 Plays, hosts, tags, serial

| Play | Lines | Hosts | Tags | Serial | Role vars |
|---|---|---|---|---|---|
| loadbalancer -> `include_role rabbitmq tasks_from: loadbalancer` | `site.yml:292-299` | loadbalancer | `rabbitmq` | loadbalancer play serial | `vars: role_rabbitmq_cluster_cookie: (null), role_rabbitmq_groups: (null)`. These are blanked so the lazily templated `rabbitmq_services` does not fail. `when: enable_rabbitmq or enable_outward_rabbitmq` |
| `Apply role rabbitmq` | `site.yml:474-493` | `rabbitmq` + `&enable_rabbitmq_True` | `rabbitmq` | **none** | role parameters in the `roles:` entry: `role_rabbitmq_cluster_cookie: rabbitmq_cluster_cookie`, `_cluster_port: 25672`, `_epmd_port: 4369`, `_groups: rabbitmq`, `_management_port: 15672`, `_monitoring_user/_password`, `_password`, `_port: 5672`, `_prometheus_port: 15692`, `_user` (`group_vars/all.yml:479-483`). The handlers restart the brokers inside this play (2.5) |
| `Apply role rabbitmq (outward)` | `site.yml:495-513` | `outward-rabbitmq` + `&enable_outward_rabbitmq_True` | `rabbitmq` (**same tag**) | **none** | **`project_name: outward_rabbitmq`** (`site.yml:501`), `outward_rabbitmq_cluster_cookie`, ports 5674/15674/25674/4371/15694 (`group_vars/all.yml:441-445`), `_groups: outward-rabbitmq`, no monitoring user |

- `enable_rabbitmq` defaults to yes when either `om_rpc_transport` or `om_notify_transport` is `rabbit`
  (`group_vars/all.yml:598`). `enable_outward_rabbitmq` = `enable_murano` (`:599`).
- **Role parameters override role vars.** The parameters of a `roles:` entry reach the role's tasks as role params,
  which Ansible merges after the role's `vars/main.yml` (`project_name: "rabbitmq"`) (ansible-core 2.11.12
  `lib/ansible/vars/manager.py:399,414`). For the outward cluster, `project_name=outward_rabbitmq` therefore drives the
  container name, the volume name, the config dir `/etc/kolla/outward_rabbitmq`, the log dir and the murano-specific
  definitions (`roles/rabbitmq/defaults/main.yml:4,12,16,72,75`; `templates/definitions.json.j2:3,9,15`).
- **What the absence of `kolla_serial` means:** `kolla_serial` is ignored. The role play handles every node in one
  batch; restarts come from the handlers, first host first, then the others one at a time (2.5).
- `--tags rabbitmq` (or `--skip-tags rabbitmq`) affects **both** clusters and the loadbalancer fragment together.
- Xena has neither a `rabbitmq-reset-state` nor a `rabbitmq-upgrade` command: `tools/kolla-ansible` has no such action
  and `ansible/` has no `rabbitmq-reset-state.yml` and no `roles/rabbitmq/tasks/reset-state.yml`.

### 2.2 `rabbitmq_services` (`ansible/roles/rabbitmq/defaults/main.yml:2-39`)

In Xena the dict spans `roles/rabbitmq/defaults/main.yml:2-40` (the heading keeps its earlier range so that links stay
stable).

| Key | container_name | group | enabled | Notable |
|---|---|---|---|---|
| `rabbitmq` | `{{ project_name }}` (`rabbitmq` or `outward_rabbitmq`) | `{{ role_rabbitmq_groups }}` | `true` | `environment`: `KOLLA_CONFIG_STRATEGY`, **`RABBITMQ_CLUSTER_COOKIE: role_rabbitmq_cluster_cookie`**, `RABBITMQ_LOG_DIR`. `bootstrap_environment` adds `KOLLA_BOOTSTRAP`. Volume `{{ project_name }}:/var/lib/rabbitmq/`. Healthcheck `healthcheck_rabbitmq` when healthchecks are enabled (`defaults/main.yml:58-69`). HAProxy: `rabbitmq_management` (http, 15672, `host_group: rabbitmq`), `rabbitmq_outward_management` (15674), and `rabbitmq_outward_external` (tcp, **external** frontend on 5674 for murano agents, 1 h timeouts). **AMQP 5672 is not load-balanced**: clients get every broker in `transport_url` |

Other defaults: `rabbitmq_pid_file: /var/lib/rabbitmq/mnesia/rabbitmq.pid` (`:85`),
`rabbitmq_server_additional_erl_args: "+S 2:2 +sbwt none ..."` (`:86`),
`rabbitmq_cluster_partition_handling: "pause_minority"` (`:90`), **`rabbitmq_remove_ha_all_policy: false`** (`:92`), and the HA policy tuning settings, all empty by default
(`:97-105`). `rabbitmq_hostname` is still defined (`:84`) and, as in Ussuri, used nowhere else (no other match in
`ansible/`).

**Erlang cookie:** comes from `passwords.yml` keys `rabbitmq_cluster_cookie` / `outward_rabbitmq_cluster_cookie`
(`etc/kolla/passwords.yml:214,216`). It is passed to the broker container as the env `RABBITMQ_CLUSTER_COOKIE`
(`defaults/main.yml:11,15`). The `common` role also writes `rabbitmq_cluster_cookie` (main cluster only) to
`{{ node_config_directory }}/kolla-toolbox/rabbitmq-erlang.cookie`, which `kolla_toolbox` copies to
`/var/lib/rabbitmq/.erlang.cookie` at every `COPY_ALWAYS` start; a change notifies `Restart kolla-toolbox container`
(`roles/common/tasks/config.yml:253-263`, `roles/common/templates/kolla-toolbox.json.j2:4-9`). That happens only when
the `common` play runs (an untagged run or `-t common`, `site.yml:91-102`). The kolla image writes
`/var/lib/rabbitmq/.erlang.cookie` **only** when `KOLLA_BOOTSTRAP` is set, then exits; a normal start only handles the
log dir (kolla `docker/rabbitmq/extend_start.sh:7-26`; see
[Kolla images §4](../../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run)). That
happens only in the `{{ project_name }}_bootstrap` container, which runs only when the volume was just created
(`tasks/bootstrap.yml:26`). A normal start does not touch the cookie, and the file persists in the `{{ project_name }}`
volume (`defaults/main.yml:75`). Because the cookie is in the env, `compare_container` (env compare) still picks up a
cookie change and causes a rolling recreate (first host, then one at a time), but the recreated brokers keep their old `.erlang.cookie` file. NOT
AVAILABLE (it depends on whether `rabbitmq-server` itself reads `RABBITMQ_CLUSTER_COOKIE`, which is not in these
sources): whether a partition occurs during the roll, or whether the change is instead silently not applied to existing
brokers while `kolla_toolbox` (used by `service-rabbitmq`) and any broker bootstrapped later on a
fresh volume get the new cookie and cannot talk to the existing nodes.

### 2.3 Task flow per `kolla_action`

| Action | Flow | Evidence |
|---|---|---|
| **deploy** | `remove-ha-all-policy.yml` (only when `om_enable_rabbitmq_high_availability` is false, the default, **and** `rabbitmq_remove_ha_all_policy` is true, default false: skipped by default) -> `config.yml` -> `check-containers.yml` -> `bootstrap.yml` -> **`meta: flush_handlers`** (the restarts, 2.5). There is no version check and no feature-flag step in Xena | `roles/rabbitmq/tasks/deploy.yml:2-14`, `remove-ha-all-policy.yml:1-29`; `group_vars/all.yml:226`; `defaults/main.yml:92` |
| **reconfigure** | = deploy | `tasks/reconfigure.yml:2` |
| **bootstrap.yml** | `create_volume {{ project_name }}`. **Only when the volume was just created** on that host: run `{{ project_name }}_bootstrap` with `bootstrap_environment`, `detach: False` | `roles/rabbitmq/tasks/bootstrap.yml:1-26` |
| **upgrade** | **Full-stop upgrade** (the file's own comment): `compare_image` of the running broker against `rabbitmq_image_full` -> `remove-ha-all-policy.yml` (same two conditions, `upgrade.yml:19-22`) -> `config.yml` -> `check-containers.yml` -> when the image differs, stop every broker but the first, then the first -> `meta: flush_handlers` (first host started first, then the others one at a time). There is no bootstrap step | `roles/rabbitmq/tasks/upgrade.yml:1-49` (stops `:28-46`) |
| **deploy-containers** | `check-containers.yml` only. Handlers at the end of the role play | `tasks/deploy-containers.yml` |
| **pull** | `service-images-pull` | `tasks/pull.yml` |
| **stop** | `service-stop`: all nodes **at once** | `tasks/stop.yml` |
| **precheck** | group check, free ports for both clusters, and `getent ahostsv4/6 <hostname>` for every rabbit host, failing unless every line resolves to that host's api IP (nodename `rabbit@<hostname>`); TLS files when TLS is on; with `om_enable_rabbitmq_high_availability` it asserts that an `ha-all` policy exists. There is no quorum-queue option in Xena | `roles/rabbitmq/tasks/precheck.yml:1-224` (`:61-78,151-171,202-224`) |
| **check** | **empty file**. `kolla-ansible check` exists in Xena (it runs `site.yml` with `kolla_action=check`), but it does nothing for RabbitMQ | `tasks/check.yml:1`; `tools/kolla-ansible:387-390` |
| **config** | `config.yml`. The handlers are guarded by `kolla_action != "config"` | `handlers/main.yml:11,22` |

### 2.4 Config files (`ansible/roles/rabbitmq/tasks/config.yml`)

All files go into `/etc/kolla/{{ project_name }}/`. Except `config.json`, each file uses **`with_first_found`**, which
means a **full replacement** of the template, not a merge:
`/etc/kolla/config/rabbitmq/<inventory_hostname>/<file>` -> `/etc/kolla/config/rabbitmq/<file>` -> the role template.
All of them notify **`Restart rabbitmq container`**.

| File | Template highlights | Lines |
|---|---|---|
| `config.json` | `rabbitmq.json.j2`: `/usr/sbin/rabbitmq-server`. Copies the config files and, on every `COPY_ALWAYS` start, recursively chowns `/var/lib/rabbitmq` (the `{{ project_name }}` volume, mnesia included) and `/var/log/kolla/{{ project_name }}`, one `chown` per directory and file (`templates/rabbitmq.json.j2:53-64`; kolla `docker/base/set_configs.py:374-381`) | `config.yml:15-26` |
| `rabbitmq-env.conf` | `RABBITMQ_NODENAME=rabbit@<hostname>`, `RABBITMQ_DIST_PORT=role_rabbitmq_cluster_port`, `RABBITMQ_PID_FILE`, `ERL_EPMD_ADDRESS=api ip`, `ERL_EPMD_PORT=role_rabbitmq_epmd_port` | `config.yml:28-44`; `templates/rabbitmq-env.conf.j2:1-10` |
| `rabbitmq.conf` | `listeners.tcp.1 = api_ip:role_rabbitmq_port` (`listeners.ssl.1` with TLS); **`cluster_partition_handling = pause_minority`**; management listener; `management.load_definitions = /etc/rabbitmq/definitions.json`; `cluster_formation.peer_discovery_backend = rabbit_peer_discovery_classic_config` with every host in `groups[role_rabbitmq_groups]` | `config.yml:46-62`; `templates/rabbitmq.conf.j2:3-18` |
| `erl_inetrc` | `{inet6,true}` for IPv6 | `config.yml:64-80` |
| `advanced.config` | `inet_dist_use_interface` and `inet_dist_listen_min/max = role_rabbitmq_cluster_port` | `config.yml:82-98`; `templates/advanced.config.j2` |
| `definitions.json` | vhost `/` (plus the murano agent vhost for outward); user `role_rabbitmq_user` (administrator) plus an optional monitoring user (plus the murano agent user for outward). **Policies: an `ha-all` policy by default.** With neither option set, the template's last branch writes `ha-all` with `ha-mode: all` on every queue (pattern `.*`) of vhost `/` (and of the murano vhost for outward) (`:27-32`): classic mirroring of all queues on all nodes, as in Ussuri. Only `rabbitmq_remove_ha_all_policy: true` gives no policies (`:25-26`). With `om_enable_rabbitmq_high_availability` (default `false`) the policy skips `amq.*`, `*_fanout_*` and `reply_*` queues and takes the tuning variables, empty by default, so it is again `ha-mode: all` with no promote-on-shutdown, message TTL or queue expiry (`:19-24`) | `config.yml:100-116`; `templates/definitions.json.j2:1-34`; `defaults/main.yml:92-105`; `group_vars/all.yml:226` |
| `enabled_plugins` | `rabbitmq_management`, plus `rabbitmq_prometheus` when Prometheus is enabled | `config.yml:118-134`; `defaults/main.yml:109-117` |

**Oddity:** the override paths are hard-coded to `/etc/kolla/config/rabbitmq/...` and do **not** include
`{{ project_name }}`. A custom `rabbitmq.conf` placed there replaces the template for **both** `rabbitmq` and
`outward_rabbitmq`, including the listener and management ports. NOT AVAILABLE: whether the two brokers on one host
would then try to bind the same ports (`config.yml:37-38,55-56,...`).

### 2.5 Handlers (`ansible/roles/rabbitmq/handlers/main.yml`), in definition order

| # | Name | listen | Logic | Lines |
|---|---|---|---|---|
| 1 | Restart first rabbitmq container | `Restart rabbitmq container` | `include_tasks: restart_services.yml` on the first host of `groups[role_rabbitmq_groups]`, if it was notified, unless `kolla_action == "config"` | `:6-14` |
| 2 | Restart remaining rabbitmq containers | `Restart rabbitmq container` | the same include, with `loop: groups[role_rabbitmq_groups]` and `when: inventory_hostname == item`, on every other notified host, unless `config` | `:16-26` |

This is the Ussuri pair "Restart first rabbitmq container" / "Restart remaining rabbitmq containers", now as includes.
The `group_by` handler and the `serial: "33%"` restart play only arrive in 2023.1.

`restart_services.yml`: `recreate_or_restart_container` (with env) ->
`docker exec <c> rabbitmqctl wait /var/lib/rabbitmq/mnesia/rabbitmq.pid`, **with no `--timeout`**, so the wait has no
bound of its own. There is **no drain, no
cluster-membership, partition or mirror-sync check** (`roles/rabbitmq/tasks/restart_services.yml:1-22`).

**Rolling semantics (FACT, from the handlers and the Ansible source):** handler 1 restarts the first host and waits for
it. In handler 2 every host includes the file only for its own loop item, so each host is a separate included file, and
ansible-core runs each included file to its end before the next one (ansible-core 2.11.12
`lib/ansible/plugins/strategy/__init__.py:1043-1072`, `lib/ansible/playbook/included_file.py:52-57`): **one node at a
time**, in the order of `groups[role_rabbitmq_groups]`, whatever the cluster size. Restart time grows linearly with N.
Only notified hosts restart. If one host fails (for example the `rabbitmqctl wait` returns an error), that host is marked failed and the
next included file still runs (`lib/ansible/plugins/strategy/__init__.py:1025-1028,1043-1072`).

### 2.6 Bootstrap and registration

- The cluster/user bootstrap is declarative. Users, vhosts and policies come only from `definitions.json`, which is
  loaded at node boot (`rabbitmq.conf.j2:13`). There is no `rabbitmq_user` task in the role, so a **changed
  `rabbitmq_password` takes effect only through a restart** (rolling, via the handlers). The role's `rabbitmqctl`
  calls are limited to the optional `ha-all` removal and the wait (`remove-ha-all-policy.yml:13,20`,
  `restart_services.yml:22`).
- The `{{ project_name }}_bootstrap` container runs only on hosts whose volume is newly created (`bootstrap.yml:26`). It
  does not re-run on reconfigure.
- Per-service users and vhosts are created only by the `service-rabbitmq` role
  (`roles/service-rabbitmq/tasks/main.yml:1-44`, `update_password: always`), which in Xena is used only by `nova-cell`
  (`roles/nova-cell/tasks/rabbitmq.yml:5,15`). Every other service shares the `openstack` user on vhost `/`
  (`group_vars/all.yml:202-219`).

### 2.7 Dependencies

- **Explicit:** none in role metadata (no `meta/`).
- **Implicit:**
  - Hostnames must resolve to the api IP on every node (precheck), because nodenames are `rabbit@<hostname>`.
  - Facts (`hostname`).
  - `kolla_toolbox` (from `common`) for `service-rabbitmq`.
  - HAProxy, only for the management UI and the outward external port.
- **Consumers:** the templates of 30 roles render `rpc_transport_url` (31 roles reference some `transport_url`), which
  lists **every** host in `groups['rabbitmq']` (`group_vars/all.yml:209,219`;
  `grep -l rpc_transport_url roles/*/templates`). Keystone is one of them (`keystone.conf.j2:4,54`).

### 2.8 Operationally notable behaviour, risks and oddities

1. **Reconfigure with a config change** restarts the brokers one at a time, first host first (2.5). At most one node
   is down at a time, so a 3-node cluster keeps 2/3 and stays above the `pause_minority` threshold. There is no drain:
   the restart only runs `rabbitmqctl wait` (no timeout) and has no mirror-sync check (`restart_services.yml:1-22`).
   Mirroring of every queue is on by default: the default `definitions.json` carries `ha-all` with `ha-mode: all`
   (`definitions.json.j2:27-32`), and deploy removes it only when `rabbitmq_remove_ha_all_policy` is set
   (`deploy.yml:2-5`, `defaults/main.yml:92`). NOT AVAILABLE: whether the next node may be stopped while mirrors on the
   freshly restarted node are still unsynchronised, and, with `rabbitmq_remove_ha_all_policy: true`, what happens to the
   queues of a restarted node.
2. **Upgrade = full outage of the message bus** holds in Xena. When the image differs, `upgrade.yml` stops every
   broker but the first, then the first, before the handlers start them again (`roles/rabbitmq/tasks/upgrade.yml:28-49`).
   The bus is down from the first stop until the first host is back, and the other brokers then rejoin one at a time.
   There is no downgrade guard (no `version-check.yml` in Xena). NOT AVAILABLE: how long RPC clients take to reconnect.
3. **Uncontrolled full stop** (`kolla-ansible stop`, power loss) followed by deploy: the brokers come back through the
   handlers, first host first, then one at a time, each waiting on `rabbitmqctl wait` with no `--timeout`. NOT AVAILABLE
   (RabbitMQ semantics): how long a node that was not the last to stop waits for its peers' Mnesia tables, and whether
   `rabbitmqctl wait` without `--timeout` returns before the node is up. FACT: the task sets no `timeout`, `retries` or
   `until`, so if the command blocks, the run blocks on that host; if it fails, that host is marked failed and the
   handlers go on with the next host (`restart_services.yml:17-22`; 2.5).
4. **Scaling the rabbitmq group changes `transport_url` in about 30 services**, so it restarts almost every OpenStack
   service cloud-wide when those plays run. It also changes `rabbitmq.conf` (classic_config node list) on every broker,
   which causes a rolling restart of the brokers.
5. **Password change.** `definitions.json` changes cause a rolling broker restart in the rabbitmq plays. Consumers get
   the new password only when their own plays run later in `site.yml`. NOT AVAILABLE: whether there is an auth-failure
   window in between.
6. **Bug (FACT): `kolla-ansible pull` with outward rabbitmq enabled.** The outward plays set
   `project_name: outward_rabbitmq` and no `kolla_role_name` (`site.yml:503`), so `service-images-pull` looks up
   `lookup('vars', (kolla_role_name | default(project_name)) + '_services')` = `outward_rabbitmq_services`, and that
   variable is not defined anywhere (`roles/service-images-pull/tasks/main.yml:14`; `grep outward_rabbitmq_services`
   finds nothing). The `vars` lookup raises an undefined-variable error for a name it cannot find when no default is
   given, so "Pull images" fails on the outward-rabbitmq hosts (ansible-core 2.11.12
   `lib/ansible/plugins/lookup/vars.py:94-104`).
7. `check.yml` is empty. `rabbitmq_hostname` is defined but unused (`defaults/main.yml:84`).
8. The precheck runs `getent` for every rabbit host on every rabbit host, so it does N² lookups
   (`precheck.yml:61-68,151-160`).

---

## 3. Keystone (`ansible/roles/keystone`)

### 3.1 Plays, hosts, tags, serial

| Play | Lines | Hosts | Tags | Serial |
|---|---|---|---|---|
| loadbalancer -> `include_role keystone tasks_from: loadbalancer` | `site.yml:209-213` | loadbalancer | `keystone` | loadbalancer serial |
| `Apply role keystone` | `site.yml:537-546` | `keystone` + `&enable_keystone_True` | `keystone` | **`serial: '{{ kolla_serial\|default("0") }}'`** (`:542`) |

What serial means here:
- With the default (`ANSIBLE_SERIAL` unset, so 0 = all hosts), every keystone node is handled in **one batch**
  (ansible-core 2.11.12 `lib/ansible/executor/playbook_executor.py:296-298`), and handlers restart **all keystone
  containers at once** (section 0, "Handler order").
- With `ANSIBLE_SERIAL=n`, `run_once` tasks run **once per batch**: bootstrap container (db_sync), key distribution,
  register. Each batch is a separate run on the inventory restricted to that batch, and `run_once` sends a task only to
  the first host left (`playbook_executor.py:184-189`, `lib/ansible/plugins/strategy/linear.py:292,318-320`).
- Fernet bootstrap is blocked when not all hosts are in the batch (3.6).
- On upgrade, `Init` (expand/migrate) runs in the batch containing `groups['keystone'][0]` and `Finish` (contract) runs
  in the batch containing `groups['keystone'][-1]`.

### 3.2 `keystone_services` (`ansible/roles/keystone/defaults/main.yml:2-51`)

In Xena the dict spans `roles/keystone/defaults/main.yml:2-60` (the heading keeps its earlier range so that links stay
stable).

| Key | container_name | group | enabled | Notable |
|---|---|---|---|---|
| `keystone` | `keystone` | `keystone` | `true` | Apache + mod_wsgi. Volumes include **`keystone_fernet_tokens:/etc/keystone/fernet-keys`**, only when `keystone_token_provider == 'fernet'` (`:138-144`). Apache listens on both 5000 and 35357 (`templates/wsgi-keystone.conf.j2:10-11`). HAProxy `keystone_internal` (5000), `keystone_external` (5000, external), and **`keystone_admin` (35357, internal, always enabled with keystone)** (`defaults/main.yml:11-34`). `balance source` is set only with federation on the two public-port frontends; otherwise HAProxy's default applies (`defaults/main.yml:19,27`). Healthcheck `healthcheck_curl` on port 5000 (`:99-110`) |
| `keystone-ssh` | `keystone_ssh` | `keystone` | `keystone_token_provider == 'fernet'` (`:38`) | `sshd -D` on `api_interface_address:8023` (`templates/sshd_config.j2:1-2`, `group_vars/all.yml:370`). Shares the `keystone_fernet_tokens` volume (`defaults/main.yml:45`) |
| `keystone-fernet` | `keystone_fernet` | `keystone` | `keystone_token_provider == 'fernet'` (`:51`) | Runs cron with the rotation crontab. Healthcheck `fernet-healthcheck.sh` = `fernet-node-sync.sh --check && fernet-push.sh --check` (`:125-136`; `templates/fernet-healthcheck.sh.j2:6`). Shares the `keystone_fernet_tokens` volume (`defaults/main.yml:58`) |

`keystone_token_provider` exists in Xena and defaults to `fernet` (`group_vars/all.yml:884`). `keystone.conf` renders
`provider = {{ keystone_token_provider }}` (`templates/keystone.conf.j2:32`), and the ssh and fernet containers, the
fernet volume, the fernet bootstrap, the key distribution and the cron generation are all gated on it being `fernet`
(`defaults/main.yml:38,51,144`; `tasks/deploy.yml:15-17`; `tasks/bootstrap_service.yml:73-74`;
`tasks/config.yml:195-211`). Everything below about fernet keys assumes the default.

Relevant globals (`ansible/group_vars/all.yml`):

| Variable | Value | Line |
|---|---|---|
| `fernet_token_expiry` | 86400 | `:886` |
| `fernet_token_allow_expired_window` | 172800 | `:888` |
| `fernet_key_rotation_interval` | expiry + window = 259200 s (3 days) | `:893` |
| `keystone_admin_port` | 35357 (`keystone_admin_listen_port` follows it) | `:368-369` |
| `keystone_admin_url` | `admin_protocol://<keystone_internal_fqdn>:35357`, i.e. the internal VIP on the admin port (`admin_protocol` follows internal TLS, `:540`) | `:870` |
| `openstack_auth` | **`auth_url: keystone_admin_url`** (port 35357), admin user and password, `user_domain_name`, **`system_scope: all`** (no project) | `:899-904` |
| `multiple_regions_names` | `[openstack_region_name]` | `:562-563` |
| `keystone_default_user_role` | **`_member_`** | `:895` |
| `keystone_token_provider` | `fernet` | `:884` |
| `openstack_interface` | **`admin`**: Kolla-Ansible's own Keystone API calls (`service-ks-register`, `os_keystone_role`, …) use the admin endpoint on 35357 | `:576` |

### 3.3 Task flow per `kolla_action`

| Action | Flow | Evidence |
|---|---|---|
| **deploy** | `config.yml` -> `check-containers.yml` -> `clone.yml` (dev mode only) -> `bootstrap.yml` -> `flush_handlers` -> `distribute_fernet.yml` (fernet only) -> `register.yml` -> `check.yml` (sanity check, off by default) -> `register_identity_providers.yml` (federation only) | `roles/keystone/tasks/deploy.yml:1-25` |
| **reconfigure** | = deploy, so **bootstrap, distribution and registration all re-run** | `roles/keystone/tasks/reconfigure.yml:2` |
| **upgrade** | `config.yml` -> `check-containers.yml` -> set `log_bin_trust_function_creators=1` (`run_once`, on `groups['keystone'][0]`) -> notify `Init keystone database upgrade` on `[0]` -> notify `Finish keystone database upgrade` on `[-1]` -> `flush_handlers` -> set `log_bin_trust_function_creators=0` (`run_once`, every batch). No `service-ks-register` step: no service, endpoint or role is registered on upgrade. **No** bootstrap or key distribution | `roles/keystone/tasks/upgrade.yml:1-48` |
| **deploy-containers** | `check-containers.yml` | `tasks/deploy-containers.yml` |
| **pull / stop** | `service-images-pull` / `service-stop` (all 3 containers, all hosts at once) | `tasks/pull.yml`, `tasks/stop.yml` |
| **precheck** | group check; free ports 35357, 5000 and 8023; **assert `fernet_token_expiry` is an int between 0 and 604800**, only with the fernet provider | `roles/keystone/tasks/precheck.yml:1-72` |
| **check** | `check.yml`: an `os_auth` login with `openstack_keystone_auth`, `run_once`, delegated to `groups['keystone'][0]`, only when `kolla_enable_sanity_keystone` (= `kolla_enable_sanity_checks`, default `no`). It runs at the end of every deploy/reconfigure (`deploy.yml:21`) and on `kolla-ansible check` (`kolla_action=check`) | `roles/keystone/tasks/check.yml:2-12`; `group_vars/all.yml:56,59`; `tools/kolla-ansible:387-390` |
| **config** | `config.yml`. Handlers are guarded by `kolla_action != "config"` | `handlers/main.yml:42-43,58-59,74-75` |

`bootstrap.yml` and `bootstrap_service.yml` (run on **every deploy/reconfigure**):
1. `mysql_db keystone` and `mysql_user keystone` with `keystone_database_password`, `append_privs` (`run_once`,
   `delegate_to: groups['keystone'][0]`, skipped with `use_preconfigured_databases`)
   (`roles/keystone/tasks/bootstrap.yml:1-36`). This re-asserts the DB user password on each run.
2. `kolla_container_facts keystone_fernet` (lists *running* containers only, `library/kolla_container_facts.py:72`) ->
   `group_by keystone_fernet_<State|bootstrap>` (`roles/keystone/tasks/bootstrap_service.yml:2-17`).
3. Fail if no host has `keystone_fernet` running and not every keystone host is in `ansible_play_batch` ("Please run
   without --limit or --serial") (`:21-30`).
4. **`bootstrap_keystone` container** (`KOLLA_BOOTSTRAP`). In the kolla image, `kolla_start` sources
   `kolla_extend_start`, which sees `KOLLA_BOOTSTRAP`, runs `sudo -H -u keystone keystone-manage db_sync` and exits 0
   without starting httpd (kolla `docker/base/start.sh:18-21`, `docker/keystone/keystone/extend_start.sh:41-46`; see
   [Kolla images §4](../../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run)).
   `EXTRA_KEYSTONE_MANAGE_ARGS` is empty by default (kolla `docker/keystone/keystone/extend_start.sh:21`) and
   kolla-ansible does not set it. It is `run_once` without `delegate_to` (first host of the batch) and runs **on every
   deploy/reconfigure** (`bootstrap_service.yml:32-49`).
5. `bootstrap_keystone_fernet`: `keystone-manage fernet_setup`, `run_once`, `delegate_to: groups['keystone'][0]`, **only
   with the fernet provider and if no `keystone_fernet` container is running on any play host** (`:51-75`).

`distribute_fernet.yml` (every deploy/reconfigure, fernet provider only):
- Wait for port 8023 on every host (`:2-10`).
- **`docker exec -t keystone_fernet /usr/bin/fernet-push.sh`**, `run_once`, `delegate_to` = the first host in
  `keystone_fernet_running` (or `groups['keystone'][0]` on first bootstrap) (`:12-19`).

`register.yml` (every deploy/reconfigure):
- `docker exec keystone kolla_keystone_bootstrap <admin user> <admin pw> <keystone_admin_project> admin <admin_url> <internal_url> <public_url> <region>`, once per region (`run_once`) (`roles/keystone/tasks/register.yml:2-12`).
- `service-ks-register` for the identity service and its three endpoints (**admin** on 35357, internal and public on
  5000) (`:14-19`; `defaults/main.yml:183-190`). No `service` role is created. The admin endpoint is registered on
  every deploy and reconfigure.
- `os_keystone_role` `keystone_default_user_role` (`_member_`), through `endpoint_type: openstack_interface`, the admin
  endpoint (`:21-31`).

### 3.4 Config files (`ansible/roles/keystone/tasks/config.yml`)

| Destination (`/etc/kolla/...`) | Source / merge order | Notifies | Lines |
|---|---|---|---|
| `<svc>/config.json` | `keystone.json.j2` / `keystone-ssh.json.j2` / `keystone-fernet.json.j2` | `Restart <svc> container` | `:45-56` |
| `keystone/keystone.conf`, `keystone-fernet/keystone.conf` | `merge_configs`: `templates/keystone.conf.j2` + `/etc/kolla/config/global.conf` + `/etc/kolla/config/keystone.conf` + `/etc/kolla/config/keystone/<svc>.conf` + `/etc/kolla/config/keystone/<host>/keystone.conf` | `Restart keystone container` / `Restart keystone-fernet container` | `:58-77` |
| `keystone/keystone-startup.sh` | template. Waits up to 36 x 5 s (**3 min**) for fernet key `0`, then `exec httpd/apache2` | `Restart keystone container` | `:79-91`; `templates/keystone-startup.sh.j2:9-24` |
| `keystone/domains/*` | Created only if `/etc/kolla/config/keystone/domains` exists on the controller. Every file in it is **templated** (Jinja) into `/etc/kolla/keystone/domains/`. `keystone.conf` gains `[identity] domain_specific_drivers_enabled = true, domain_config_dir = /etc/keystone/domains` | `Restart keystone container`. A file added once `keystone.conf` already has the domain settings is not yet in the container and the `domains` entry is optional, so `kolla_set_configs --check` exits 2 and "Check keystone containers" fails on every keystone host before the handler runs (`templates/keystone.json.j2:25-31`, `tasks/deploy.yml:2-4`, `ansible/library/kolla_docker.py:627-662`; [Kolla images §3.3](../../concepts/kolla-images.md#33-exit-codes)) | `:34-39,93-130`; `keystone.conf.j2:24-28` |
| `<keystone, keystone-fernet>/<policy file>` | First found in `/etc/kolla/config/keystone/` (`supported_policy_format_list`) | `Restart <svc> container` | `:15-32,132-145` |
| `keystone/wsgi-keystone.conf` | `with_first_found`: `/etc/kolla/config/keystone/<host>/wsgi-keystone.conf` -> `/etc/kolla/config/keystone/wsgi-keystone.conf` -> template. `processes = openstack_service_workers` = min(vCPU, 5), for both the public and the admin virtual host (there is no `keystone_api_workers` in Xena; `group_vars/all.yml:565`) | `Restart keystone container` | `:151-167`; `templates/wsgi-keystone.conf.j2:43,112` |
| `keystone/keystone-paste.ini` | Only if `/etc/kolla/config/keystone/keystone-paste.ini` exists | `Restart keystone container` | `:169-193` |
| (controller) cron generator | `python fernet_rotate_cron_generator.py -t <interval_s//60> -i <index in groups['keystone']> -n <len>`, `delegate_to: localhost`, per host, fernet provider only | none (`changed_when: false`) | `:195-211` |
| `keystone-fernet/{crontab, fernet-rotate.sh, fernet-node-sync.sh, fernet-push.sh, fernet-healthcheck.sh, id_rsa, ssh_config}` | templates (`id_rsa` = `{{ keystone_ssh_key.private_key }}`) | `Restart keystone-fernet container` | `:213-234` |
| `keystone-ssh/{sshd_config, id_rsa.pub}` | templates (`id_rsa.pub` becomes `authorized_keys`) | `Restart keystone-ssh container` | `:236-251` |

`keystone.conf.j2` highlights:
- `transport_url = rpc_transport_url` (`:4`).
- `[database] connection` via the VIP, `max_retries = -1` (`:18-22`).
- `[token] provider = {{ keystone_token_provider }}`, `expiration`, `allow_expired_window` (`:30-34`).
- `[fernet_tokens] max_active_keys = ceil((expiry + window) / rotation_interval) + 2`, which is **3** with the defaults
  (`:43-46`).
- `[cache] backend = oslo_cache.memcache_pool`, `memcache_servers` = every `groups['memcached']` host (`:48-51`).
- `[oslo_messaging_notifications]` uses `notify_transport_url` and driver `messagingv2` only when ceilometer or barbican
  topics are enabled, otherwise `noop` (`:53-60`; `defaults/main.yml:168-177`).

### 3.5 Handlers (`ansible/roles/keystone/handlers/main.yml`). Order is load-bearing (comment `:2-3`)

| # | Name | Logic | Lines |
|---|---|---|---|
| 1 | Init keystone database upgrade | `init_upgrade_database` container, `KOLLA_UPGRADE`, `run_once`, only when `kolla_action == upgrade` and the host is `groups['keystone'][0]` | `:5-27` |
| 2 | Restart keystone-ssh container | `recreate_or_restart_container`. All notified hosts in the batch **in parallel** | `:29-43` |
| 3 | Restart keystone-fernet container | same | `:45-59` |
| 4 | Restart keystone container | same: **no rolling, no wait for port or health** | `:61-75` |
| 5 | Finish keystone database upgrade | `finish_upgrade_database`, `KOLLA_FINISH_UPGRADE`, `run_once`, `kolla_action == upgrade`. No host guard: it relies on being notified only on `groups['keystone'][-1]` (`upgrade.yml:27-30`) | `:77-98` |

### 3.6 Fernet key lifecycle (FACT unless marked)

- **Storage:** a per-host Docker volume `keystone_fernet_tokens`, shared by the `keystone`, `keystone_fernet` and
  `keystone_ssh` containers (`defaults/main.yml:45,58,144`).
- **Initial setup:** `keystone-manage fernet_setup` on `groups['keystone'][0]` only when no `keystone_fernet` container
  is *running* anywhere in the play (`bootstrap_service.yml:51-75`). The code comment admits the detection is imprecise:
  "This does not catch some cases ... the keystone_fernet container is created but not running ... Probably what we care
  about is the existence of Fernet key 0" (`:9-13`). NOT AVAILABLE (Keystone upstream behaviour): whether
  `fernet_setup` is a no-op when key `0` already exists, which would make a re-run on a node with an intact volume
  harmless. On a **rebuilt `groups['keystone'][0]`** (empty volume), with every `keystone_fernet` container stopped (for
  example after `kolla-ansible stop`), a deploy runs `fernet_setup` on that node and then **pushes its key set with
  `rsync --delete` to every node** (`:51-75`; `distribute_fernet.yml:12-19`; `templates/fernet-push.sh.j2:17-22`). NOT
  AVAILABLE: whether `fernet_setup` then generates brand-new keys and whether that invalidates all tokens; the code
  comment at `bootstrap_service.yml:19-20` names this risk.
- **Rotation:** cron in `keystone_fernet` runs `fernet-rotate.sh` = `keystone-manage fernet_rotate` && `fernet-push.sh`
  (`templates/fernet-rotate.sh.j2:6-8`). `fernet-push.sh` runs, for each other keystone host,
  `rsync -az ... --delete /etc/keystone/fernet-keys/ keystone@<host>:/etc/keystone/fernet-keys` over ssh port 8023,
  under `set -o errexit` (`templates/fernet-push.sh.j2:3,17-22`). With `--check` it does the same as a dry run, which
  the container healthcheck uses (`:6-15`).
- **Schedule:** the generator gives each host a weekly crontab (min hour * * dow) in round-robin with offset
  `interval * index` (`files/fernet_rotate_cron_generator.py:39-94`; `templates/crontab.j2:7-9`). It deliberately
  under-rotates across the week boundary (`fernet_rotate_cron_generator.py:53-54,67`). Working through `generate()` by hand for these inputs, which all
  take the day branch (offset `interval * index`, step `interval * hosts`, a job only while `time + interval <= 10080`;
  `fernet_rotate_cron_generator.py:55-56,65-73`), gives:

  | Interval | Hosts | Result |
  |---|---|---|
  | 4320 min (default 3 days) | 3 | h0 = `Sun 00:00`, h1 = `Wed 00:00`, **h2 = no jobs**. Gaps 3 d / 4 d |
  | 4320 min | 5 | only h0 and h1 have jobs |
  | 1440 min | 3 | h0 Sun/Wed/Sat, h1 Mon/Thu, h2 Tue/Fri |

  Crons run in the container's local time (`/etc/localtime` is mounted, `defaults/main.yml:55`).
- **Distribution on every deploy/reconfigure:** `fernet-push.sh` runs from the first running node
  (`distribute_fernet.yml:12-19`), so that node's key set **overwrites** every other node (`--delete`).

### 3.7 Bootstrap, DB and registration: what re-runs on `reconfigure`

Re-runs every time:
- `mysql_db` and `mysql_user keystone`
- the `bootstrap_keystone` container (db_sync)
- the fernet-bootstrap check
- `fernet-push.sh`
- `kolla_keystone_bootstrap` for each region. The keystone image installs kolla
  `docker/keystone/keystone/keystone_bootstrap.sh` under that name (kolla `docker/keystone/keystone/Dockerfile.j2:10`).
  It takes eight positional arguments, the fifth being the admin URL (`keystone_bootstrap.sh:10-22`), and runs
  `keystone-manage bootstrap` with the admin user, password, project, role, admin/internal/public URLs, service name
  `keystone` and the region (`:38`). It counts nine 'already exists'/'exists'/'already has'/'skipping' patterns
  (domain, project, user, role, role assignment, region, admin, internal and public endpoints) and reports unchanged
  when the count is nine (`:43-56`), so the pattern list and the threshold agree in Xena. NOT AVAILABLE (upstream
  `keystone-manage bootstrap` is not in these sources): whether its output on a re-run matches all nine patterns;
  whether it re-asserts the admin user, project, role and endpoints and **resets the admin password to
  `keystone_admin_password`** if it differs. The wrapper has no pattern for a password reset (`:43-56`).
- `service-ks-register` (identity service and its admin, internal and public endpoints)
- the `_member_` role

All of these are `run_once` per batch, except the cron generator, which runs on the controller once per host.

### 3.8 Dependencies

- **Explicit:** none in role metadata (no `meta/`).
- **Implicit, upstream:**
  - **MariaDB** via the VIP (`keystone_database_address`, `defaults/main.yml:67`).
  - **memcached**: `[cache]` (`keystone.conf.j2:48-51`). The memcached play (`site.yml:419`) runs before keystone
    (`:537`).
  - **RabbitMQ**: `transport_url` is always rendered, and notifications go out only if ceilometer or barbican is enabled
    (`keystone.conf.j2:4,53-60`).
  - **HAProxy VIP**: `keystone_admin_url` (internal VIP, port 35357) is used by `openstack_auth` for registration
    (`group_vars/all.yml:899-904`).
  - **kolla_toolbox** (`os_*` modules).
  - `passwords.yml` `keystone_ssh_key` (`etc/kolla/passwords.yml:185`).
- **Downstream:** see 3.10.

### 3.9 Operationally notable behaviour, risks and oddities

1. **Reconfigure with a config change** (default serial 0) restarts `keystone_ssh`, then `keystone_fernet`, then
   `keystone`, each **on all keystone hosts simultaneously** (`handlers/main.yml:29-75`). The result is a brief **Keystone-wide
   API outage**. Nothing waits for the API to return before `register.yml` runs (which uses `run_once` plus
   `until`/retries inside `service-ks-register`, `roles/service-ks-register/tasks/main.yml:20-22`). The containers have
   a healthcheck (`defaults/main.yml:99-110`), but the handlers do not wait for it. NOT AVAILABLE: whether other
   services keep validating cached tokens via memcached during the restart. Set `ANSIBLE_SERIAL` for a rolling
   reconfigure.
2. **What restarts keystone indirectly.** `keystone.conf` embeds every memcached host and every rabbitmq host
   (`keystone.conf.j2:4,51,54`), and the fernet crontab and `fernet-push.sh` embed the keystone host list and index.
   Adding or removing a memcached, rabbitmq or keystone node therefore restarts keystone, and keystone-fernet as well
   for keystone node changes.
3. **Fernet push has no partial-failure handling.** `set -o errexit` stops at the first unreachable peer, so later peers
   are not updated either (`fernet-push.sh.j2:3,17-22`). The next scheduled rotation runs on another node (round-robin,
   3.6), which may be one of the peers left with the *stale* set. That node runs `fernet_rotate` and then
   `fernet-push.sh`, whose `rsync --delete` overwrites the key set of each peer it reaches, stopping at the first
   failure (`templates/fernet-rotate.sh.j2:6-8`, `templates/fernet-push.sh.j2:3,17-22`). The reconfigure-time push from
   "first running node" works the same way. The `keystone_fernet` healthcheck (`fernet-push.sh --check`) reports such a
   failure as unhealthy (`templates/fernet-healthcheck.sh.j2:6`). NOT AVAILABLE (Keystone key handling): whether this
   removes the key that signed live tokens and so causes mass 401s.
4. **Bug in the cron generator hour calculation.** In the day branch, `hour = time % HOUR_SPAN` is computed where
   `(time % DAY_SPAN) // HOUR_SPAN` was intended (`fernet_rotate_cron_generator.py:68-70`). It is harmless when the
   interval is a whole number of days (the default). Otherwise it can **over-rotate**. Read from the code: with interval
   3600 min (60 h, i.e. `fernet_token_expiry=43200`), h1 has `time = 3600`, so `day = 2` and `hour = 3600 % 60 = 0`,
   giving `day 2 00:00` instead of `day 2 12:00` after h0's `day 0 00:00`, which is a **48 h gap with a 60 h interval**.
   NOT AVAILABLE (Keystone key handling): whether, with `max_active_keys=3`, a key can then be deleted before the
   allow-expired window of tokens it signed has elapsed.
5. **The precheck validates the wrong variable.** It asserts `fernet_token_expiry <= 604800` (`precheck.yml:53-72`, and
   its message talks about "rotate the fernet keys"). The generator, however, is fed `fernet_key_rotation_interval` (=
   expiry + 2 d by default, `config.yml:196-199`) and fails above 10080 min (`generator:59-62`). The generator exits 0
   with `{"failed": true}` (`:31-36,116-117`), so the `command` task succeeds and **`set_fact cron_jobs` then errors on
   a missing key** (`config.yml:207-211`). Any `fernet_token_expiry` above 5 days with the default window passes
   precheck but breaks deploy.
6. **Under-rotation by design.** With 3 or more hosts and the 3-day default, only 2 hosts ever rotate. Rotations happen
   at a fixed local `00:00` on Sunday and Wednesday.
7. **Shared SSH key.** Every node gets the same `keystone_ssh_key`, and `ssh_config` sets `StrictHostKeyChecking no`,
   `UserKnownHostsFile /dev/null` (`templates/ssh_config.j2:1-4`). NOT AVAILABLE: whether anyone holding the private key
   and reaching port 8023 on the API network can overwrite fernet keys as `fernet-push.sh` does
   (`templates/fernet-push.sh.j2:20`), and whether that allows token forgery.
8. **Domain config cleanup.** Removing a file from `/etc/kolla/config/keystone/domains` is never propagated: no task
   deletes stale files in `/etc/kolla/keystone/domains/`. FACT: under the default `COPY_ALWAYS` the stale file is copied
   back into the container at every start, even after a recreate: `domains` is a directory entry
   (`templates/keystone.json.j2:25-31`), so `kolla_set_configs` deletes `/etc/keystone/domains` and re-copies the whole
   host directory (kolla `docker/base/set_configs.py:133-160,387-389`; see
   [Kolla images §2.3](../../concepts/kolla-images.md#23-kolla_set_configs-copy-and-permissions)). `keystone.conf` keeps
   `domain_specific_drivers_enabled = true` and `domain_config_dir = /etc/keystone/domains` while
   `/etc/kolla/config/keystone/domains` exists (`templates/keystone.conf.j2:24-28`). NOT AVAILABLE (Keystone semantics):
   whether Keystone keeps loading the stale file as a domain config. The task also re-uses the variable name
   `register: keystone_domains` (`config.yml:112,123`), which is an oddity.
9. **Upgrade.** Without serial, all keystone APIs restart at once between `Init` (expand/migrate) and `Finish`
   (contract). With serial, `log_bin_trust_function_creators` is reset to 0 at the end of **every** batch
   (`upgrade.yml:35-48`), while `Enable` runs only in the batch whose first host is `groups['keystone'][0]` (`:6-21`).
   The contract step in the last batch therefore runs with it disabled. Oddity; the impact is NOT AVAILABLE. The upgrade
   registers nothing (no `service-ks-register` step in `upgrade.yml:1-48`); the admin endpoint on port 35357 is kept as
   it is.
10. **Reconfigure re-asserts identity state.** It re-applies the admin credentials and endpoints, and the DB user
    password, from `passwords.yml` and globals. NOT AVAILABLE (os_user and `keystone-manage bootstrap` semantics):
    whether out-of-band changes are silently reverted.

### 3.10 Runtime dependency of other services on Keystone (grep across `ansible/roles/*/templates`)

| Measure | Count | Pattern |
|---|---|---|
| Roles with `www_authenticate_uri` (keystonemiddleware `[keystone_authtoken]`) | **29** | `www_authenticate_uri = {{ keystone_internal_url }}` (26 lines) or `{{ keystone_internal_url }}/v3` (5); 30 roles have a `[keystone_authtoken]` section (sahara without `www_authenticate_uri`) |
| Roles with `auth_url` | **37** | **`auth_url = {{ keystone_admin_url }}` (63 lines, plus 3 with `/v3`)**, `{{ keystone_internal_url }}` (2, plus 6 with `/v3`), `{{ openstack_auth.auth_url }}/v3` (1). Most services therefore authenticate against the admin port 35357 |
| Roles with `memcache_servers` / `memcached_servers` | **32** | (36 `memcached_servers =` lines + 7 `memcache_servers =`) |
| Roles with `memcache_secret_key` | **30** | Token cache in memcached with `memcache_security_strategy = ENCRYPT` (for example `roles/nova/templates/nova.conf.j2:111-126`) |
| Roles that call `service-ks-register` | **36** (keystone included) | During their deploy/reconfigure they create services, endpoints, users, roles and grants through `openstack_auth`, i.e. **`keystone_admin_url` on the internal VIP:35357** with `openstack_interface: admin`, `run_once`, 5 retries x 10 s (`roles/service-ks-register/tasks/main.yml:1-126`, `defaults/main.yml:1-40`; `group_vars/all.yml:576,899-904`) |

Implications:
- FACT: the `[keystone_authtoken]` sections of 30 roles point keystonemiddleware at Keystone, and 30 roles keep its
  token cache in memcached (`memcache_secret_key`). The Ussuri erratum on these counts
  ([erratum](index.md#verification-and-errata)) concerns the Ussuri tree; the counts above are a recursive grep of the
  Xena templates. NOT AVAILABLE: whether those API services fail to authenticate requests while Keystone or memcached
  is unavailable.
- Keystone, via the admin endpoint on the internal VIP, is a **hard deploy-time dependency** for the `deploy`/`reconfigure`
  of 36 roles. The HAProxy `keystone_admin` frontend (35357) is therefore as critical as the 5000 one.
- Every service's `memcached_servers` and `transport_url` embed the full memcached and rabbitmq host lists, so changes
  to those groups fan out as restarts across the whole control plane.

## Related

- [verification and errata for all sheets](index.md#verification-and-errata)
- [service index](../../components/index.md)
- [everything marked NOT AVAILABLE](../../troubleshooting/what-is-not-known.md)
