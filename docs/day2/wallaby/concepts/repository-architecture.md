---
title: Repository architecture
description: "How Kolla-Ansible Wallaby is built: entry points, from CLI command to ansible-playbook run, site.yml layout, service role anatomy, custom modules."
tags: [deploy, reconfigure, genconfig, handlers, kolla-set-configs, serial, images, inventory, docker]
remember:
  - "<code>reconfigure</code> is <code>deploy</code>: it re-runs Keystone registration, DB creation and the bootstrap (DB sync) container of most services. <span class=\"ev ev-code\">CODE</span>"
  - "A config change is applied by a full stop/start, never a reload: the restart handler recreates or restarts the container. <span class=\"ev ev-code\">CODE</span>"
  - "The effective stop timeout is 10 s, not the 60 s of <code>docker_graceful_timeout</code>, which is silently ignored. <span class=\"ev ev-code\">CODE</span>"
  - "<code>deploy</code> and <code>reconfigure</code> pull an image only if it is absent locally; a rebuilt image pushed under the same tag takes an explicit <code>pull</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Batching is off by default: <code>ANSIBLE_SERIAL</code> defaults to 0, which means all hosts of a play in one batch. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "How is a configuration change applied to a running container?"
    options: ["The service reloads its configuration inside the container", "By a full stop and start: the container is recreated or restarted", "At the next reboot of the host"]
    answer: 1
    explain: "A config change is applied by a full stop/start, never a reload: the restart handler recreates the container when the image or parameters differ and otherwise restarts it <span class=\"ev ev-code\">CODE</span>."
    see: "43-the-config--check--handler-pattern"
  - q: "A rebuilt image is pushed under the same tag. Does <code>reconfigure</code> use it?"
    options: ["Yes, <code>reconfigure</code> always pulls the images", "No: <code>deploy</code> and <code>reconfigure</code> pull an image only if it is absent locally"]
    answer: 1
    explain: "Using the rebuilt image takes an explicit <code>pull</code> <span class=\"ev ev-code\">CODE</span>."
    see: "6-custom-modules--container-lifecycle-via-kolla_docker"
  - q: "How long does Kolla-Ansible wait when it stops a container?"
    options: ["10 s", "60 s, the value of <code>docker_graceful_timeout</code>", "It does not wait"]
    answer: 0
    explain: "The effective stop timeout is 10 s: the 60 s of <code>docker_graceful_timeout</code> is silently ignored <span class=\"ev ev-code\">CODE</span>."
    see: "6-custom-modules--container-lifecycle-via-kolla_docker"
---

# Repository architecture

This page explains *how the machine is built*: which entry points exist, how a CLI command becomes an
`ansible-playbook` run, how `site.yml` is laid out, what every service role has in common, and which custom modules
actually touch the hosts. The other pages build on the vocabulary defined here.

> [!NOTE]
> **Key answers**
>
> - **`reconfigure` is `deploy`.** Of the 72 roles that have a `reconfigure.yml`, 67 only do `import_tasks: deploy.yml`,
>   so `reconfigure` re-runs Keystone registration, DB creation and the bootstrap (DB sync) container of most services
>   [CODE] ([§4.2](#42-reconfigure-is-deploy)).
> - **A config change is applied by a full stop/start, never a reload.** A changed file, a changed container definition
>   or drift reported by `kolla_set_configs --check` notifies the restart handler, which recreates the container when
>   the image or parameters differ and otherwise restarts it [CODE] ([§4.3](#43-the-config--check--handler-pattern)).
> - **The effective stop timeout is 10 s**, not the 60 s of `docker_graceful_timeout`, which is silently ignored [CODE]
>   ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)).
> - **`deploy` and `reconfigure` pull an image only if it is absent locally** (`start_container`). A rebuilt image
>   pushed under the same tag is not fetched by `deploy` or `reconfigure`; it takes an explicit `pull` [CODE]
>   ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)).
> - **Batching is off by default.** `ANSIBLE_SERIAL` defaults to 0, which means all hosts of a play in one batch, and
>   the wrapper passes `kolla_serial` only for `reconfigure` and `upgrade` [CODE]
>   ([§2](#2-from-cli-to-ansible-playbook)).
> - **`common` runs in a play of its own**, on the `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` hosts: a service
>   tag skips it, and `-t common reconfigure` renders the common configs and restarts what changed [CODE]
>   ([§5.1](#51-the-common-role-and-the-common_run-guard)).

> Scope: the `wallaby-eol` tag of `openstack/kolla-ansible` (HEAD `9090418`). Every path below is relative to the root of
> that checkout; paths prefixed `kolla` or `ansible-base 2.10.17` point into the kolla image repository or the Ansible source.
> The evidence labels **[CODE]** and **[NOT AVAILABLE]** are defined once, in [Evidence
> labels](../start/conventions.md#evidence-labels).

---

## 1. Top-level layout

| Path | What it is | Why it matters for Day 2 |
|---|---|---|
| `tools/kolla-ansible` | Bash wrapper. Maps sub-commands to a playbook plus `-e kolla_action=<action>` | Decides which playbook runs and whether `kolla_serial` is passed ([§2](#2-from-cli-to-ansible-playbook)) |
| `ansible/site.yml` | The main playbook (79 plays once `nova.yml` and `gather-facts.yml` are expanded) | Every `deploy`, `reconfigure`, `upgrade`, `pull`, `stop`, `prechecks`, `genconfig`, `deploy-containers` run goes through it |
| `ansible/gather-facts.yml` | Imported first by `site.yml` | Fact gathering, including the special `--limit` path (see [Compute scaling](compute-scaling-and-performance.md)) |
| `ansible/nova.yml` | Imported by `site.yml:667` | Nova is split into 10 plays (see [Nova deep dive](../components/nova-deep-dive.md)) |
| `ansible/kolla-host.yml` + `roles/baremetal` | `bootstrap-servers` | Installs Docker and changes the host OS. Can restart the Docker daemon |
| `ansible/destroy.yml`, `prune-images.yml`, `mariadb_backup.yml`, `mariadb_recovery.yml`, `post-deploy.yml`, `certificates.yml`, `bifrost.yml` | Single-purpose playbooks | See [Operations](../operations/index.md) |
| `ansible/roles/` | 81 roles, none with a `meta/` directory: `common` is a play of its own, not a dependency (in Ussuri, 68 of 85 roles had a `common` meta-dependency). Wallaby removes `karbor`, `qinling` and `searchlight` and adds `hacluster` | [§4](#4-anatomy-of-a-service-role) and [§5](#5-shared-helper-roles) |
| `ansible/group_vars/all.yml` | 1,274 lines of defaults (every `enable_*`, ports, transport URLs, Docker options) | Lowest-priority defaults. `globals.yml` overrides them |
| `ansible/inventory/{all-in-one,multinode}` | Example inventories that define 227 groups each, among them the `common` group and its children `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` | Group membership drives where every container runs |
| `ansible/library/` | Custom modules: `kolla_docker`, `kolla_toolbox`, `kolla_container_facts`, `bslurp` | Main Docker interface: the service roles' container lifecycle goes through `kolla_docker`. Many role tasks also run `docker exec`/`docker inspect` directly ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)) |
| `ansible/action_plugins/` | `merge_configs` (INI merge) and `merge_yaml` | How `/etc/kolla/config` overrides are merged ([§7](#7-configuration-generation-and-overrides)) |
| `ansible/filter_plugins/`, `kolla_ansible/*.py` | Jinja filters: `service_enabled_and_mapped_to_host`, `kolla_address`, `extract_cell`, `customise_fluentd`, … | Decide placement of a service on a host ([§4.4](#44-containers-and-placement)) |
| `etc/kolla/globals.yml`, `etc/kolla/passwords.yml` | Templates copied to `/etc/kolla/` by the operator | `globals.yml` is passed as **extra-vars** ([§2.1](#21-variable-precedence-that-matters)) |
| `tools/cleanup-*`, `tools/kolla-libvirt-guests.service`, `tools/virt-guest-shutdown.target` | Host utilities | `cleanup-host` deletes network namespaces and links (see [Risk register](../risk/risk-register.md)) |
| `doc/source/` | Documentation (`ansible-tuning.rst`, `bootstrap-servers.rst`, …) | Used only to cross-check, never as the source of truth |

No `ansible.cfg` is shipped for operators [CODE, [fact sheet E
§12](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#12-ansible-configuration-and-documented-tuning)]. Forks,
pipelining, fact caching and SSH settings come from whatever `ansible.cfg` or environment the operator provides.

---

## 2. From CLI to `ansible-playbook`

`tools/kolla-ansible` builds a single command line (`tools/kolla-ansible:515-519`). Since Victoria, every `*.yml` file
of `/etc/kolla/globals.d` is passed as extra-vars after `globals.yml` and before `passwords.yml`:

```bash
GLOBALS_DIR="${CONFIG_DIR}/globals.d"
EXTRA_GLOBALS=$(find ${GLOBALS_DIR} -maxdepth 1 -type f -name '*.yml' -printf ' -e @%p' 2>/dev/null)
CONFIG_OPTS="-e @${CONFIG_DIR}/globals.yml ${EXTRA_GLOBALS} -e @${PASSWORDS_FILE} -e CONFIG_DIR=${CONFIG_DIR}"
CMD="ansible-playbook -i $INVENTORY $CONFIG_OPTS $EXTRA_OPTS $PLAYBOOK $VERBOSITY"
```

| Command | Playbook | Extra vars added | `kolla_serial` passed? | Evidence |
|---|---|---|---|---|
| `prechecks` | `site.yml` | `kolla_action=precheck` | no | `tools/kolla-ansible:379-382` |
| `check` | `site.yml` | `kolla_action=check` | no | `:383-386` |
| `bootstrap-servers` | `kolla-host.yml` | `kolla_action=bootstrap-servers` | no (the playbook has its own `serial: kolla_serial`) | `:421-425` |
| `deploy` | `site.yml` | `kolla_action=deploy` | **no** | `:426-429` |
| `deploy-containers` | `site.yml` | `kolla_action=deploy-containers` | no | `:435-438` |
| `pull` | `site.yml` | `kolla_action=pull` | no | `:448-451` |
| `upgrade` | `site.yml` | `kolla_action=upgrade -e kolla_serial=${ANSIBLE_SERIAL}` | **yes** | `:452-455` |
| `reconfigure` | `site.yml` | `kolla_action=reconfigure -e kolla_serial=${ANSIBLE_SERIAL}` | **yes** | `:461-464` |
| `genconfig` | `site.yml` | `kolla_action=config` | no | `:486-489` |
| `stop` | `site.yml` | `kolla_action=stop` (needs `--yes-i-really-really-mean-it`) | no | `:465-477` |
| `destroy` | `destroy.yml` | (needs `--yes-i-really-really-mean-it`) | no | `:402-420` |
| `mariadb_recovery` | `mariadb_recovery.yml` | `kolla_action=deploy` | no | `:387-391` |
| `mariadb_backup` | `mariadb_backup.yml` | `kolla_action=backup` | no | `:392-396` |
| `certificates`, `octavia-certificates` | `certificates.yml`, `octavia-certificates.yml` | – | no | `:478-485` |
| `post-deploy` | `post-deploy.yml` | – | no | `:444-447` |
| `chrony-cleanup` (new in Wallaby) | `chrony-cleanup.yml` | – (removes the chrony container where `enable_chrony` is false) | no | `:502-504` |
| `prune-images` | `prune-images.yml` | (needs `--yes-i-really-really-mean-it`) | no | `:490-501` |

Consequences [CODE]:

- **`ANSIBLE_SERIAL` defaults to 0** (`tools/kolla-ansible:243-245`), which means *all hosts of a play in one batch*.
  The comment there reads "Serial is not recommended and disabled by default".
- **`kolla_serial` is overridden for `reconfigure` and `upgrade`.** The wrapper appends
  `-e kolla_serial=${ANSIBLE_SERIAL}` *after* the user's `-e` options. For those two commands a user-supplied
  `-e kolla_serial=N` is therefore silently replaced by `ANSIBLE_SERIAL`. Use the environment variable instead ([fact
  sheet E §11](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#11-toolskolla-ansible-cli)).
- **Other commands default to 0.** For `deploy` and the rest, `kolla_serial` is not passed, and the plays fall back
  to `kolla_serial|default("0")`.
- **`--tags`, `--skip-tags`, `--limit` and `--forks` pass straight through** (`:260-268`, `:324-332`). New in Wallaby:
  `--check`/`-C` and `--diff`/`-D` are options of the wrapper and become `ansible-playbook --check` and `--diff`
  (`:270-278`). `EXTRA_OPTS` from the environment is passed through as well, which is the only way to reach
  `--list-tasks` or `--list-hosts` through the wrapper. `kolla_docker` declares no check-mode support, so a `--check`
  run skips every container task ([Tags §2.1](../risk/tags.md)).
- **Bug: `--ask-vault-pass`.** The branch sets `VERBOSITY="$EXTRA_OPTS --ask-vault-pass"` (`:339-342`), which
  duplicates all options seen so far and drops earlier `-v` flags.

### 2.1 Variable precedence that matters

`globals.yml` and `passwords.yml` are passed with `-e @file`. That is **extra-vars, the highest precedence in Ansible**:
Ansible merges role defaults first, group vars and host vars later, and extra-vars last (ansible-base 2.10.17
`lib/ansible/vars/manager.py:204-224,294-306,417-418`). Consequences [CODE]:

- A value in `globals.yml` cannot be overridden per host or per group in the inventory. Per-host variation
  must come from variables that are *not* set in `globals.yml`. Inventory `host_vars` override role defaults and
  `group_vars/all.yml`, but not extra-vars.
- Anything placed in `globals.yml` applies to **every play and every host**. This is why "global" switches such as
  `enable_barbican`, `openstack_tag` or `nova_compute_virt_type` have fleet-wide effects (see
  [Operations](../operations/index.md)).

---

## 3. Anatomy of `site.yml`

```mermaid
flowchart TB
  subgraph pre["Always-run plays (tag: always)"]
    GF1["gather-facts.yml play 1<br/>setup on all hosts<br/>(skipped if facts cached)"] --> GF2["gather-facts.yml play 2<br/>delegated setup when --limit is used"]
    GF2 --> GB["Group hosts based on configuration<br/>group_by: kolla_action_*,<br/>enable_&lt;svc&gt;_True/False"]
  end
  GB --> PRE["Apply role prechecks<br/>(hosts: kolla_action_precheck)"]
  PRE --> COM["Apply role common<br/>(hosts: cron, fluentd, kolla-logs, kolla-toolbox; tag: common)"]
  COM --> INFRA["chrony (off by default) → haproxy(+44 loadbalancer includes) → collectd → zookeeper → influxdb<br/>→ telegraf → redis → mariadb → memcached → prometheus → iscsi → multipathd<br/>→ rabbitmq → outward rabbitmq → qdrouterd → etcd"]
  INFRA --> CP1["keystone → elasticsearch → kibana → kafka → storm → swift → glance → ironic → cinder → placement"]
  CP1 --> NOVA["nova.yml (10 plays)"]
  NOVA --> NET["openvswitch | ovs-dpdk → ovn → neutron → kuryr"]
  NET --> CP2["hacluster → heat → horizon → murano → solum → magnum → mistral → sahara → panko → manila<br/>→ gnocchi → ceilometer → monasca → aodh → barbican → cyborg → tempest → designate → rally<br/>→ vmtp → trove → watcher → grafana → cloudkitty → freezer → senlin → tacker → octavia<br/>→ zun → skydive → vitrage → blazar → masakari"]
```

Facts about the structure [CODE, `ansible/site.yml`]:

1. **One play per service, in a fixed order.** There is no dependency resolver. The deployment order *is* the order of
   plays in `site.yml` (see [Execution flow](deployment-execution-flow.md)). The only exception is the haproxy play
   (`site.yml:119-360`): it runs *before* the services it fronts, and configures all of their frontends in one place.
2. **The "group by configuration" optimisation.** The play at `site.yml:7-85` puts every host into groups such as
   `enable_nova_True`. Every service play then intersects its host list with `&enable_<svc>_True`, for example
   `hosts: [compute, …, '&enable_nova_True']`. If a service is disabled, the play matches no host and Ansible skips
   it entirely, which avoids evaluating hundreds of `when:` clauses per host. The NOTE at `site.yml:4-6` says this
   exists because "in large environments, even tasks that are skipped can take a significant amount of time".
3. **Serial and tags differ between plays.** Almost every play has `serial: '{{ kolla_serial|default("0") }}'`.
   - **Exceptions with no `serial` key:** the setup plays `Group hosts based on configuration` and `Apply role
     prechecks` (`site.yml:7-92`; the Victoria `Check CentOS variant` play is gone), plus `mariadb` (`site.yml:417-425`), `rabbitmq` and
     `outward rabbitmq` (`:481-518`). The clustering logic of the last three needs all members in one batch. Rolling
     behaviour is implemented *inside* their handlers instead ([fact sheet B
     §1–2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#1-mariadb-ansiblerolesmariadb)).
   - **Bug: `cyborg` (`:948`)** uses `serial|default("0")`, not `kolla_serial`, so `ANSIBLE_SERIAL` has no effect on
     cyborg.
   - **Tag placement varies:**
     - Most plays tag the *role*, e.g. `roles: - { role: glance, tags: glance }` (`site.yml:621-622`).
     - The common and haproxy plays and all `nova.yml` plays put tags at *play* level.
     - `memcached` has two tags, `[memcache, memcached]` (`site.yml:435`).
     - The `prechecks` play has no tag at all.
4. **`common` is a play of its own.** No role has a `meta/` directory in Wallaby, so no role pulls `common` in;
   the `Apply role common` play (`site.yml:94-105`) runs it once, before the infrastructure plays, on the `cron`,
   `fluentd`, `kolla-logs` and `kolla-toolbox` hosts ([§5.1](#51-the-common-role-and-the-common_run-guard)). In
   Ussuri, 68 roles declared `dependencies: - { role: common }`.

The complete table of 79 plays (hosts, tags, serial) is generated from the source in [Generated inventory
§1](../reference/generated-inventory.md#1-plays-executed-by-siteyml-in-order).

---

## 4. Anatomy of a service role

Every service role follows the same skeleton. `nova` is a typical example:

```text
roles/<svc>/
  defaults/main.yml      <svc>_services dict (containers), images, volumes, ks users/endpoints, ports
  vars/main.yml          project_name (and, for nova-cell, kolla_role_name)
  handlers/main.yml      "Restart <service-key> container" handlers (kolla_docker recreate_or_restart_container)
  tasks/main.yml         - include_tasks: "{{ kolla_action }}.yml"          <-- dynamic dispatch
  tasks/deploy.yml       register.yml → config.yml → check-containers.yml → bootstrap.yml → flush_handlers
  tasks/reconfigure.yml  - import_tasks: deploy.yml                          <-- reconfigure == deploy
  tasks/upgrade.yml      service-specific (stop/rolling, DB migrations, check-containers, flush)
  tasks/deploy-containers.yml  - import_tasks: check-containers.yml
  tasks/pull.yml         import_role: service-images-pull
  tasks/stop.yml         import_role: service-stop
  tasks/precheck.yml     import_role: service-precheck + port checks
  tasks/check.yml        (usually empty)
  tasks/config.yml       (also run alone for kolla_action=config, i.e. `genconfig`)
  tasks/loadbalancer.yml import_role: haproxy-config (tags: always)  <-- called from the haproxy play
  templates/             <service>.json.j2 (kolla_set_configs manifest), <svc>.conf.j2, …
```

### 4.1 `kolla_action` dispatch

`tasks/main.yml` is a **dynamic** `include_tasks: "{{ kolla_action }}.yml"`. Two consequences follow [CODE]:

- **`--list-tasks` is blind to role internals.** It shows only the `include_tasks` placeholder of every role
  ([list-tasks-nova.txt](../reference/listings/list-tasks-nova.txt), e.g. lines 219-225): the listing walks the compiled
  play and does not load dynamically included files (ansible-base 2.10.17 `lib/ansible/cli/playbook.py:160-183`). You cannot
  use `--list-tasks` to see what a tag will do in Kolla-Ansible.
- **Tags reach the role's tasks only through inheritance.** The included tasks inherit the *role and play* tags (e.g.
  `nova`), not tags written on the `include_tasks` statement itself (see [Tags
  §2](../risk/tags.md#2-ansible-210-semantics-that-kolla-relies-on)). An include is not statically loaded, so the block
  of included tasks skips the include's tags and inherits those of the role and the play (ansible
  2.10.17 `lib/ansible/playbook/task_include.py:56`, `lib/ansible/playbook/block.py:311-314,329-360`).

### 4.2 `reconfigure` is `deploy`

Of the 69 roles that have a `reconfigure.yml`, 67 only do `import_tasks: deploy.yml` (the `congress`, `mongodb` and
`nova-hyperv` roles of Ussuri are removed). `swift` and `bifrost` have their own reconfigure logic: swift fails if a
container is down, runs `kolla_set_configs --check` and restarts only drifted containers
(`roles/swift/tasks/reconfigure.yml`).

The bifrost copy cannot work and no `kolla-ansible` command runs it: it uses a group and a container named
`bifrost-deploy`, but the container is `bifrost_deploy`, which runs `/sbin/init` with no `config.json`
(`roles/bifrost/tasks/reconfigure.yml:2-23`, `start.yml:8`).

See the generated column "reconf→deploy" in [Generated inventory
§3](../reference/generated-inventory.md#3-role-task-structure-handlers-and-helper-role-usage). So `reconfigure` re-runs
Keystone registration, DB creation and the **bootstrap (DB sync) container** of most services, exactly like `deploy`
[CODE] (e.g. `roles/glance/tasks/reconfigure.yml:2`, `roles/glance/tasks/deploy.yml:2-12`). The only built-in
differences between `deploy` and `reconfigure` are:

- **`kolla_serial`** is passed from `ANSIBLE_SERIAL` ([§2](#2-from-cli-to-ansible-playbook)).
- **A few `when: kolla_action == ...` conditions.** Neutron is no longer one of them: in Ussuri its DB-sync container
  ran only on `deploy`, but in Wallaby `bootstrap_neutron` has no `when:` (`roles/neutron/tasks/bootstrap_service.yml:1-21`,
  imported by `roles/neutron/tasks/bootstrap.yml:36`), so `reconfigure` runs it too, with the enabled subprojects in
  `NEUTRON_BOOTSTRAP_SERVICES` (`roles/neutron/defaults/main.yml:610`). Nova's bootstrap plays run on both `deploy` and
  `reconfigure` (`ansible/nova.yml:49-51,85-87`).

### 4.3 The config → check → handler pattern

This is the heart of Day-2 behaviour:

```mermaid
sequenceDiagram
  autonumber
  participant DH as Deploy host (ansible-playbook)
  participant H as Target host
  participant C as Container
  DH->>DH: render template / merge_configs locally (Jinja + INI merge)
  DH->>H: copy module: compare checksum of /etc/kolla/<svc>/<file>
  alt content differs
    DH->>H: write file (changed) → notify "Restart <svc> container"
  end
  DH->>H: kolla_docker compare_container (check-containers.yml)
  H->>C: docker inspect (image id/tag, volumes, env, privileged, pid/ipc, dimensions, labels, command, healthcheck, state)
  H->>C: docker exec kolla_set_configs --check (config drift between /var/lib/kolla/config_files and live files)
  alt differs or drift
    DH-->>DH: notify "Restart <svc> container"
  end
  Note over DH,H: meta: flush_handlers (end of deploy.yml) or end of play
  DH->>H: handler: kolla_docker recreate_or_restart_container
  alt image or container params differ
    H->>C: pull image if absent → docker stop (10 s, see §6) → rm → create → start  (RECREATE)
  else only config changed (COPY_ALWAYS)
    H->>C: docker stop (10 s, see §6) → docker start  (RESTART)
  end
```

- **Files are rendered on the deploy host and copied.** The `template` and `merge_configs` steps render on the deploy
  host, then the `copy` logic compares checksums on the target. So *every* config task costs one SSH round trip per host
  per item, even when nothing changes (see [Compute scaling](compute-scaling-and-performance.md)).
- **Two independent triggers lead to the same handler.** A changed file notifies directly. The `compare_container`
  task (`ansible/library/kolla_docker.py:354-381`) also notifies when:
  - the container's definition differs (image ID or tag, volumes, environment, privileged, pid/ipc, dimensions,
    labels, command, state, since Victoria the healthcheck, and, new in Wallaby, the cgroup namespace mode and the
    tmpfs mounts: `kolla_docker.py:372-373,380,603-625`); or
  - **`kolla_set_configs --check`** inside the running container reports drift (`kolla_docker.py:267,627-662`).

  The second path means a config file changed by an earlier `genconfig`, or by hand, will still restart the container
  on the next `deploy`/`reconfigure`/`deploy-containers` [CODE].
- **Restart and recreate are both full stop/start cycles.** A config change is applied only by stopping and starting
  the container; `kolla_docker` has no reload action. The only signal Kolla-Ansible sends to a running service is
  SIGHUP to `nova_scheduler` (cell-cache refresh). It is sent only on a `deploy`/`reconfigure` that runs the `nova`,
  `nova-api` or `nova-refresh-scheduler-cell-cache` tag (or no tag) and whose `--limit`, if any, includes the
  `nova-scheduler` hosts (`roles/nova/tasks/refresh_scheduler_cell_cache.yml:10`, `ansible/nova.yml:140-156`). It
  loads no new config files. The handler calls `recreate_or_restart_container` (`kolla_docker.py:889-911`):
  - **recreate** when the image or parameters differ;
  - otherwise **restart** (`dc.stop(timeout=graceful_timeout)` then `dc.start`, `:1065-1077`).

  The effective stop timeout is **10 s**, not the 60 s of `docker_graceful_timeout`
  ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)).
- **Handlers run in definition order, on every notified host of the batch at once.** Unless `kolla_serial` is set,
  "Restart nova-compute container" restarts nova_compute on all notified computes in the same step [CODE: ansible
  2.10.17 `lib/ansible/plugins/strategy/__init__.py:992-999` walks the play's handlers in order; `:1032-1048` queues
  one handler on every notified host, then waits for all of them].

### 4.4 Containers and placement

Each role's `defaults/main.yml` defines a `<role>_services` dict with an entry per container. The fields are
`container_name`, `group` *or* `host_in_groups`, `enabled`, `image`, `volumes`, `dimensions`, `privileged`,
`pid_mode`/`ipc_mode`, `haproxy`, `healthcheck` (since Victoria for glance, heat, horizon, keystone, neutron, nova,
nova-cell and placement; in Wallaby also for haproxy, memcached, openvswitch, rabbitmq, cinder, barbican, octavia,
manila and most other OpenStack roles: 34 roles in all) and, new in Wallaby, `cgroupns_mode` and `tmpfs` where a role
sets them (`nova_libvirt`, `cinder_volume`). The filter `service_enabled_and_mapped_to_host`
(`kolla_ansible/filters.py:42-79`) decides placement:

- `host_in_groups` (a per-host boolean expression) wins over `group`.
- `group: all` means every host.

All 194 container definitions are listed in [Generated inventory
§2](../reference/generated-inventory.md#2-containers-defined-by-each-role-role_services-in-defaultsmainyml).

---

## 5. Shared helper roles

| Role | Used by | What it does | Scope |
|---|---|---|---|
| `common` | its own play, `site.yml:94-105` (no role depends on it) | Deploys `fluentd`, `kolla_toolbox`, `cron` on the hosts of the `fluentd`, `kolla-toolbox` and `cron` groups. Renders `td-agent.conf` and `logrotate.conf` | Once per host per run, in the common play; only runs with no tag or with `-t common` |
| `service-ks-register` | 36 roles | Creates the Keystone service, endpoints, project, user, role and grants through `kolla_toolbox` | `run_once`: once per play, or once per batch when `kolla_serial` is set (`roles/service-ks-register/tasks/main.yml:125-126`) |
| `service-rabbitmq` | nova-cell only (`roles/nova-cell/tasks/rabbitmq.yml`, imported from `bootstrap.yml`) | Creates RabbitMQ vhost and user through `kolla_toolbox`, delegated to the first host of the cell's RPC (or notify) RabbitMQ group | once per cell, on the cell's first nova-conductor host (the notify pass only when its group or users differ from RPC) |
| `service-images-pull` | every role's `pull.yml` | `kolla_docker pull_image` for every enabled container mapped to the host | per host × per container |
| `service-stop` | every role's `stop.yml` | `kolla_docker stop_container`, honouring `skip_stop_containers` | per host × per container |
| `service-precheck` | every role's `precheck.yml` | Validates that the inventory groups exist; in Wallaby for every service of the role, enabled or not (the `service.enabled` filter is gone) | per host |
| `service-cert-copy` | `copy-certs.yml` of 47 roles | Copies the CA (and backend certs) into each service config dir when `kolla_copy_ca_into_containers` is set; new in Wallaby, skipped when `kolla_externally_managed_cert` is true | per host × per service |
| `haproxy-config` | every role's `loadbalancer.yml` | Renders `/etc/kolla/haproxy/services.d/<svc>*.cfg` | per haproxy host |
| `module-load` | nova-cell, neutron, openvswitch, haproxy, ironic (`iscsi_tcp`), iscsi (`configfs`), multipathd (`dm-multipath`) | `modprobe` and persistence in `/etc/modules-load.d` | per host |

### 5.1 The `common` role and the `common_run` guard

The guard no longer exists in Wallaby. `roles/common/tasks/main.yml:1-2` is only:

```yaml
- include_tasks: "{{ kolla_action }}.yml"
```

No file in `ansible/` or `tools/` mentions `common_run`, `roles/common/defaults/main.yml` starts directly with
`common_services`, and no role has a `meta/` directory any more [CODE]. What replaced it:

- **`common` runs in one play of its own** (`site.yml:94-105`: hosts `cron`, `fluentd`, `kolla-logs`,
  `kolla-toolbox`; `serial: kolla_serial`; play tag `common`). It runs after the prechecks play and before the
  `chrony` and `haproxy` plays and every service play, on every host of those groups, once per run
  ([list-tags-site.txt](../reference/listings/list-tags-site.txt): play #5).
- **The common containers have their own groups.** `fluentd`, `kolla_toolbox` and `cron` are placed by the groups
  `fluentd`, `kolla-toolbox` and `cron` (`roles/common/defaults/main.yml:2-31`), which the example inventories make
  children of a new `common` group (`ansible/inventory/multinode:48-53,268-279`). A host that is in none of these groups
  gets no common container. An inventory carried over from Ussuri has none of these groups; what a run does with it is
  [NOT AVAILABLE] (to be confirmed by the community).
- **`-t common` selects that play and nothing else.** The included tasks inherit the play tag `common` (ansible-base 2.10.17
  `lib/ansible/playbook/block.py:329-360`, `lib/ansible/plugins/strategy/linear.py:373`), so `-t common reconfigure`
  renders the common configs and restarts what changed [CODE]. The Ussuri behaviour, where it rendered and restarted
  nothing ([F2](../reference/findings.md#f2)), is gone.
- **Service tags no longer drag `common` in.** Without the meta dependencies, `-t nova` (or any service tag) skips the
  common play, which carries only `common`
  [CODE; [list-tasks-nova.txt](../reference/listings/list-tasks-nova.txt): the nova plays list no common task]. The
  Ussuri behaviour, where `-t nova` ran the whole `common` role on every nova host, computes included, is gone.
- **`fluentd` and `cron` configs are global.** `td-agent.conf` (inputs per enabled service) and `logrotate.conf` are
  rendered from the **global** `enable_*` flags (`roles/common/tasks/config.yml:109-243`). Enabling a service listed in
  `fluentd_input_openstack_services` (`roles/common/defaults/main.yml:127-199`) and/or `cron_logrotate_services`
  (`roles/common/tasks/config.yml:170-234`), such as nova, neutron or barbican, changes `td-agent.conf` and/or
  `logrotate.conf` on *every* host. Services only in the logrotate list (e.g. chrony, mariadb, rabbitmq, placement,
  prometheus, zun, vitrage) change only `logrotate.conf`, and some flags change neither file (e.g. `enable_redis`,
  `enable_memcached`, `enable_ovn`).

  Since `common` no longer runs with a service tag, enabling a service with `-t <svc> deploy` does **not** update
  these files; they change on the next run that executes the common play (a full run or `-t common`). That run
  restarts the container whose file changed (`fluentd` and/or `cron`). Through loop-notify on the looped
  `Check common containers` task (`roles/common/tasks/check-containers.yml:2-17`) it also restarts the other common
  containers (`kolla_toolbox`, plus `fluentd` or `cron` when only one of the two files changed), although their config
  did not change [CODE: when any item of a looped task changes, Ansible notifies the handlers of every item that was not
  skipped, ansible-base 2.10.17 `lib/ansible/executor/task_executor.py:129-132,547-549,793-794`,
  `lib/ansible/plugins/strategy/__init__.py:615-625`].

---

## 6. Custom modules — container lifecycle via `kolla_docker`

| Module | Purpose | Key behaviour (evidence) |
|---|---|---|
| `kolla_docker` (`ansible/library/kolla_docker.py`, 1,254 lines) | Every container lifecycle operation of the service roles | Actions: `compare_container`, `compare_image`, `create_volume`, `ensure_image`, `get_container_env`, `get_container_state`, `pull_image`, `recreate_or_restart_container`, `remove_container`, `remove_image`, `remove_volume`, `restart_container`, `start_container`, `stop_container`, `stop_and_remove_container`. Uses host networking (`build_host_config`). `restart_policy` defaults from `docker_restart_policy: unless-stopped`, and is **not compared** (FIXME at `:21`). |
| `kolla_toolbox` (`library/kolla_toolbox.py`) | Runs an Ansible module *inside* the `kolla_toolbox` container (`docker exec … ansible localhost -m <module>`) | Used for MySQL, Keystone (`os_*`) and RabbitMQ (`rabbitmq_user/vhost`) operations. Needs a running `kolla_toolbox` on the target |
| `kolla_container_facts` | Returns the running containers by name | Used by prechecks and upgrade logic |
| `bslurp` | Single-shot file transfer between hosts: reads a whole file (zlib + base64) and writes it out on other hosts with sha1/sha256 checks | Ships in `ansible/library/` but no Wallaby playbook or role calls it. Swift rings are copied with `copy` from `{{ node_custom_config }}/swift` (`roles/swift/tasks/config.yml:183-197`). Fernet keys are distributed by `fernet-push.sh`, run with `docker exec` in the keystone_fernet container (`roles/keystone/tasks/distribute_fernet.yml:14`) |

These modules are not the only Docker interface. Many role tasks call the docker CLI directly through
`command`/`shell`: `docker exec` for `fernet-push.sh`, `ovs-vsctl` (Open vSwitch `system-id`; the OVN chassis settings
moved to `kolla_toolbox` in Wallaby), `kolla_set_configs --check` (swift, bifrost) and
the `mysql`/`rabbitmqctl` calls of the MariaDB and RabbitMQ roles, and `docker inspect` plus `kill -HUP` for
`nova_scheduler`. The `common` role also uses Ansible's upstream `docker_image_info` module
(`roles/common/tasks/config.yml:44`). Outside the service roles, `destroy` stops and removes containers with the
`tools/cleanup-containers` script (`roles/destroy/tasks/cleanup_containers.yml:3`), `prune-images` uses the upstream
`docker_prune` module, and `bootstrap-servers` runs `docker start` on the previously running containers after a
Docker engine upgrade (`roles/baremetal/tasks/install.yml:138-139`) [CODE]. With Ansible 2.10, `docker_image_info` and
`docker_prune` are no longer in ansible-base: they are redirected to the `community.general` collection
(ansible-base 2.10.17 `lib/ansible/config/ansible_builtin_runtime.yml:733-734,745-746`), which the full `ansible` 2.10
package bundles and ansible-base 2.10.17 does not contain, so their source is not part of this study [NOT AVAILABLE]. Kolla-Ansible's `requirements.txt` does not pin Ansible.

How `kolla_docker` decides [CODE]:

- **`start_container`** pulls the image **only if it is absent locally** (`kolla_docker.py:913-916`). A rebuilt image
  pushed under the same tag is therefore *not* fetched by `deploy` or `reconfigure`. It takes an explicit `pull`
  (`kolla-ansible pull`) to download it, after which `compare_image` sees a new image ID and recreates the container
  [CODE] (`kolla_docker.py:354-381,889-911`).
- **`compare_image` compares image ID and tag**, using the local image for that reference (`:449-464`).
- **`pull_image` reports changed only if the local image ID changed** (`:683-717`).
- **`docker_graceful_timeout` and `docker_client_timeout` are silently ignored.**
  - `generate_module()` starts from `common_options` (= `docker_common_options`, which carries
    `graceful_timeout: 60` and `client_timeout: {{ docker_client_timeout }}`, `group_vars/all.yml:153-163`). It then
    overwrites every key whose module parameter is not `None` (`kolla_docker.py:1214-1224`).
  - `graceful_timeout` has `default=10` and `client_timeout` has `default=120` in the argument spec
    (`kolla_docker.py:1167,1188`), so the module defaults always win.
  - Handlers pass `common_options` but no `graceful_timeout` (e.g. `roles/nova-cell/handlers/main.yml:131-148`), and
    no file under `ansible/roles/` sets `graceful_timeout`. The effective value is therefore the module default of
    10, which `stop_container` and `restart_container` pass to `dc.stop` (`kolla_docker.py:1044-1057,1065-1077`).
  - Practical effect: **every `docker stop` issued through `kolla_docker` in Wallaby SIGKILLs a container still
    running 10 s after SIGTERM**. This holds for handler restarts, recreates and `stop`. The release note
    `docker-stop-timeout-c8089f6bf92d6c28.yaml` claims the default was raised to 60 s; it has no effect. A service
    needing a longer graceful shutdown (in-flight image uploads, cinder copies, heat-engine) is killed after 10 s.
    [CODE; the SIGTERM-then-SIGKILL meaning of the timeout is kolla-ansible's own comment,
    `ansible/group_vars/all.yml:149`: "Timeout after Docker sends SIGTERM before sending SIGKILL."]

---

## 7. Configuration generation and overrides

1. **INI files go through `merge_configs`.** `merge_configs` (`ansible/action_plugins/merge_configs.py`) renders each
   listed source as a Jinja template *on the deploy host*, merges them as INI (later sources win), then calls the
   `copy` action. For nova-compute the sources are (`roles/nova-cell/tasks/config.yml:56-68`):
   `templates/nova.conf.j2` → `/etc/kolla/config/global.conf` → `/etc/kolla/config/nova.conf` →
   `/etc/kolla/config/nova/nova-compute.conf` → `/etc/kolla/config/nova/<inventory_hostname>/nova.conf`.
2. **Overrides are scoped by file location.** Putting a value into `/etc/kolla/config/nova.conf` affects **every nova
   container on every host** (nova-api, scheduler, conductor, novncproxy and every nova-compute). The content of
   `/etc/kolla/config/nova/nova-compute.conf` is merged only into nova-compute's `nova.conf`, so the control-plane
   nova services are untouched [CODE: the `nova` and `nova-cell` roles each merge `nova/<service>.conf` only into
   that service's own `nova.conf`, `roles/nova/tasks/config.yml:51-69`, `roles/nova-cell/tasks/config.yml:56-75`,
   `roles/nova/defaults/main.yml:2-55`]. Operationally, `-t nova reconfigure`
   after changing it still restarts `nova_compute`, `nova_libvirt` and `nova_ssh` on every compute host [CODE]. The
   changed file makes `kolla_set_configs --check` report drift in `nova_compute` (`kolla_docker.py:627-662`). libvirt
   and ssh restart through loop-notify in the looped "Check nova-cell containers" task
   (`roles/nova-cell/tasks/check-containers.yml:2-22`, handlers `roles/nova-cell/handlers/main.yml:74-148`; Ansible
   lines in [§5.1](#51-the-common-role-and-the-common_run-guard)), not because their config changed. In Wallaby every
   one of them also carries a healthcheck, which is part of the comparison
   (`roles/nova-cell/tasks/check-containers.yml:16`).
3. **The Ussuri `ml2_conf.ini` leak is gone.** In Ussuri, Neutron's `openvswitch_agent.ini` and
   `linuxbridge_agent.ini` also merged `/etc/kolla/config/neutron/ml2_conf.ini` ("TODO(mnasiadka): Remove in V"). In
   Wallaby they merge only the agent template and the agent's own override files
   (`roles/neutron/tasks/config.yml:184-199`), so a change meant for `neutron-server` no longer restarts
   `neutron_openvswitch_agent`, and an agent setting that an operator kept in `ml2_conf.ini` no longer reaches the
   agents [CODE].
4. **The container receives its config through a manifest.** The `config.json` (rendered from `<service>.json.j2`) tells
   `kolla_set_configs`, inside the image, which files to copy from `/var/lib/kolla/config_files` (bind-mounted from
   `/etc/kolla/<service>/`) to their final location. It also names the command to start. With `config_strategy:
   COPY_ALWAYS` (`group_vars/all.yml:43`) the copy happens at every container start. That is why a restart is enough to
   apply a changed or added config file, and why Kolla-Ansible never applies config by reloading a service.

   A restart does not apply a removal [CODE]. `kolla_set_configs` rewrites only the destinations listed in the current
   `config.json` and skips an optional entry whose source is missing (kolla
   `docker/base/set_configs.py:137-150,297-302`). A file whose entry was dropped (e.g. a removed Keystone policy file,
   `roles/keystone/templates/keystone.json.j2:31-37`), or whose optional source is gone, keeps its old copy in the
   container until the container is recreated, or even after that when the destination is on a named volume (e.g.
   nova-compute's SASL `auth.conf` under `/var/lib/nova`), and `kolla_set_configs --check` does not flag it
   (`set_configs.py:219-222,403-406`). Deleting a custom file such as `/etc/kolla/config/keystone/keystone-paste.ini`
   also leaves its rendered copy in `/etc/kolla/keystone/` (`roles/keystone/tasks/config.yml:169-191`), which is copied
   in again even after a recreate.

   The image-side start path and `--check` are described in [Kolla images
   §2-§3](kolla-images.md#2-start-path-common-to-every-image).

---

## 8. Inventory model

- **Groups are mostly aliases of a few physical groups.** The physical groups are `control`, `network`, `compute`,
  `storage`, `monitoring` and `deployment` (`ansible/inventory/multinode`). Service groups are defined as children.
  Examples:
  - `[nova-api:children] nova`, `[nova:children] control`.
  - `[haproxy:children] network`. In the Wallaby example inventory, HAProxy and keepalived sit on the **network**
    nodes.
  - `[openvswitch:children] network, compute, manila-share`.
- **Groups that include `compute` in the example inventory** (33 in total):
  - `compute` itself and the groups that list it directly as a child: `baremetal`, `openvswitch`, `cyborg`,
    `neutron-ovn-metadata-agent`, `iscsid`, `multipathd`, `chrony`, `collectd`, `telegraf`, `monasca-agent`,
    `ceilometer-compute`, `ceilometer-ipmi`, `cyborg-agent`, `zun-compute`, `zun-cni-daemon`, `skydive-agent`,
    `prometheus-node-exporter`, `prometheus-cadvisor`, `masakari-instancemonitor` (the Victoria `masakari-monitors`
    group is split in Wallaby), `hacluster-remote` (new in Wallaby), `ovn-controller-compute`, and the `common` group.
  - Through nesting: `cyborg-api` and `cyborg-conductor` (children of `cyborg`, which is control + compute, so they
    also land on compute hosts), `monasca-agent-collector`, `monasca-agent-forwarder` and `monasca-agent-statsd` (via
    `monasca-agent`), `ovn-controller` (via `ovn-controller-compute`), and `cron`, `fluentd`, `kolla-logs` and
    `kolla-toolbox` (via `common`).
- **The neutron play also targets every compute host.** It lists `compute` and `manila-share` explicitly
  (`site.yml:705-724`); the agents' `host_in_groups` decides what lands there.
- **Inventory order is semantically significant** [CODE]. `groups['<grp>'][0]` is the target of almost every
  `run_once`/`delegate_to` bootstrap step. Examples: `groups['nova-conductor'][0]` for cell creation and compute
  discovery; `groups['glance-api'][0]` as the only glance host with the default file backend ([fact sheet
  C](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md)). Other index-sensitive logic:
  - keepalived priority is the index in `groups['haproxy']` ([fact sheet A
    §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour) C);
  - MariaDB restart waves use the index modulo 4 ([fact sheet B §1.5][sheet-b-15]).

## Related

- [Tags](../risk/tags.md) (how tags select this work)
- [Execution flow](deployment-execution-flow.md) (execution order and the action matrix)
- [Generated inventory](../reference/generated-inventory.md) (every play, container, role and handler)
- [Tag index](../risk/tag-index.md), [Components](../components/index.md) and [Glossary](../reference/glossary.md) (tag
  index, service index, glossary)

[sheet-b-15]: ../reference/factsheets/b-mariadb-rabbitmq-keystone.md#15-handlers-ansiblerolesmariadbhandlersmainyml-in-definition-order
